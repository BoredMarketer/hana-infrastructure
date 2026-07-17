#!/usr/bin/env python3
import argparse
import csv
import io
import json
import math
import statistics
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

INFLUX_URL = "http://localhost:8086"
INFLUX_ORG = "hana"
INFLUX_BUCKET = "home_energy"
TOKEN_FILE = Path("/srv/data/home-energy/secrets/battery-forecast.env")
SITE_TZ = ZoneInfo("Asia/Singapore")


def load_token() -> str:
    values = {}
    for raw in TOKEN_FILE.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    token = values.get("INFLUXDB_FORECAST_TOKEN", "")
    if not token:
        raise RuntimeError("INFLUXDB_FORECAST_TOKEN is not configured")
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
    with urllib.request.urlopen(request, timeout=30) as response:
        text = response.read().decode("utf-8")
    lines = [line for line in text.splitlines() if line and not line.startswith("#")]
    if not lines:
        return []
    return list(csv.DictReader(io.StringIO("\n".join(lines))))


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def number(row: dict[str, str], key: str) -> float:
    value = row.get(key, "")
    if value == "":
        raise RuntimeError(f"Missing numeric input: {key}")
    return float(value)


def linear_slope(points: list[tuple[datetime, float]]) -> float | None:
    if len(points) < 2:
        return None
    origin = points[0][0]
    xs = [(timestamp - origin).total_seconds() / 3600 for timestamp, _ in points]
    ys = [value for _, value in points]
    x_mean = statistics.fmean(xs)
    y_mean = statistics.fmean(ys)
    denominator = sum((x - x_mean) ** 2 for x in xs)
    if denominator <= 0:
        return None
    return sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, ys)) / denominator


def median_or_none(values: list[float]) -> float | None:
    return statistics.median(values) if values else None


def latest_inputs(token: str) -> dict[str, float]:
    rows = query_flux(token, '''
from(bucket: "home_energy")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "home_energy" and contains(value: r._field, set: ["battery_capacity_ah", "battery_voltage_v", "battery_soc_pct", "battery_power_w", "load_power_w", "pv_power_w"]))
  |> last()
  |> group()
  |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")
  |> sort(columns: ["_time"], desc: true)
  |> limit(n: 1)
''')
    if not rows:
        raise RuntimeError("No current energy inputs were returned")
    row = rows[0]
    return {key: number(row, key) for key in (
        "battery_capacity_ah", "battery_voltage_v", "battery_soc_pct",
        "battery_power_w", "load_power_w", "pv_power_w"
    )}


def history_series(token: str, field: str, start: str, window: str | None = None) -> list[tuple[datetime, float]]:
    aggregate = ""
    if window:
        aggregate = f'|> aggregateWindow(every: {window}, fn: mean, createEmpty: false)'
    flux = f'''
from(bucket: "home_energy")
  |> range(start: {start})
  |> filter(fn: (r) => r._measurement == "home_energy" and r._field == "{field}")
  {aggregate}
  |> keep(columns: ["_time", "_value"])
  |> group()
  |> sort(columns: ["_time"])
'''
    rows = query_flux(token, flux)
    return [(parse_time(row["_time"]), float(row["_value"])) for row in rows if row.get("_time") and row.get("_value")]


def pv_calibration(token: str) -> list[float]:
    rows = query_flux(token, '''
pv = from(bucket: "home_energy")
  |> range(start: -7d)
  |> filter(fn: (r) => r._measurement == "home_energy" and r._field == "pv_power_w")
  |> aggregateWindow(every: 15m, fn: mean, createEmpty: false)
  |> keep(columns: ["_time", "_value"])
  |> rename(columns: {_value: "pv_w"})

radiation = from(bucket: "home_energy")
  |> range(start: -7d)
  |> filter(fn: (r) => r._measurement == "home_weather" and r.record_type == "current" and r.source == "open_meteo" and r._field == "shortwave_radiation_w_m2")
  |> aggregateWindow(every: 15m, fn: last, createEmpty: false)
  |> keep(columns: ["_time", "_value"])
  |> rename(columns: {_value: "radiation_w_m2"})

join(tables: {pv: pv, radiation: radiation}, on: ["_time"])
  |> keep(columns: ["_time", "pv_w", "radiation_w_m2"])
  |> group()
  |> sort(columns: ["_time"])
''')
    ratios = []
    for row in rows:
        pv = float(row.get("pv_w", 0) or 0)
        radiation = float(row.get("radiation_w_m2", 0) or 0)
        if radiation >= 75 and pv >= 0:
            ratio = pv / radiation
            if 0 < ratio <= 25:
                ratios.append(ratio)
    return ratios


def irradiance_forecast(token: str) -> list[tuple[datetime, float]]:
    rows = query_flux(token, '''
import "date"

from(bucket: "home_energy")
  |> range(start: now(), stop: date.add(d: 72h, to: now()))
  |> filter(fn: (r) => r._measurement == "home_weather" and r.record_type == "hourly_forecast" and r.source == "open_meteo" and r._field == "shortwave_radiation_w_m2")
  |> keep(columns: ["_time", "_value"])
  |> group()
  |> sort(columns: ["_time"])
''')
    return [(parse_time(row["_time"]), float(row["_value"])) for row in rows if row.get("_time") and row.get("_value")]


