#!/usr/bin/env python3

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


WEATHER_CONFIG = Path("/srv/data/home-energy/secrets/weather.env")
INFLUX_CONFIG = Path("/srv/data/influxdb/secrets/influxdb.env")

INFLUX_URL = "http://localhost:8086"
INFLUX_ORG = "hana"
INFLUX_BUCKET = "home_energy"
MEASUREMENT = "home_weather"

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def load_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}

    if not path.is_file():
        raise RuntimeError(f"Required configuration file not found: {path}")

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")

        if key:
            values[key] = value

    return values


def require(config: dict[str, str], key: str) -> str:
    value = config.get(key, "").strip()

    if not value:
        raise RuntimeError(f"Required configuration value is missing: {key}")

    return value


def escape_measurement(value: str) -> str:
    return value.replace("\\", "\\\\").replace(" ", "\\ ").replace(",", "\\,")


def escape_tag(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(" ", "\\ ")
        .replace(",", "\\,")
        .replace("=", "\\=")
    )


def encode_field_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"

    if isinstance(value, int):
        return f"{value}i"

    if isinstance(value, float):
        return repr(value)

    if isinstance(value, str):
        escaped = value.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'

    raise TypeError(f"Unsupported field type: {type(value).__name__}")


def calculate_heat_index_c(
    temperature_c: Any,
    relative_humidity: Any,
) -> float | None:
    """Calculate the NOAA/NWS heat index in degrees Celsius."""

    if temperature_c is None or relative_humidity is None:
        return None

    temperature_f = (float(temperature_c) * 9.0 / 5.0) + 32.0
    humidity = float(relative_humidity)

    simple_index = 0.5 * (
        temperature_f
        + 61.0
        + ((temperature_f - 68.0) * 1.2)
        + (humidity * 0.094)
    )

    averaged_index = (simple_index + temperature_f) / 2.0

    if averaged_index < 80.0:
        heat_index_f = averaged_index
    else:
        heat_index_f = (
            -42.379
            + (2.04901523 * temperature_f)
            + (10.14333127 * humidity)
            - (0.22475541 * temperature_f * humidity)
            - (0.00683783 * temperature_f * temperature_f)
            - (0.05481717 * humidity * humidity)
            + (
                0.00122874
                * temperature_f
                * temperature_f
                * humidity
            )
            + (
                0.00085282
                * temperature_f
                * humidity
                * humidity
            )
            - (
                0.00000199
                * temperature_f
                * temperature_f
                * humidity
                * humidity
            )
        )

        if (
            humidity < 13.0
            and 80.0 <= temperature_f <= 112.0
        ):
            adjustment = (
                (13.0 - humidity) / 4.0
            ) * (
                (
                    17.0 - abs(temperature_f - 95.0)
                ) / 17.0
            ) ** 0.5

            heat_index_f -= adjustment

        elif (
            humidity > 85.0
            and 80.0 <= temperature_f <= 87.0
        ):
            adjustment = (
                (humidity - 85.0) / 10.0
            ) * (
                (87.0 - temperature_f) / 5.0
            )

            heat_index_f += adjustment

    return round((heat_index_f - 32.0) * 5.0 / 9.0, 1)


def line_protocol(
    measurement: str,
    tags: dict[str, str],
    fields: dict[str, Any],
    timestamp_s: int,
) -> str:
    clean_fields = {
        key: value
        for key, value in fields.items()
        if value is not None
    }

    if not clean_fields:
        raise RuntimeError("Cannot write an InfluxDB point without fields.")

    tag_text = ",".join(
        f"{escape_tag(key)}={escape_tag(value)}"
        for key, value in sorted(tags.items())
    )

    field_text = ",".join(
        f"{escape_tag(key)}={encode_field_value(value)}"
        for key, value in sorted(clean_fields.items())
    )

    return (
        f"{escape_measurement(measurement)},{tag_text} "
        f"{field_text} {timestamp_s}"
    )


def local_timestamp(value: str, timezone_name: str) -> int:
    timezone = ZoneInfo(timezone_name)
    parsed = datetime.fromisoformat(value)

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone)

    return int(parsed.timestamp())


def daily_timestamp(date_value: str, timezone_name: str) -> int:
    timezone = ZoneInfo(timezone_name)
    parsed = datetime.fromisoformat(f"{date_value}T12:00:00")
    parsed = parsed.replace(tzinfo=timezone)
    return int(parsed.timestamp())


