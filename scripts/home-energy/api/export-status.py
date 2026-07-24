#!/usr/bin/env python3

import csv
import io
import json
import math
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


INFLUX_URL = "http://localhost:8086"
INFLUX_ORG = "hana"
PUBLIC_BUCKET = "home_public"

TOKEN_FILE = Path("/srv/data/home-public/secrets/public-reader.env")
OUTPUT_FILE = Path("/srv/data/home-public/api/v1/status.json")

TOKEN_ENV_KEY = "INFLUXDB_PUBLIC_READ_TOKEN"
QUERY_LOOKBACK = "-15m"
STALE_AFTER_SECONDS = 600

ENERGY_FIELDS = {
    "pv_power_w",
    "battery_soc_pct",
    "battery_charge_power_w",
    "battery_discharge_power_w",
    "daily_pv_energy_kwh",
    "telemetry_age_s",
    "system_healthy",
    "battery_reserve_time_unix_s",
    "battery_reserve_earliest_unix_s",
    "battery_reserve_latest_unix_s",
    "forecast_confidence_pct",
    "forecast_confidence_label",
    "learning_coverage_pct",
}

WEATHER_FIELDS = {
    "temperature_c",
    "heat_index_c",
    "wet_bulb_c",
    "weather_code",
    "wind_speed_kmh",
    "rain_probability_pct",
}


def load_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")

    return values


def load_token() -> str:
    values = load_env_file(TOKEN_FILE)
    token = values.get(TOKEN_ENV_KEY, "")

    if not token:
        raise RuntimeError(f"{TOKEN_ENV_KEY} is not configured in {TOKEN_FILE}")

    return token


def query_flux(token: str, flux: str) -> list[dict[str, str]]:
    payload = json.dumps({"query": flux, "type": "flux"}).encode("utf-8")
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
    except urllib.error.URLError as error:
        raise RuntimeError(f"Unable to reach InfluxDB: {error}") from error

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
) -> dict[str, tuple[datetime, str]]:
    field_list = ", ".join(f'"{field}"' for field in sorted(fields))

    rows = query_flux(
        token,
        f'''
from(bucket: "{PUBLIC_BUCKET}")
  |> range(start: {QUERY_LOOKBACK})
  |> filter(fn: (r) =>
      r._measurement == "{measurement}" and
      r.site == "hana" and
      r.visibility == "public" and
      contains(value: r._field, set: [{field_list}])
  )
  |> last()
  |> keep(columns: ["_time", "_field", "_value"])
''',
    )

    result: dict[str, tuple[datetime, str]] = {}

    for row in rows:
        field = row.get("_field", "")
        raw_time = row.get("_time", "")
        value = row.get("_value", "")

        if field not in fields or not raw_time or value == "":
            continue

        timestamp = datetime.fromisoformat(raw_time.replace("Z", "+00:00"))
        result[field] = (timestamp, value)

    return result


def parse_number(raw: str | None) -> float | None:
    if raw is None:
        return None

    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None

    return value if math.isfinite(value) else None


def parse_int(raw: str | None) -> int | None:
    value = parse_number(raw)
    return None if value is None else int(round(value))


def parse_bool(raw: str | None) -> bool | None:
    if raw is None:
        return None

    normalized = raw.strip().lower()

    if normalized == "true":
        return True
    if normalized == "false":
        return False

    return None


def value_of(
    fields: dict[str, tuple[datetime, str]],
    name: str,
) -> str | None:
    item = fields.get(name)
    return item[1] if item else None


def latest_timestamp(
    *groups: dict[str, tuple[datetime, str]],
) -> datetime:
    timestamps = [
        timestamp
        for group in groups
        for timestamp, _ in group.values()
    ]

    if not timestamps:
        raise RuntimeError("No public dashboard data found")

    return max(timestamps)


def iso_utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def weather_condition(code: int | None) -> str | None:
    if code is None:
        return None

    labels = {
        0: "Clear sky",
        1: "Mainly clear",
        2: "Partly cloudy",
        3: "Overcast",
        45: "Fog",
        48: "Rime fog",
        51: "Light drizzle",
        53: "Drizzle",
        55: "Heavy drizzle",
        56: "Light freezing drizzle",
        57: "Freezing drizzle",
        61: "Light rain",
        63: "Rain",
        65: "Heavy rain",
        66: "Light freezing rain",
        67: "Freezing rain",
        71: "Light snow",
        73: "Snow",
        75: "Heavy snow",
        77: "Snow grains",
        80: "Light rain showers",
        81: "Rain showers",
        82: "Heavy rain showers",
        85: "Light snow showers",
        86: "Heavy snow showers",
        95: "Thunderstorm",
        96: "Thunderstorm with hail",
        99: "Severe thunderstorm with hail",
    }

    return labels.get(code, f"Weather code {code}")


def battery_status(charge_w: float | None, discharge_w: float | None) -> str | None:
    if charge_w is None and discharge_w is None:
        return None

    charge = charge_w or 0.0
    discharge = discharge_w or 0.0

    if charge >= 50 and charge > discharge:
        return "charging"
    if discharge >= 50 and discharge > charge:
        return "discharging"

    return "idle"


def round_or_none(value: float | None, digits: int = 2) -> float | None:
    return None if value is None else round(value, digits)