def load_regime(hour: int) -> str:
    if hour < 6:
        return "overnight"
    if hour < 17:
        return "daytime"
    return "evening"


def load_profile(token: str) -> tuple[
    dict[tuple[int, int], float],
    dict[int, float],
    dict[str, float],
    int,
    int,
]:
    points = history_series(token, "load_power_w", "-28d", "1h")
    weekday_hour_values: dict[tuple[int, int], list[float]] = {}
    hour_values: dict[int, list[float]] = {}
    period_values: dict[tuple[object, str], list[float]] = {}
    days = set()
    for timestamp, value in points:
        local = timestamp.astimezone(SITE_TZ)
        regime = load_regime(local.hour)
        weekday_hour_values.setdefault((local.weekday(), local.hour), []).append(value)
        hour_values.setdefault(local.hour, []).append(value)
        period_values.setdefault((local.date(), regime), []).append(value)
        days.add(local.date())
    weekday_hour_profile = {
        key: statistics.median(values)
        for key, values in weekday_hour_values.items()
    }
    hour_profile = {
        hour: statistics.median(values)
        for hour, values in hour_values.items()
    }
    minimum_points = {"overnight": 5, "daytime": 9, "evening": 6}
    completed_periods = {
        key: values
        for key, values in period_values.items()
        if len(values) >= minimum_points[key[1]]
    }
    regime_values: dict[str, list[float]] = {}
    for (_, regime), values in completed_periods.items():
        regime_values.setdefault(regime, []).append(statistics.median(values))
    regime_profile = {
        regime: statistics.median(values)
        for regime, values in regime_values.items()
    }
    return (
        weekday_hour_profile,
        hour_profile,
        regime_profile,
        len(days),
        len(completed_periods),
    )


def hours_and_timestamp(current_soc: float, target_soc: float, rate: float | None, now: datetime, direction: str) -> tuple[float | None, int | None]:
    if direction == "down":
        if current_soc <= target_soc:
            return 0.0, int(now.timestamp())
        if rate is None or rate >= -0.25:
            return None, None
        hours = (current_soc - target_soc) / abs(rate)
    else:
        if current_soc >= target_soc:
            return 0.0, int(now.timestamp())
        if rate is None or rate <= 0.25:
            return None, None
        hours = (target_soc - current_soc) / rate
    return hours, int(now.timestamp() + hours * 3600)


def dispatch_forecast(
    inputs: dict[str, float],
    forecast: list[tuple[datetime, float]],
    scale: float | None,
    weekday_hour_loads: dict[tuple[int, int], float],
    hour_loads: dict[int, float],
    regime_loads: dict[str, float],
    load_days: int,
    recent_load: float,
    now: datetime,
) -> tuple[float | None, int | None, float | None, int | None]:
    if not forecast or scale is None:
        return None, None, None, None
    capacity_kwh = inputs["battery_capacity_ah"] * inputs["battery_voltage_v"] / 1000
    battery_kwh = capacity_kwh * inputs["battery_soc_pct"] / 100
    charge_efficiency = 0.90
    discharge_efficiency = 0.92
    profile_weight = min(0.80, 0.80 * load_days / 7)
    to_30_time = int(now.timestamp()) if inputs["battery_soc_pct"] <= 30 else None
    full_time = int(now.timestamp()) if inputs["battery_soc_pct"] >= 100 else None

    for timestamp, radiation in forecast:
        local = timestamp.astimezone(SITE_TZ)
        expected_pv_w = max(0.0, radiation * scale)
        learned_load = weekday_hour_loads.get(
            (local.weekday(), local.hour),
            hour_loads.get(
                local.hour,
                regime_loads.get(load_regime(local.hour), recent_load),
            ),
        )
        expected_load_w = profile_weight * learned_load + (1 - profile_weight) * recent_load
        net_w = expected_pv_w - expected_load_w

        if net_w >= 0:
            charge_kwh = net_w * charge_efficiency / 1000
            if full_time is None and battery_kwh + charge_kwh >= capacity_kwh and charge_kwh > 0:
                fraction = (capacity_kwh - battery_kwh) / charge_kwh
                full_time = int(timestamp.timestamp() + fraction * 3600)
            battery_kwh = min(capacity_kwh, battery_kwh + charge_kwh)
        else:
            reserve_pct = 70.0 if 17 <= local.hour < 21 else 30.0
            reserve_kwh = capacity_kwh * reserve_pct / 100
            available_kwh = max(0.0, battery_kwh - reserve_kwh)
            required_kwh = (-net_w / 1000) / discharge_efficiency
            battery_kwh -= min(available_kwh, required_kwh)
            if to_30_time is None and battery_kwh <= capacity_kwh * 0.30 + 1e-9:
                to_30_time = int(timestamp.timestamp() + 3600)

    to_30_hours = None if to_30_time is None else max(0.0, (to_30_time - now.timestamp()) / 3600)
    full_hours = None if full_time is None else max(0.0, (full_time - now.timestamp()) / 3600)
    return to_30_hours, to_30_time, full_hours, full_time


