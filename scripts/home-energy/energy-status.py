#!/usr/bin/env python3

import csv
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


SECRETS_FILE = Path("/srv/data/influxdb/secrets/influxdb.env")
INFLUX_HOST = "http://localhost:8086"
INFLUX_ORG = "hana"
INFLUX_BUCKET = "home_energy"
MEASUREMENT = "home_energy"
STALE_AFTER_SECONDS = 600


QUERY = f'''
from(bucket: "{INFLUX_BUCKET}")
  |> range(start: -10m)
  |> filter(fn: (r) => r._measurement == "{MEASUREMENT}")
  |> last()
  |> keep(columns: ["_time", "_field", "_value"])
  |> sort(columns: ["_field"])
'''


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


def run_query(token: str) -> str:
    command = [
        "sudo",
        "docker",
        "exec",
        "influxdb",
        "influx",
        "query",
        "--host",
        INFLUX_HOST,
        "--org",
        INFLUX_ORG,
        "--token",
        token,
        "--raw",
        QUERY,
    ]

    result = subprocess.run(
        command,
        text=True,
        capture_output=True,
        check=False,
    )

    if result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"InfluxDB query failed: {message}")

    return result.stdout


def parse_annotated_csv(raw_csv: str):
    values = {}
    latest_time = None
    header = None

    for row in csv.reader(raw_csv.splitlines()):
        if not row:
            continue

        first_value = row[0].strip() if row else ""

        if first_value.startswith("#"):
            continue

        if "_field" in row and "_value" in row:
            header = row
            continue

        if header is None:
            continue

        if len(row) != len(header):
            continue

        record = dict(zip(header, row))

        field = record.get("_field", "").strip()
        raw_value = record.get("_value", "").strip()
        raw_time = record.get("_time", "").strip()

        if not field:
            continue

        if raw_value.lower() == "true":
            value = True
        elif raw_value.lower() == "false":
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


def supports_colour() -> bool:
    return (
        sys.stdout.isatty()
        and os.environ.get("NO_COLOR") is None
        and os.environ.get("TERM", "") != "dumb"
    )


USE_COLOUR = supports_colour()


def colour(text: str, code: str) -> str:
    if not USE_COLOUR:
        return text

    return f"\033[{code}m{text}\033[0m"


def green(text: str) -> str:
    return colour(text, "32")


def yellow(text: str) -> str:
    return colour(text, "33")


def red(text: str) -> str:
    return colour(text, "31")


def cyan(text: str) -> str:
    return colour(text, "36")


def bold(text: str) -> str:
    return colour(text, "1")


def number(value, decimals=0, suffix=""):
    if value is None:
        return "Not reported"

    try:
        formatted = f"{float(value):,.{decimals}f}"
    except (TypeError, ValueError):
        formatted = str(value)

    return f"{formatted}{suffix}"


def battery_bar(soc, width=20):
    if soc is None:
        return "[" + ("?" * width) + "]"

    bounded_soc = max(0.0, min(100.0, float(soc)))
    filled = round((bounded_soc / 100.0) * width)
    empty = width - filled

    bar = "█" * filled + "░" * empty

    if bounded_soc >= 50:
        bar = green(bar)
    elif bounded_soc >= 20:
        bar = yellow(bar)
    else:
        bar = red(bar)

    return f"[{bar}]"


def human_age(seconds):
    if seconds is None:
        return "Unknown"

    if seconds < 60:
        return f"{seconds} second{'s' if seconds != 1 else ''}"

    minutes, remaining_seconds = divmod(seconds, 60)

    if minutes < 60:
        return f"{minutes}m {remaining_seconds}s"

    hours, remaining_minutes = divmod(minutes, 60)
    return f"{hours}h {remaining_minutes}m"


def label_value(label, value):
    print(f"  {label:<18}: {value}")