def get_open_meteo(
    latitude: float,
    longitude: float,
    timezone_name: str,
    forecast_days: int,
) -> dict[str, Any]:
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "timezone": timezone_name,
        "forecast_days": forecast_days,
        "current": ",".join(
            [
                "temperature_2m",
                "wet_bulb_temperature_2m",
                "relative_humidity_2m",
                "apparent_temperature",
                "weather_code",
                "precipitation",
                "rain",
                "cloud_cover",
                "is_day",
                "shortwave_radiation",
                "wind_speed_10m",
                "wind_direction_10m",
            ]
        ),
        "hourly": ",".join(
            [
                "temperature_2m",
                "wet_bulb_temperature_2m",
                "relative_humidity_2m",
                "weather_code",
                "precipitation_probability",
                "precipitation",
                "rain",
                "cloud_cover",
                "shortwave_radiation",
                "direct_radiation",
                "diffuse_radiation",
                "is_day",
            ]
        ),
        "daily": ",".join(
            [
                "weather_code",
                "sunrise",
                "sunset",
                "daylight_duration",
                "sunshine_duration",
                "precipitation_sum",
                "rain_sum",
                "precipitation_probability_max",
                "shortwave_radiation_sum",
                "temperature_2m_max",
                "temperature_2m_min",
            ]
        ),
    }

    url = f"{OPEN_METEO_URL}?{urllib.parse.urlencode(params)}"

    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "hana-weather-collector/1.0",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Open-Meteo returned HTTP {exc.code}: {body[:500]}"
        ) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Open-Meteo request failed: {exc}") from exc


def write_influx(lines: list[str], token: str) -> None:
    params = urllib.parse.urlencode(
        {
            "org": INFLUX_ORG,
            "bucket": INFLUX_BUCKET,
            "precision": "s",
        }
    )

    request = urllib.request.Request(
        f"{INFLUX_URL}/api/v2/write?{params}",
        data=("\n".join(lines) + "\n").encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Token {token}",
            "Content-Type": "text/plain; charset=utf-8",
            "Accept": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            if response.status not in (200, 204):
                raise RuntimeError(
                    f"InfluxDB returned unexpected HTTP status {response.status}"
                )
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"InfluxDB write failed with HTTP {exc.code}: {body[:1000]}"
        ) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"InfluxDB write request failed: {exc}") from exc


def value_at(series: dict[str, list[Any]], key: str, index: int) -> Any:
    values = series.get(key)

    if values is None or index >= len(values):
        return None

    return values[index]