def escape_string(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def write_point(token: str, fields: dict[str, object], timestamp_ns: int) -> None:
    encoded = []
    for key, value in fields.items():
        if value is None:
            continue
        if isinstance(value, bool):
            encoded.append(f"{key}={'true' if value else 'false'}")
        elif isinstance(value, int):
            encoded.append(f"{key}={value}i")
        elif isinstance(value, float):
            if math.isfinite(value):
                encoded.append(f"{key}={value}")
        else:
            encoded.append(f'{key}="{escape_string(str(value))}"')
    line = f"battery_forecast,site=hana,model=v1 {','.join(encoded)} {timestamp_ns}"
    url = f"{INFLUX_URL}/api/v2/write?org={urllib.parse.quote(INFLUX_ORG)}&bucket={urllib.parse.quote(INFLUX_BUCKET)}&precision=ns"
    request = urllib.request.Request(url, data=line.encode(), headers={"Authorization": f"Token {token}", "Content-Type": "text/plain; charset=utf-8"}, method="POST")
    with urllib.request.urlopen(request, timeout=30) as response:
        if response.status != 204:
            raise RuntimeError(f"Unexpected InfluxDB write status: {response.status}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    token = load_token()
    now = datetime.now(timezone.utc)
    inputs = latest_inputs(token)
    soc_points = history_series(token, "battery_soc_pct", "-1h")
    load_points = history_series(token, "load_power_w", "-1h")
    battery_points = history_series(token, "battery_power_w", "-1h")
    soc_rate = linear_slope(soc_points)
    avg_load = statistics.fmean(value for _, value in load_points) if load_points else inputs["load_power_w"]
    avg_battery = statistics.fmean(value for _, value in battery_points) if battery_points else inputs["battery_power_w"]
    to_30_hours, to_30_time = hours_and_timestamp(inputs["battery_soc_pct"], 30.0, soc_rate, now, "down")
    trend_full_hours, trend_full_time = hours_and_timestamp(inputs["battery_soc_pct"], 100.0, soc_rate, now, "up")
    ratios = pv_calibration(token)
    pv_scale = median_or_none(ratios)
    (
        weekday_hour_loads,
        hour_loads,
        regime_loads,
        load_days,
        completed_load_regimes,
    ) = load_profile(token)
    forecast = irradiance_forecast(token)
    policy_30_hours, policy_30_time, irradiance_hours, irradiance_time = dispatch_forecast(
        inputs,
        forecast,
        pv_scale,
        weekday_hour_loads,
        hour_loads,
        regime_loads,
        load_days,
        avg_load,
        now,
    )
    confidence = min(100.0, 60.0 * min(1.0, len(ratios) / 48) + 40.0 * min(1.0, load_days / 7))
    mode = "discharging" if avg_battery > 25 else "charging" if avg_battery < -25 else "idle"
    capacity_kwh = inputs["battery_capacity_ah"] * inputs["battery_voltage_v"] / 1000
    fields = {
        "current_soc_pct": inputs["battery_soc_pct"],
        "soc_rate_pct_per_h": soc_rate,
        "avg_load_w_1h": avg_load,
        "avg_battery_power_w_1h": avg_battery,
        "nominal_capacity_kwh": capacity_kwh,
        "hours_to_30_pct": to_30_hours,
        "time_to_30_unix_s": to_30_time,
        "hours_to_30_policy": policy_30_hours,
        "time_to_30_policy_unix_s": policy_30_time,
        "hours_to_full_trend": trend_full_hours,
        "time_to_full_trend_unix_s": trend_full_time,
        "hours_to_full_irradiance": irradiance_hours,
        "time_to_full_irradiance_unix_s": irradiance_time,
        "pv_irradiance_scale_w_per_wm2": pv_scale,
        "fill_confidence_pct": confidence,
        "calibration_samples": len(ratios),
        "load_history_days": load_days,
        "completed_load_regimes": completed_load_regimes,
        "load_regime_model": "00-06,06-17,17-24",
        "irradiance_forecast_hours": len(forecast),
        "operating_mode": mode,
        "forecast_schema_version": 1,
        "normal_reserve_pct": 30.0,
        "evening_reserve_pct": 70.0,
        "evening_window_start_hour": 17,
        "evening_window_end_hour": 21,
        "grid_charging_enabled": False,
    }
    output = {key: value for key, value in fields.items() if value is not None}
    if args.dry_run:
        print(json.dumps(output, indent=2, sort_keys=True))
    else:
        write_point(token, fields, int(now.timestamp() * 1_000_000_000))
        print(f"battery forecast written: mode={mode}, soc={inputs['battery_soc_pct']:.1f}%")


if __name__ == "__main__":
    main()
