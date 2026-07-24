#!/usr/bin/env python3

import csv
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SECRETS_FILE = Path("/srv/data/influxdb/secrets/influxdb.env")

INFLUX_CONTAINER = "influxdb"
INFLUX_HOST = "http://localhost:8086"
INFLUX_ORG = "hana"
INFLUX_BUCKET = "home_energy"
MEASUREMENT = "home_energy"

STALE_AFTER_SECONDS = 600


CURRENT_FIELDS = (
    "battery_soc_pct",
    "battery_power_w",
    "battery_voltage_v",
    "battery_current_a",
    "battery_temperature_c",
    "pv_power_w",
    "load_power_w",
    "grid_power_w",
    "grid_import_power_w",
    "grid_export_power_w",
    "grid_voltage_v",
    "grid_current_a",
    "grid_frequency_hz",
    "daily_pv_energy_kwh",
    "daily_consumption_kwh",
    "daily_grid_import_kwh",
    "daily_grid_export_kwh",
)


def load_env_value(path: Path, key: str) -> str:
    if not path.is_file():
        raise RuntimeError(f"Secrets file not found: {path}")

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        name, value = line.split("=", 1)

        if name.strip() == key:
            return value.strip().strip('"').strip("'")

    raise RuntimeError(f"{key} was not found in {path}")


def build_current_query() -> str:
    field_filter = " or\n    ".join(
        f'r._field == "{field}"'
        for field in CURRENT_FIELDS
    )

    return f'''
from(bucket: "{INFLUX_BUCKET}")
  |> range(start: -10m)
  |> filter(fn: (r) => r._measurement == "{MEASUREMENT}")
  |> filter(fn: (r) =>
    {field_filter}
  )
  |> last()
  |> keep(columns: ["_time", "_field", "_value"])
  |> sort(columns: ["_field"])
'''


def run_query(query: str, token: str) -> str:
    command = [
        "sudo",
        "docker",
        "exec",
        INFLUX_CONTAINER,
        "influx",
        "query",
        "--host",
        INFLUX_HOST,
        "--org",
        INFLUX_ORG,
        "--token",
        token,
        "--raw",
        query,
    ]

    result = subprocess.run(
        command,
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )

    if result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"InfluxDB query failed: {message}")

    return result.stdout


def parse_annotated_csv(
    raw_csv: str,
) -> tuple[dict[str, Any], datetime | None]:
    values: dict[str, Any] = {}
    latest_time: datetime | None = None
    header: list[str] | None = None

    for row in csv.reader(raw_csv.splitlines()):
        if not row:
            continue

        first_value = row[0].strip()

        if first_value.startswith("#"):
            continue

        if "_field" in row and "_value" in row:
            header = row
            continue

        if header is None or len(row) != len(header):
            continue

        record = dict(zip(header, row))

        field = record.get("_field", "").strip()
        raw_value = record.get("_value", "").strip()
        raw_time = record.get("_time", "").strip()

        if not field:
            continue

        if raw_value.casefold() == "true":
            value: Any = True
        elif raw_value.casefold() == "false":
            value = False
        else:
            try:
                value = float(raw_value)
            except ValueError:
                value = raw_value

        values[field] = value

        if raw_time:
            try:
                timestamp = datetime.fromisoformat(
                    raw_time.replace("Z", "+00:00")
                )
            except ValueError:
                timestamp = None

            if timestamp is not None:
                if latest_time is None or timestamp > latest_time:
                    latest_time = timestamp

    return values, latest_time


def battery_state(power_w: Any) -> str:
    try:
        power = float(power_w)
    except (TypeError, ValueError):
        return "unknown"

    if power > 25:
        return "discharging"

    if power < -25:
        return "charging"

    return "idle"


