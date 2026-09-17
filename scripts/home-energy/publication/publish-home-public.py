#!/usr/bin/env python3

import argparse
import csv
import io
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


INFLUX_URL = "http://localhost:8086"
INFLUX_ORG = "hana"
SOURCE_BUCKET = "home_energy"
PUBLIC_BUCKET = "home_public"
TOKEN_FILE = Path("/srv/data/home-public/secrets/publisher.env")
FRESH_AFTER_SECONDS = 600

ENERGY_SOURCE_FIELDS = {
    "pv_power_w",
    "battery_soc_pct",
    "battery_power_w",
    "daily_pv_energy_kwh",
    "data_complete",
}

FORECAST_FIELDS = {
    "time_to_30_policy_unix_s",
    "time_to_30_expected_unix_s",
    "time_to_30_conservative_unix_s",
    "time_to_30_optimistic_unix_s",
    "fill_confidence_pct",
    "learning_coverage_pct",
    "forecast_confidence_pct",
    "forecast_confidence_label",
    "operating_mode",
}

WEATHER_CURRENT_FIELDS = {
    "temperature_2m_c": "temperature_c",
    "heat_index_c": "heat_index_c",
    "wet_bulb_temperature_2m_c": "wet_bulb_c",
    "weather_code": "weather_code",
    "wind_speed_10m_kmh": "wind_speed_kmh",
}


def load_token() -> str:
    values = {}

    for raw_line in TOKEN_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")

    token = values.get("INFLUXDB_PUBLICATION_TOKEN", "")

    if not token:
        raise RuntimeError("INFLUXDB_PUBLICATION_TOKEN is not configured")

    return token