def main() -> int:
    weather_env = load_env_file(WEATHER_CONFIG)
    influx_env = load_env_file(INFLUX_CONFIG)

    site = require(weather_env, "WEATHER_SITE")
    timezone_name = require(weather_env, "WEATHER_TIMEZONE")
    requested_latitude = float(require(weather_env, "WEATHER_LATITUDE"))
    requested_longitude = float(require(weather_env, "WEATHER_LONGITUDE"))
    forecast_days = int(
        weather_env.get("WEATHER_FORECAST_DAYS", "3")
    )

    influx_token = (
        influx_env.get("INFLUXDB_WRITE_TOKEN")
        or influx_env.get("DOCKER_INFLUXDB_INIT_ADMIN_TOKEN")
    )

    if not influx_token:
        raise RuntimeError(
            "No InfluxDB write token or administrator token was found."
        )

    data = get_open_meteo(
        latitude=requested_latitude,
        longitude=requested_longitude,
        timezone_name=timezone_name,
        forecast_days=forecast_days,
    )

    retrieved_at = datetime.now(tz=ZoneInfo(timezone_name))
    retrieved_at_s = int(retrieved_at.timestamp())

    model_latitude = float(data["latitude"])
    model_longitude = float(data["longitude"])
    model_elevation = float(data.get("elevation", 0.0))

    common_tags = {
        "site": site,
        "source": "open_meteo",
    }

    lines: list[str] = []

    current = data.get("current", {})
    current_time = current.get("time")

    if current_time:
        current_temperature = current.get("temperature_2m")
        current_humidity = current.get("relative_humidity_2m")

        current_fields = {
            "temperature_2m_c": current_temperature,
            "heat_index_c": calculate_heat_index_c(
                current_temperature,
                current_humidity,
            ),
            "wet_bulb_temperature_2m_c": current.get(
                "wet_bulb_temperature_2m"
            ),
            "weather_code": current.get("weather_code"),
            "relative_humidity_2m_pct": current.get(
                "relative_humidity_2m"
            ),
            "apparent_temperature_c": current.get(
                "apparent_temperature"
            ),
            "precipitation_mm": current.get("precipitation"),
            "rain_mm": current.get("rain"),
            "cloud_cover_pct": current.get("cloud_cover"),
            "is_day": int(current.get("is_day", 0)),
            "shortwave_radiation_w_m2": current.get(
                "shortwave_radiation"
            ),
            "wind_speed_10m_kmh": current.get("wind_speed_10m"),
            "wind_direction_10m_deg": current.get(
                "wind_direction_10m"
            ),
            "requested_latitude": requested_latitude,
            "requested_longitude": requested_longitude,
            "model_latitude": model_latitude,
            "model_longitude": model_longitude,
            "model_elevation_m": model_elevation,
            "retrieved_at_unix_s": retrieved_at_s,
        }

        lines.append(
            line_protocol(
                MEASUREMENT,
                {
                    **common_tags,
                    "record_type": "current",
                },
                current_fields,
                local_timestamp(current_time, timezone_name),
            )
        )

    hourly = data.get("hourly", {})
    hourly_times = hourly.get("time", [])

    for index, forecast_time in enumerate(hourly_times):
        hourly_temperature = value_at(
            hourly, "temperature_2m", index
        )
        hourly_humidity = value_at(
            hourly, "relative_humidity_2m", index
        )

        hourly_fields = {
            "temperature_2m_c": hourly_temperature,
            "heat_index_c": calculate_heat_index_c(
                hourly_temperature,
                hourly_humidity,
            ),
            "wet_bulb_temperature_2m_c": value_at(
                hourly, "wet_bulb_temperature_2m", index
            ),
            "weather_code": value_at(
                hourly, "weather_code", index
            ),
            "relative_humidity_2m_pct": value_at(
                hourly, "relative_humidity_2m", index
            ),
            "precipitation_probability_pct": value_at(
                hourly, "precipitation_probability", index
            ),
            "precipitation_mm": value_at(
                hourly, "precipitation", index
            ),
            "rain_mm": value_at(hourly, "rain", index),
            "cloud_cover_pct": value_at(
                hourly, "cloud_cover", index
            ),
            "shortwave_radiation_w_m2": value_at(
                hourly, "shortwave_radiation", index
            ),
            "direct_radiation_w_m2": value_at(
                hourly, "direct_radiation", index
            ),
            "diffuse_radiation_w_m2": value_at(
                hourly, "diffuse_radiation", index
            ),
            "is_day": int(value_at(hourly, "is_day", index) or 0),
            "retrieved_at_unix_s": retrieved_at_s,
        }

        lines.append(
            line_protocol(
                MEASUREMENT,
                {
                    **common_tags,
                    "record_type": "hourly_forecast",
                },
                hourly_fields,
                local_timestamp(forecast_time, timezone_name),
            )
        )

    daily = data.get("daily", {})
    daily_dates = daily.get("time", [])

    for index, forecast_date in enumerate(daily_dates):
        sunrise = value_at(daily, "sunrise", index)
        sunset = value_at(daily, "sunset", index)

        daily_fields = {
            "weather_code": value_at(
                daily, "weather_code", index
            ),
            "sunrise_unix_s": (
                local_timestamp(sunrise, timezone_name)
                if sunrise
                else None
            ),
            "sunset_unix_s": (
                local_timestamp(sunset, timezone_name)
                if sunset
                else None
            ),
            "daylight_duration_s": value_at(
                daily, "daylight_duration", index
            ),
            "sunshine_duration_s": value_at(
                daily, "sunshine_duration", index
            ),
            "precipitation_sum_mm": value_at(
                daily, "precipitation_sum", index
            ),
            "rain_sum_mm": value_at(daily, "rain_sum", index),
            "precipitation_probability_max_pct": value_at(
                daily, "precipitation_probability_max", index
            ),
            "shortwave_radiation_sum_mj_m2": value_at(
                daily, "shortwave_radiation_sum", index
            ),
            "temperature_max_c": value_at(
                daily, "temperature_2m_max", index
            ),
            "temperature_min_c": value_at(
                daily, "temperature_2m_min", index
            ),
            "retrieved_at_unix_s": retrieved_at_s,
        }

        lines.append(
            line_protocol(
                MEASUREMENT,
                {
                    **common_tags,
                    "record_type": "daily_forecast",
                },
                daily_fields,
                daily_timestamp(forecast_date, timezone_name),
            )
        )

    if not lines:
        raise RuntimeError("Open-Meteo returned no writable records.")

    write_influx(lines, influx_token)

    print(
        "Weather collection successful: "
        f"{len(lines)} points written; "
        f"requested={requested_latitude},{requested_longitude}; "
        f"model_grid={model_latitude},{model_longitude}; "
        f"retrieved={retrieved_at.isoformat()}"
    )

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Weather collection failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