def numeric(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def derive_grid_flow(
    values: dict[str, Any],
    deadband_w: float = 100.0,
) -> dict[str, Any]:
    """
    Estimate net grid flow from the site power balance.

    Positive signed_power_w means grid import.
    Negative signed_power_w means grid export.

    battery_power_w convention:
      positive = battery discharging into the home
      negative = battery charging from available power
    """

    load_w = numeric(values.get("load_power_w"))
    solar_w = numeric(values.get("pv_power_w"))
    battery_w = numeric(values.get("battery_power_w"))

    if load_w is None or solar_w is None or battery_w is None:
        return {
            "signed_power_w": None,
            "power_w": None,
            "direction": "unknown",
            "import_power_w": None,
            "export_power_w": None,
            "method": "unavailable",
            "confidence": "unavailable",
        }

    signed_power_w = load_w - solar_w - battery_w

    if abs(signed_power_w) < deadband_w:
        signed_power_w = 0.0
        direction = "idle"
        import_power_w = 0.0
        export_power_w = 0.0
    elif signed_power_w > 0:
        direction = "import"
        import_power_w = signed_power_w
        export_power_w = 0.0
    else:
        direction = "export"
        import_power_w = 0.0
        export_power_w = abs(signed_power_w)

    return {
        "signed_power_w": round(signed_power_w, 1),
        "power_w": round(abs(signed_power_w), 1),
        "direction": direction,
        "import_power_w": round(import_power_w, 1),
        "export_power_w": round(export_power_w, 1),
        "method": "derived_power_balance",
        "confidence": "estimated",
    }


def get_current_energy() -> dict[str, Any]:
    token = load_env_value(
        SECRETS_FILE,
        "DOCKER_INFLUXDB_INIT_ADMIN_TOKEN",
    )

    raw_csv = run_query(
        build_current_query(),
        token,
    )

    values, latest_time = parse_annotated_csv(raw_csv)
    grid_flow = derive_grid_flow(values)

    if latest_time is None:
        sample_age_s = None
        stale = True
    else:
        sample_age_s = max(
            0,
            int(
                (
                    datetime.now(timezone.utc) -
                    latest_time.astimezone(timezone.utc)
                ).total_seconds()
            ),
        )
        stale = sample_age_s > STALE_AFTER_SECONDS

    return {
        "source": "influxdb",
        "measurement": MEASUREMENT,
        "bucket": INFLUX_BUCKET,
        "latest_sample_at": (
            latest_time.astimezone(timezone.utc).isoformat()
            if latest_time is not None
            else None
        ),
        "sample_age_s": sample_age_s,
        "stale": stale,
        "battery": {
            "soc_pct": values.get("battery_soc_pct"),
            "power_w": values.get("battery_power_w"),
            "status": battery_state(
                values.get("battery_power_w")
            ),
            "voltage_v": values.get("battery_voltage_v"),
            "current_a": values.get("battery_current_a"),
            "temperature_c": values.get(
                "battery_temperature_c"
            ),
        },
        "solar": {
            "power_w": values.get("pv_power_w"),
            "today_kwh": values.get(
                "daily_pv_energy_kwh"
            ),
        },
        "house": {
            "load_w": values.get("load_power_w"),
            "today_kwh": values.get(
                "daily_consumption_kwh"
            ),
        },
        "grid": {
            "signed_power_w": grid_flow["signed_power_w"],
            "power_w": grid_flow["power_w"],
            "direction": grid_flow["direction"],
            "import_power_w": grid_flow["import_power_w"],
            "export_power_w": grid_flow["export_power_w"],
            "method": grid_flow["method"],
            "confidence": grid_flow["confidence"],
            "voltage_v": values.get("grid_voltage_v"),
            "current_a": values.get("grid_current_a"),
            "frequency_hz": values.get(
                "grid_frequency_hz"
            ),
            "reported_power_w": values.get(
                "grid_power_w"
            ),
            "reported_import_power_w": values.get(
                "grid_import_power_w"
            ),
            "reported_export_power_w": values.get(
                "grid_export_power_w"
            ),
            "import_today_kwh": values.get(
                "daily_grid_import_kwh"
            ),
            "export_today_kwh": values.get(
                "daily_grid_export_kwh"
            ),
        },
        "raw": values,
    }


if __name__ == "__main__":
    import json

    print(
        json.dumps(
            get_current_energy(),
            indent=2,
            sort_keys=True,
        )
    )