def main():
    try:
        token = load_env_value(
            SECRETS_FILE,
            "DOCKER_INFLUXDB_INIT_ADMIN_TOKEN",
        )

        raw_csv = run_query(token)
        values, latest_time = parse_annotated_csv(raw_csv)

    except RuntimeError as error:
        print(red(f"Error: {error}"), file=sys.stderr)
        return 1

    if not values:
        print(red("No recent home-energy data was returned."))
        return 1

    def get(field, default=None):
        return values.get(field, default)

    soc = get("battery_soc_pct")
    battery_power = get("battery_power_w")
    battery_current = get("battery_current_a")

    if battery_power is None:
        battery_state = yellow("Unknown")
        battery_power_display = "Not reported"
    elif battery_power < -25:
        battery_state = cyan("Charging ↓")
        battery_power_display = number(abs(battery_power), 0, " W")
    elif battery_power > 25:
        battery_state = yellow("Discharging ↑")
        battery_power_display = number(abs(battery_power), 0, " W")
    else:
        battery_state = green("Idle")
        battery_power_display = number(abs(battery_power), 0, " W")

    if latest_time is None:
        sample_age = None
        collector_status = red("NO DATA")
    else:
        sample_age = max(
            0,
            int(
                (
                    datetime.now(timezone.utc) - latest_time
                ).total_seconds()
            ),
        )

        if sample_age <= STALE_AFTER_SECONDS:
            collector_status = green("OK")
        else:
            collector_status = red("STALE")

    data_complete = get("data_complete")

    if data_complete is True:
        completeness = green("Complete")
    elif data_complete is False:
        completeness = red("Incomplete")
    else:
        completeness = yellow("Unknown")

    device_state = get("device_state")

    if device_state == 1:
        device_status = green("Online")
    elif device_state is None:
        device_status = yellow("Unknown")
    else:
        device_status = yellow(f"State {device_state:g}")

    separator = "═" * 54

    print(bold(separator))
    print(bold(" HANA HOME ENERGY"))
    print(bold(separator))
    print()

    print(bold("Battery"))
    label_value(
        "Charge",
        f"{battery_bar(soc)}  {number(soc, 0, ' %')}",
    )
    label_value("State", battery_state)
    label_value("Power", battery_power_display)
    label_value("Voltage", number(get("battery_voltage_v"), 2, " V"))
    label_value("Current", number(battery_current, 1, " A"))
    label_value(
        "Temperature",
        number(get("battery_temperature_c"), 1, " °C"),
    )
    print()

    print(bold("Live Power Flow"))
    label_value("Solar input", number(get("pv_power_w"), 0, " W"))
    label_value("House load", number(get("load_power_w"), 0, " W"))
    label_value(
        "Inverter output",
        number(get("inverter_output_power_w"), 0, " W"),
    )
    label_value(
        "UPS load",
        number(get("ups_load_power_w"), 0, " W"),
    )
    label_value("Grid power", yellow("N/A"))
    print()

    print(bold("Grid"))
    label_value("Voltage", number(get("grid_voltage_v"), 1, " V"))
    label_value("Current", number(get("grid_current_a"), 2, " A"))
    label_value("Frequency", number(get("grid_frequency_hz"), 2, " Hz"))
    print()

    print(bold("Today"))
    label_value(
        "Solar generation",
        number(get("daily_pv_energy_kwh"), 1, " kWh"),
    )
    label_value(
        "Consumption",
        number(get("daily_consumption_kwh"), 1, " kWh"),
    )
    label_value(
        "Battery charged",
        number(get("daily_battery_charge_kwh"), 1, " kWh"),
    )
    label_value(
        "Battery discharged",
        number(get("daily_battery_discharge_kwh"), 1, " kWh"),
    )
    label_value(
        "Grid import",
        number(get("daily_grid_import_kwh"), 1, " kWh"),
    )
    label_value(
        "Grid export",
        number(get("daily_grid_export_kwh"), 1, " kWh"),
    )
    print()

    print(bold("System Health"))
    label_value("Collector", collector_status)
    label_value("Sample age", human_age(sample_age))
    label_value("Data set", completeness)
    label_value("Inverter", device_status)
    label_value(
        "AC temperature",
        number(get("ac_temperature_c"), 1, " °C"),
    )
    label_value(
        "DC temperature",
        number(get("dc_temperature_c"), 1, " °C"),
    )

    print(bold(separator))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
