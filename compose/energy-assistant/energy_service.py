#!/usr/bin/env python3

import csv
import io
import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any


INFLUX_URL = os.environ.get(
    "INFLUX_URL",
    "http://influxdb:8086",
).rstrip("/")

INFLUX_ORG = os.environ.get("INFLUX_ORG", "hana")
INFLUX_BUCKET = os.environ.get(
    "INFLUX_BUCKET",
    "home_energy",
)
INFLUX_TOKEN = os.environ.get("INFLUX_TOKEN", "")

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


def numeric(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def battery_state(power_w: Any) -> str:
    power = numeric(power_w)

    if power is None:
        return "unknown"

    if power > 25:
        return "discharging"

    if power < -25:
        return "charging"

    return "idle"


def build_query() -> str:
    field_filters = " or\n".join(
        f'    r._field == "{field}"'
        for field in CURRENT_FIELDS
    )

    return f'''
from(bucket: "{INFLUX_BUCKET}")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "{MEASUREMENT}"
  )
  |> filter(fn: (r) =>
{field_filters}
  )
  |> last()
  |> keep(columns: ["_time", "_field", "_value"])
  |> sort(columns: ["_field"])
'''.strip()


def query_influx() -> str:
    if not INFLUX_TOKEN:
        raise RuntimeError("INFLUX_TOKEN is not configured")

    query_string = urllib.parse.urlencode({
        "org": INFLUX_ORG,
    })

    request = urllib.request.Request(
        f"{INFLUX_URL}/api/v2/query?{query_string}",
        data=build_query().encode("utf-8"),
        headers={
            "Authorization": f"Token {INFLUX_TOKEN}",
            "Accept": "application/csv",
            "Content-Type": "application/vnd.flux",
        },
        method="POST",
    )

    with urllib.request.urlopen(
        request,
        timeout=15,
    ) as response:
        return response.read().decode("utf-8")


def parse_csv(
    raw_csv: str,
) -> tuple[dict[str, Any], datetime | None]:
    values: dict[str, Any] = {}
    latest_time: datetime | None = None

    data_lines = [
        line
        for line in raw_csv.splitlines()
        if line and not line.startswith("#")
    ]

    if not data_lines:
        return values, latest_time

    reader = csv.DictReader(io.StringIO("\n".join(data_lines)))

    for row in reader:
        field = row.get("_field")
        raw_value = row.get("_value")
        raw_time = row.get("_time")

        if not field:
            continue

        value: Any = raw_value

        if raw_value not in (None, ""):
            try:
                number = float(raw_value)
                value = (
                    int(number)
                    if number.is_integer()
                    else number
                )
            except ValueError:
                value = raw_value

        values[field] = value

        if raw_time:
            parsed_time = datetime.fromisoformat(
                raw_time.replace("Z", "+00:00")
            )

            if latest_time is None or parsed_time > latest_time:
                latest_time = parsed_time

    return values, latest_time


def derive_grid_flow(
    values: dict[str, Any],
    deadband_w: float = 100.0,
) -> dict[str, Any]:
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


def get_current_snapshot() -> dict[str, Any]:
    raw_csv = query_influx()
    values, latest_time = parse_csv(raw_csv)

    if latest_time is None:
        raise RuntimeError(
            "InfluxDB returned no current energy samples"
        )

    now = datetime.now(timezone.utc)
    sample_age_s = max(
        0,
        int((now - latest_time).total_seconds()),
    )

    grid_flow = derive_grid_flow(values)

    return {
        "source": "influxdb",
        "bucket": INFLUX_BUCKET,
        "measurement": MEASUREMENT,
        "latest_sample_at": latest_time.isoformat(),
        "sample_age_s": sample_age_s,
        "stale": sample_age_s > STALE_AFTER_SECONDS,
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
        "battery": {
            "soc_pct": values.get("battery_soc_pct"),
            "power_w": values.get("battery_power_w"),
            "status": battery_state(
                values.get("battery_power_w")
            ),
            "voltage_v": values.get(
                "battery_voltage_v"
            ),
            "current_a": values.get(
                "battery_current_a"
            ),
            "temperature_c": values.get(
                "battery_temperature_c"
            ),
        },
        "grid": {
            **grid_flow,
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
    print(
        json.dumps(
            get_current_snapshot(),
            indent=2,
            sort_keys=True,
        )
    )

def get_public_snapshot() -> dict[str, Any]:
    current = get_current_snapshot()

    return {
        "solar": {
            "power_kw": numeric(current["solar"]["power_w"]) / 1000 if current["solar"]["power_w"] is not None else None,
            "today_kwh": current["solar"]["today_kwh"],
        },
        "battery": {
            "soc_pct": current["battery"]["soc_pct"],
            "status": current["battery"]["status"],
            "power_kw": numeric(current["battery"]["power_w"]) / 1000 if current["battery"]["power_w"] is not None else None,
            "reserve_time": None,
        },
        "house": {
            "load_kw": numeric(current["house"]["load_w"]) / 1000 if current["house"]["load_w"] is not None else None,
        },
        "system": {
            "health": "healthy" if not current["stale"] else "stale",
            "stale": current["stale"],
            "source_age_s": current["sample_age_s"],
        },
        "weather": {},
    }