def query_flux(token: str, flux: str) -> list[dict[str, str]]:
    payload = json.dumps({"query": flux, "type": "flux"}).encode()
    request = urllib.request.Request(
        f"{INFLUX_URL}/api/v2/query?org={urllib.parse.quote(INFLUX_ORG)}",
        data=payload,
        headers={
            "Authorization": f"Token {token}",
            "Accept": "application/csv",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            text = response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"InfluxDB query failed: {detail}") from error

    lines = [
        line
        for line in text.splitlines()
        if line and not line.startswith("#")
    ]

    if not lines:
        return []

    return list(csv.DictReader(io.StringIO("\n".join(lines))))


def latest_fields(
    token: str,
    measurement: str,
    fields: set[str],
    extra_filter: str = "",
    lookback: str = "-30m",
) -> dict[str, tuple[datetime, str]]:
    field_list = ", ".join(f'"{field}"' for field in sorted(fields))
    rows = query_flux(
        token,
        f'''
from(bucket: "{SOURCE_BUCKET}")
  |> range(start: {lookback})
  |> filter(fn: (r) =>
      r._measurement == "{measurement}" and
      contains(value: r._field, set: [{field_list}])
      {extra_filter}
  )
  |> last()
  |> keep(columns: ["_time", "_field", "_value"])
''',
    )

    result = {}

    for row in rows:
        field = row.get("_field", "")
        raw_time = row.get("_time", "")
        value = row.get("_value", "")

        if field in fields and raw_time and value != "":
            timestamp = datetime.fromisoformat(
                raw_time.replace("Z", "+00:00")
            )
            result[field] = (timestamp, value)

    missing = fields - result.keys()

    if missing:
        names = ", ".join(sorted(missing))
        raise RuntimeError(f"Missing source fields: {names}")

    return result


def parse_bool(value: str) -> bool:
    normalized = value.strip().lower()

    if normalized == "true":
        return True

    if normalized == "false":
        return False

    raise RuntimeError(f"Invalid boolean source value: {value!r}")


def parse_number(value: str) -> float:
    number = float(value)

    if not math.isfinite(number):
        raise RuntimeError("Non-finite numeric source value")

    return number


def encode_fields(fields: dict[str, object]) -> str:
    encoded = []

    for key, value in fields.items():
        if value is None:
            continue
        elif isinstance(value, bool):
            encoded.append(f"{key}={'true' if value else 'false'}")
        elif isinstance(value, int):
            encoded.append(f"{key}={value}i")
        elif isinstance(value, float):
            if not math.isfinite(value):
                raise RuntimeError(f"Non-finite public field: {key}")
            encoded.append(f"{key}={value}")
        elif isinstance(value, str):
            escaped = value.replace("\\", "\\\\").replace('"', '\\"')
            encoded.append(f'{key}="{escaped}"')
        else:
            raise RuntimeError(
                f"Unsupported public field type: {key} ({type(value).__name__})"
            )

    return ",".join(encoded)


def write_public_points(
    token: str,
    energy_fields: dict[str, object],
    weather_fields: dict[str, object],
    timestamp_ns: int,
) -> None:
    lines = [
        (
            "public_energy_current,site=hana,visibility=public "
            f"{encode_fields(energy_fields)} {timestamp_ns}"
        ),
        (
            "public_weather_current,site=hana,visibility=public "
            f"{encode_fields(weather_fields)} {timestamp_ns}"
        ),
    ]

    url = (
        f"{INFLUX_URL}/api/v2/write"
        f"?org={urllib.parse.quote(INFLUX_ORG)}"
        f"&bucket={urllib.parse.quote(PUBLIC_BUCKET)}"
        "&precision=ns"
    )
    request = urllib.request.Request(
        url,
        data="\n".join(lines).encode(),
        headers={
            "Authorization": f"Token {token}",
            "Content-Type": "text/plain; charset=utf-8",
        },
        method="POST",
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        if response.status != 204:
            raise RuntimeError(
                f"Unexpected InfluxDB write status: {response.status}"
            )


def build_public_fields(
    token: str,
    now: datetime,
) -> tuple[dict[str, object], dict[str, object]]:
    energy = latest_fields(
        token,
        "home_energy",
        ENERGY_SOURCE_FIELDS,
        extra_filter='and r.site == "hana"',
    )

    source_time = energy["data_complete"][0]
    telemetry_age_s = max(
        0,
        int((now - source_time).total_seconds()),
    )
    data_complete = parse_bool(energy["data_complete"][1])
    battery_power_w = parse_number(energy["battery_power_w"][1])

    try:
        forecast = latest_fields(
            token,
            "battery_forecast",
            FORECAST_FIELDS,
            extra_filter='and r.site == "hana"',
            lookback="-2h",
        )
    except Exception as exc:
        print(f"WARNING: Forecast unavailable: {exc}")
        forecast = None

    energy_fields = {
        "pv_power_w": parse_number(energy["pv_power_w"][1]),
        "battery_soc_pct": parse_number(energy["battery_soc_pct"][1]),
        "battery_charge_power_w": max(0.0, -battery_power_w),
        "battery_discharge_power_w": max(0.0, battery_power_w),
        "daily_pv_energy_kwh": parse_number(
            energy["daily_pv_energy_kwh"][1]
        ),
        "telemetry_age_s": telemetry_age_s,
        "system_healthy": (
            data_complete and telemetry_age_s <= FRESH_AFTER_SECONDS
        ),
        "battery_reserve_time_unix_s": (
            int(parse_number(forecast["time_to_30_expected_unix_s"][1]))
            if forecast else 0
        ),
        "battery_reserve_earliest_unix_s": (
            int(parse_number(forecast["time_to_30_conservative_unix_s"][1]))
            if forecast else 0
        ),
        "battery_reserve_latest_unix_s": (
            int(parse_number(forecast["time_to_30_optimistic_unix_s"][1]))
            if forecast else 0
        ),
        "forecast_confidence_pct": (
            parse_number(forecast["forecast_confidence_pct"][1])
            if forecast else 0.0
        ),
        "forecast_confidence_label": (
            forecast["forecast_confidence_label"][1]
            if forecast else "Unavailable"
        ),
        "learning_coverage_pct": (
            parse_number(forecast["learning_coverage_pct"][1])
            if forecast else 0.0
        ),
    }

    current_weather = latest_fields(
        token,
        "home_weather",
        set(WEATHER_CURRENT_FIELDS),
        extra_filter=(
            'and r.record_type == "current" '
            'and r.source == "open_meteo"'
        ),
        lookback="-2h",
    )
    rain = latest_fields(
        token,
        "home_weather",
        {"precipitation_probability_pct"},
        extra_filter=(
            'and r.record_type == "hourly_forecast" '
            'and r.source == "open_meteo"'
        ),
        lookback="-2h",
    )

    weather_fields = {
        public_name: parse_number(current_weather[source_name][1])
        for source_name, public_name in WEATHER_CURRENT_FIELDS.items()
    }
    weather_fields["weather_code"] = int(
        round(weather_fields["weather_code"])
    )
    weather_fields["rain_probability_pct"] = parse_number(
        rain["precipitation_probability_pct"][1]
    )

    return energy_fields, weather_fields


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    token = load_token()
    now = datetime.now(timezone.utc)
    energy_fields, weather_fields = build_public_fields(token, now)

    output = {
        "public_energy_current": energy_fields,
        "public_weather_current": weather_fields,
    }

    if args.dry_run:
        print(json.dumps(output, indent=2, sort_keys=True))
        return

    write_public_points(
        token,
        energy_fields,
        weather_fields,
        int(now.timestamp() * 1_000_000_000),
    )
    print(
        "public data written: "
        f"healthy={energy_fields['system_healthy']}, "
        f"age={energy_fields['telemetry_age_s']}s"
    )


if __name__ == "__main__":
    main()