def build_payload(
    energy: dict[str, tuple[datetime, str]],
    weather: dict[str, tuple[datetime, str]],
) -> dict[str, Any]:
    source_updated_at = latest_timestamp(energy, weather)
    generated_at = datetime.now(timezone.utc)

    pv_power_w = parse_number(value_of(energy, "pv_power_w"))
    battery_soc_pct = parse_int(value_of(energy, "battery_soc_pct"))
    battery_charge_w = parse_number(value_of(energy, "battery_charge_power_w"))
    battery_discharge_w = parse_number(
        value_of(energy, "battery_discharge_power_w")
    )
    daily_pv_energy_kwh = parse_number(
        value_of(energy, "daily_pv_energy_kwh")
    )
    telemetry_age_s = parse_int(value_of(energy, "telemetry_age_s"))
    publisher_healthy = parse_bool(value_of(energy, "system_healthy"))
    battery_reserve_unix_s = parse_int(
        value_of(energy, "battery_reserve_time_unix_s")
    )
    forecast_confidence_pct = parse_number(value_of(energy, "forecast_confidence_pct"))
    forecast_confidence_label = value_of(energy, "forecast_confidence_label")
    learning_coverage_pct = parse_number(value_of(energy, "learning_coverage_pct"))
    battery_reserve_earliest_unix_s = parse_int(value_of(energy, "battery_reserve_earliest_unix_s"))
    battery_reserve_latest_unix_s = parse_int(value_of(energy, "battery_reserve_latest_unix_s"))

    def format_reserve(value):
        if value is None:
            return None
        return datetime.fromtimestamp(value, timezone.utc).astimezone(ZoneInfo("Asia/Manila")).strftime("%-I:%M %p")

    reserve_time = format_reserve(battery_reserve_unix_s)
    reserve_earliest = format_reserve(battery_reserve_earliest_unix_s)
    reserve_latest = format_reserve(battery_reserve_latest_unix_s)

    weather_code = parse_int(value_of(weather, "weather_code"))

    effective_age_s = max(
        0,
        int((generated_at - source_updated_at).total_seconds()),
    )
    is_stale = effective_age_s > STALE_AFTER_SECONDS
    is_healthy = bool(publisher_healthy) and not is_stale

    if is_healthy:
        health = "healthy"
    elif energy or weather:
        health = "warning"
    else:
        health = "offline"

    status = battery_status(battery_charge_w, battery_discharge_w)

    if status == "charging":
        battery_power_kw = round_or_none((battery_charge_w or 0.0) / 1000)
    elif status == "discharging":
        battery_power_kw = round_or_none(
            (battery_discharge_w or 0.0) / 1000
        )
    else:
        battery_power_kw = 0.0 if status == "idle" else None

    return {
        "api_version": "v1",
        "updated_at": iso_utc(source_updated_at),
        "generated_at": iso_utc(generated_at),
        "solar": {
            "power_kw": round_or_none(
                None if pv_power_w is None else pv_power_w / 1000
            ),
            "today_kwh": round_or_none(daily_pv_energy_kwh, 1),
        },
        "house": {
            "load_kw": None,
        },
        "battery": {
            "soc_pct": battery_soc_pct,
            "status": status,
            "power_kw": battery_power_kw,
            "reserve_time": reserve_time,
            "reserve": {
                "expected": reserve_time,
                "earliest": reserve_earliest,
                "latest": reserve_latest,
                "confidence_label": forecast_confidence_label,
                "confidence_pct": None if forecast_confidence_pct is None else round(forecast_confidence_pct),
            },
        },
        "weather": {
            "temperature_c": round_or_none(
                parse_number(value_of(weather, "temperature_c")),
                1,
            ),
            "condition": weather_condition(weather_code),
            "weather_code": weather_code,
            "heat_index_c": round_or_none(
                parse_number(value_of(weather, "heat_index_c")),
                1,
            ),
            "wet_bulb_c": round_or_none(
                parse_number(value_of(weather, "wet_bulb_c")),
                1,
            ),
            "wind_speed_kmh": round_or_none(
                parse_number(value_of(weather, "wind_speed_kmh")),
                1,
            ),
            "rain_probability_pct": parse_int(
                value_of(weather, "rain_probability_pct")
            ),
        },
        "forecast": {
            "learning_pct": None if learning_coverage_pct is None else round(learning_coverage_pct),
            "confidence_pct": None if forecast_confidence_pct is None else round(forecast_confidence_pct),
            "confidence_label": forecast_confidence_label,
        },
        "system": {
            "health": health,
            "healthy": is_healthy,
            "stale": is_stale,
            "source_age_s": effective_age_s,
            "telemetry_age_s": telemetry_age_s,
        },
    }


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")

    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(
            payload,
            handle,
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())

    os.chmod(temporary, 0o644)
    os.replace(temporary, path)


def main() -> int:
    try:
        token = load_token()
        energy = latest_fields(
            token,
            "public_energy_current",
            ENERGY_FIELDS,
        )
        weather = latest_fields(
            token,
            "public_weather_current",
            WEATHER_FIELDS,
        )

        if not energy and not weather:
            raise RuntimeError(
                f"No data found in {PUBLIC_BUCKET} during {QUERY_LOOKBACK}"
            )

        payload = build_payload(energy, weather)
        atomic_write_json(OUTPUT_FILE, payload)

        print(
            "dashboard API written: "
            f"health={payload['system']['health']}, "
            f"source_age={payload['system']['source_age_s']}s, "
            f"path={OUTPUT_FILE}"
        )
        return 0

    except Exception as error:
        print(f"dashboard API export failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
