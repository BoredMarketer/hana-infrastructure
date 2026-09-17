#!/usr/bin/env python3
import argparse
import csv
import io
import json
import math
import statistics
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

INFLUX_URL = "http://localhost:8086"
INFLUX_ORG = "hana"
INFLUX_BUCKET = "home_energy"
TOKEN_FILE = Path("/srv/data/home-energy/secrets/battery-forecast.env")
FORECAST_STATE_FILE = Path(
    "/var/lib/hana-battery-forecast/validation-state.json"
)
PREDICTION_STATE_FILE = Path(
    "/var/lib/hana-battery-forecast/prediction-state-v3.json"
)
SITE_TZ = ZoneInfo("Asia/Manila")

DAYTIME_CUTOFF_HOUR = 18
DAYTIME_DISCHARGE_THRESHOLD_W = 1000.0
DAYTIME_DISCHARGE_DURATION_MIN = 15
DAYTIME_ENERGY_DEVIATION_KWH = 0.75
MIN_FORECAST_SHIFT_MIN = 15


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
    dict[tuple[int, int, int], float],
    dict[tuple[int, int], float],
    dict[str, float],
    int,
    int,
]:
    """Build a 15-minute, local-time household-load profile."""
    points = history_series(token, "load_power_w", "-28d", "15m")

    weekday_slot_values: dict[tuple[int, int, int], list[float]] = {}
    slot_values: dict[tuple[int, int], list[float]] = {}
    period_values: dict[tuple[object, str], list[float]] = {}
    days = set()

    for timestamp, value in points:
        local = timestamp.astimezone(SITE_TZ)
        quarter = local.minute // 15
        regime = load_regime(local.hour)

        weekday_slot_values.setdefault(
            (local.weekday(), local.hour, quarter), []
        ).append(value)
        slot_values.setdefault((local.hour, quarter), []).append(value)
        period_values.setdefault((local.date(), regime), []).append(value)
        days.add(local.date())

    slot_profile = {
        key: statistics.median(values)
        for key, values in slot_values.items()
    }

    weekday_slot_profile: dict[tuple[int, int, int], float] = {}
    for key, values in weekday_slot_values.items():
        weekday_median = statistics.median(values)
        fallback = slot_profile.get((key[1], key[2]), weekday_median)
        sample_weight = min(0.75, len(values) / 4.0)
        weekday_slot_profile[key] = (
            sample_weight * weekday_median
            + (1.0 - sample_weight) * fallback
        )

    minimum_points = {
        "overnight": 20,
        "daytime": 40,
        "evening": 24,
    }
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
        weekday_slot_profile,
        slot_profile,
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



def load_validation_state() -> dict[str, object]:
    if not FORECAST_STATE_FILE.exists():
        return {
            "active": False,
            "previous_mode": None,
            "previous_soc_pct": None,
        }

    try:
        state = json.loads(
            FORECAST_STATE_FILE.read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError):
        return {
            "active": False,
            "previous_mode": None,
            "previous_soc_pct": None,
        }

    if not isinstance(state, dict):
        return {
            "active": False,
            "previous_mode": None,
            "previous_soc_pct": None,
        }

    return state


def save_validation_state(state: dict[str, object]) -> None:
    FORECAST_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = FORECAST_STATE_FILE.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(state, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(FORECAST_STATE_FILE)


def validation_rows(token: str, start: str = "-7d") -> list[dict[str, str]]:
    return query_flux(token, f"""
from(bucket: "home_energy")
  |> range(start: {start})
  |> filter(fn: (r) =>
      r._measurement == "battery_forecast_validation" and
      contains(
        value: r._field,
        set: [
          "forecast_error_minutes",
          "forecast_absolute_error_minutes",
          "forecast_within_30m"
        ]
      )
  )
  |> pivot(
      rowKey: ["_time"],
      columnKey: ["_field"],
      valueColumn: "_value"
  )
  |> keep(columns: [
      "_time",
      "forecast_error_minutes",
      "forecast_absolute_error_minutes",
      "forecast_within_30m"
  ])
  |> group()
  |> sort(columns: ["_time"])
""")


def validation_metrics(
    token: str,
) -> tuple[float | None, float | None, float | None, int]:
    rows = validation_rows(token, "-7d")
    absolute_errors: list[float] = []
    signed_errors: list[float] = []
    within_30 = 0

    for row in rows:
        absolute_value = row.get("forecast_absolute_error_minutes", "")
        signed_value = row.get("forecast_error_minutes", "")
        within_value = row.get("forecast_within_30m", "")

        if absolute_value != "":
            absolute_errors.append(float(absolute_value))
        if signed_value != "":
            signed_errors.append(float(signed_value))
        if str(within_value).lower() == "true":
            within_30 += 1

    count = len(absolute_errors)
    if count == 0:
        return None, None, None, 0

    accuracy = 100.0 * within_30 / count
    mean_absolute_error = statistics.fmean(absolute_errors)
    mean_bias = statistics.fmean(signed_errors)

    return accuracy, mean_absolute_error, mean_bias, count


def update_validation_cycle(
    token: str,
    state: dict[str, object],
    now: datetime,
    mode: str,
    soc_pct: float,
    predicted_at: int | None,
) -> tuple[dict[str, object], str | None]:
    local = now.astimezone(SITE_TZ)
    active = bool(state.get("active", False))
    previous_mode = state.get("previous_mode")
    previous_soc_raw = state.get("previous_soc_pct")

    previous_soc = (
        float(previous_soc_raw)
        if isinstance(previous_soc_raw, (int, float))
        else None
    )

    event: str | None = None

    # A validation cycle begins only when evening discharge starts.
    # This intentionally avoids scoring daytime battery fluctuations.
    starts_discharge = (
        not active
        and mode == "discharging"
        and previous_mode != "discharging"
        and local.hour >= 15
        and soc_pct > 30.5
        and predicted_at is not None
        and predicted_at > int(now.timestamp())
    )

    if starts_discharge:
        state.update(
            {
                "active": True,
                "cycle_started_at": int(now.timestamp()),
                "forecast_issued_at": int(now.timestamp()),
                "forecast_predicted_at": int(predicted_at),
                "starting_soc_pct": float(soc_pct),
            }
        )
        active = True
        event = "started"

    crossed_reserve = (
        active
        and soc_pct <= 30.5
        and (previous_soc is None or previous_soc > 30.5)
    )

    if crossed_reserve:
        predicted = int(state["forecast_predicted_at"])
        actual = int(now.timestamp())

        # Positive values mean the model predicted the reserve too late.
        signed_error_minutes = (predicted - actual) / 60.0
        absolute_error_minutes = abs(signed_error_minutes)

        validation_fields = {
            "forecast_issued_at_unix_s": int(
                state["forecast_issued_at"]
            ),
            "forecast_predicted_at_unix_s": predicted,
            "forecast_actual_at_unix_s": actual,
            "forecast_error_minutes": signed_error_minutes,
            "forecast_absolute_error_minutes": (
                absolute_error_minutes
            ),
            "forecast_within_30m": absolute_error_minutes <= 30,
            "forecast_within_60m": absolute_error_minutes <= 60,
            "starting_soc_pct": float(
                state.get("starting_soc_pct", soc_pct)
            ),
        }

        write_measurement(
            token,
            "battery_forecast_validation",
            validation_fields,
            int(now.timestamp() * 1_000_000_000),
        )

        state = {
            "active": False,
            "previous_mode": mode,
            "previous_soc_pct": float(soc_pct),
            "last_completed_at": actual,
            "last_error_minutes": signed_error_minutes,
            "last_absolute_error_minutes": (
                absolute_error_minutes
            ),
        }
        event = "completed"

    # Cancel a cycle that reverses into a material charging cycle before
    # reaching reserve. This prevents carrying an abandoned prediction
    # into a later night.
    elif (
        active
        and mode == "charging"
        and soc_pct >= 45
        and previous_soc is not None
        and soc_pct > previous_soc
    ):
        state = {
            "active": False,
            "previous_mode": mode,
            "previous_soc_pct": float(soc_pct),
            "last_cancelled_at": int(now.timestamp()),
        }
        event = "cancelled"

    else:
        state["previous_mode"] = mode
        state["previous_soc_pct"] = float(soc_pct)

    save_validation_state(state)
    return state, event


def scenario_dispatch(
    inputs: dict[str, float],
    forecast: list[tuple[datetime, float]],
    scale: float | None,
    weekday_hour_loads: dict[tuple[int, int, int], float],
    hour_loads: dict[tuple[int, int], float],
    regime_loads: dict[str, float],
    load_days: int,
    recent_load: float,
    now: datetime,
    *,
    pv_multiplier: float,
    load_multiplier: float,
) -> tuple[float | None, int | None, float | None, int | None, list[tuple[int, float]]]:
    """Simulate PV, household demand, and SOC in 15-minute steps."""
    if not forecast or scale is None:
        return None, None, None, None, []

    capacity_kwh = inputs["battery_capacity_ah"] * inputs["battery_voltage_v"] / 1000
    battery_kwh = capacity_kwh * inputs["battery_soc_pct"] / 100
    charge_efficiency = 0.90
    discharge_efficiency = 0.92
    step_hours = 0.25

    to_30_time = int(now.timestamp()) if inputs["battery_soc_pct"] <= 30 else None
    full_time = int(now.timestamp()) if inputs["battery_soc_pct"] >= 100 else None
    trajectory: list[tuple[int, float]] = [(int(now.timestamp()), inputs["battery_soc_pct"])]

    now_local = now.astimezone(SITE_TZ)
    now_quarter = now_local.minute // 15
    current_profile_load = weekday_hour_loads.get(
        (now_local.weekday(), now_local.hour, now_quarter),
        hour_loads.get(
            (now_local.hour, now_quarter),
            regime_loads.get(load_regime(now_local.hour), recent_load),
        ),
    )
    if current_profile_load > 100:
        current_day_factor = max(0.75, min(1.35, recent_load / current_profile_load))
    else:
        current_day_factor = 1.0

    profile_weight = min(0.90, 0.90 * load_days / 14.0)
    elapsed_steps = 0

    for hour_timestamp, radiation in forecast:
        for quarter_offset in range(4):
            timestamp = hour_timestamp + timedelta(minutes=15 * quarter_offset)
            if timestamp <= now:
                continue

            local = timestamp.astimezone(SITE_TZ)
            quarter = local.minute // 15
            expected_pv_w = max(0.0, radiation * scale * pv_multiplier)

            learned_load = weekday_hour_loads.get(
                (local.weekday(), local.hour, quarter),
                hour_loads.get(
                    (local.hour, quarter),
                    regime_loads.get(load_regime(local.hour), recent_load),
                ),
            )

            horizon_hours = elapsed_steps * step_hours
            if horizon_hours < 1:
                recent_weight = 0.45
            elif horizon_hours < 3:
                recent_weight = 0.25
            elif horizon_hours < 8:
                recent_weight = 0.10
            else:
                recent_weight = 0.03

            historical_weight = max(profile_weight, 1.0 - recent_weight)
            historical_weight = min(0.97, historical_weight)

            correction_strength = max(0.0, 1.0 - horizon_hours / 8.0)
            effective_day_factor = 1.0 + (current_day_factor - 1.0) * correction_strength

            expected_load_w = (
                historical_weight * learned_load * effective_day_factor
                + (1.0 - historical_weight) * recent_load
            ) * load_multiplier

            net_w = expected_pv_w - expected_load_w

            if net_w >= 0:
                charge_kwh = net_w * step_hours * charge_efficiency / 1000
                if full_time is None and battery_kwh + charge_kwh >= capacity_kwh and charge_kwh > 0:
                    fraction = (capacity_kwh - battery_kwh) / charge_kwh
                    full_time = int(timestamp.timestamp() + fraction * step_hours * 3600)
                battery_kwh = min(capacity_kwh, battery_kwh + charge_kwh)
            else:
                reserve_pct = 70.0 if 17 <= local.hour < 21 else 30.0
                reserve_kwh = capacity_kwh * reserve_pct / 100
                available_kwh = max(0.0, battery_kwh - reserve_kwh)
                required_kwh = (-net_w / 1000) * step_hours / discharge_efficiency
                energy_used = min(available_kwh, required_kwh)
                before_kwh = battery_kwh
                battery_kwh -= energy_used

                if to_30_time is None and battery_kwh <= capacity_kwh * 0.30 + 1e-9:
                    target_kwh = capacity_kwh * 0.30
                    if energy_used > 0:
                        fraction = max(0.0, min(1.0, (before_kwh - target_kwh) / energy_used))
                    else:
                        fraction = 1.0
                    to_30_time = int(timestamp.timestamp() + fraction * step_hours * 3600)

            point_time = int(timestamp.timestamp() + step_hours * 3600)
            trajectory.append((point_time, 100.0 * battery_kwh / capacity_kwh))
            elapsed_steps += 1

    to_30_hours = None if to_30_time is None else max(0.0, (to_30_time - now.timestamp()) / 3600)
    full_hours = None if full_time is None else max(0.0, (full_time - now.timestamp()) / 3600)
    return to_30_hours, to_30_time, full_hours, full_time, trajectory



def load_prediction_state() -> dict[str, object]:
    if not PREDICTION_STATE_FILE.exists():
        return {}
    try:
        state = json.loads(PREDICTION_STATE_FILE.read_text(encoding="utf-8"))
        return state if isinstance(state, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_prediction_state(state: dict[str, object]) -> None:
    PREDICTION_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = PREDICTION_STATE_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(PREDICTION_STATE_FILE)


def discharge_gate_metrics(
    battery_points: list[tuple[datetime, float]],
    capacity_kwh: float,
    current_soc_pct: float,
    state: dict[str, object],
    now: datetime,
) -> tuple[bool, float, int]:
    cutoff = now - __import__("datetime").timedelta(minutes=DAYTIME_DISCHARGE_DURATION_MIN)
    recent = [value for timestamp, value in battery_points if timestamp >= cutoff]
    sustained_minutes = DAYTIME_DISCHARGE_DURATION_MIN if recent and all(value >= DAYTIME_DISCHARGE_THRESHOLD_W for value in recent) else 0

    baseline_soc = state.get("accepted_soc_pct")
    if isinstance(baseline_soc, (int, float)):
        deficit_kwh = max(0.0, (float(baseline_soc) - current_soc_pct) / 100.0 * capacity_kwh)
    else:
        deficit_kwh = 0.0

    significant = sustained_minutes >= DAYTIME_DISCHARGE_DURATION_MIN or deficit_kwh >= DAYTIME_ENERGY_DEVIATION_KWH
    return significant, deficit_kwh, sustained_minutes


def apply_daytime_stability_gate(
    now: datetime,
    current_soc_pct: float,
    capacity_kwh: float,
    battery_points: list[tuple[datetime, float]],
    candidate_time: int | None,
    candidate_hours: float | None,
    state: dict[str, object],
) -> tuple[int | None, float | None, bool, str, dict[str, object]]:
    local = now.astimezone(SITE_TZ)
    previous_time = state.get("accepted_expected_time_unix_s")
    previous_time = int(previous_time) if isinstance(previous_time, (int, float)) else None

    significant, deficit_kwh, sustained_minutes = discharge_gate_metrics(
        battery_points, capacity_kwh, current_soc_pct, state, now
    )
    shift_minutes = None
    if previous_time is not None and candidate_time is not None:
        shift_minutes = abs(candidate_time - previous_time) / 60.0

    hold = (
        local.hour < DAYTIME_CUTOFF_HOUR
        and previous_time is not None
        and not significant
        and (shift_minutes is None or shift_minutes < MIN_FORECAST_SHIFT_MIN)
    )

    if hold:
        accepted_time = previous_time
        accepted_hours = max(0.0, (accepted_time - now.timestamp()) / 3600)
        reason = "held_before_18_low_impact"
    else:
        accepted_time = candidate_time
        accepted_hours = candidate_hours
        reason = "accepted_after_18" if local.hour >= DAYTIME_CUTOFF_HOUR else "accepted_material_daytime_change"
        state["accepted_expected_time_unix_s"] = accepted_time
        state["accepted_soc_pct"] = float(current_soc_pct)
        state["accepted_at_unix_s"] = int(now.timestamp())

    state.update({
        "last_checked_at_unix_s": int(now.timestamp()),
        "last_gate_reason": reason,
        "last_daytime_deficit_kwh": deficit_kwh,
        "last_sustained_discharge_minutes": sustained_minutes,
    })
    return accepted_time, accepted_hours, hold, reason, state


def confidence_metrics(
    load_days: int,
    calibration_samples: int,
    validation_samples: int,
    mean_absolute_error_minutes: float | None,
    forecast: list[tuple[datetime, float]],
) -> tuple[float, float, str, float]:
    learning_coverage = min(
        100.0,
        50.0 * min(1.0, load_days / 14.0)
        + 50.0 * min(1.0, calibration_samples / 96.0),
    )

    daylight = [value for _, value in forecast[:24] if value >= 25]
    if len(daylight) >= 2 and statistics.fmean(daylight) > 0:
        weather_cv = statistics.pstdev(daylight) / statistics.fmean(daylight)
    else:
        weather_cv = 1.0
    weather_score = max(0.0, 100.0 * (1.0 - min(1.0, weather_cv)))

    if validation_samples == 0 or mean_absolute_error_minutes is None:
        accuracy_score = 45.0
    else:
        accuracy_score = max(0.0, 100.0 - min(100.0, mean_absolute_error_minutes / 1.8))

    sample_score = min(100.0, validation_samples * 20.0)
    confidence = (
        0.35 * learning_coverage
        + 0.35 * accuracy_score
        + 0.20 * weather_score
        + 0.10 * sample_score
    )
    if confidence >= 85:
        label = "High"
    elif confidence >= 70:
        label = "Good"
    elif confidence >= 50:
        label = "Moderate"
    else:
        label = "Low"
    return learning_coverage, confidence, label, weather_cv


def write_trajectory(
    token: str,
    expected: list[tuple[int, float]],
    conservative: list[tuple[int, float]],
    optimistic: list[tuple[int, float]],
) -> None:
    by_time: dict[int, dict[str, float]] = {}
    for name, rows in (
        ("expected_soc_pct", expected),
        ("conservative_soc_pct", conservative),
        ("optimistic_soc_pct", optimistic),
    ):
        for timestamp_s, soc in rows:
            by_time.setdefault(timestamp_s, {})[name] = soc
    for timestamp_s, fields in by_time.items():
        write_measurement(token, "battery_forecast_soc", fields, timestamp_s * 1_000_000_000, model="v3")

def escape_string(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def write_measurement(
    token: str,
    measurement: str,
    fields: dict[str, object],
    timestamp_ns: int,
    model: str = "v2",
) -> None:
    encoded = []

    for key, value in fields.items():
        if value is None:
            continue
        if isinstance(value, bool):
            encoded.append(
                f"{key}={'true' if value else 'false'}"
            )
        elif isinstance(value, int):
            encoded.append(f"{key}={value}i")
        elif isinstance(value, float):
            if math.isfinite(value):
                encoded.append(f"{key}={value}")
        else:
            encoded.append(
                f'{key}="{escape_string(str(value))}"'
            )

    if not encoded:
        raise RuntimeError(
            f"No fields supplied for measurement {measurement}"
        )

    line = (
        f"{measurement},site=hana,model={model} "
        f"{','.join(encoded)} {timestamp_ns}"
    )
    url = (
        f"{INFLUX_URL}/api/v2/write"
        f"?org={urllib.parse.quote(INFLUX_ORG)}"
        f"&bucket={urllib.parse.quote(INFLUX_BUCKET)}"
        f"&precision=ns"
    )
    request = urllib.request.Request(
        url,
        data=line.encode(),
        headers={
            "Authorization": f"Token {token}",
            "Content-Type": "text/plain; charset=utf-8",
        },
        method="POST",
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        if response.status != 204:
            raise RuntimeError(
                f"Unexpected InfluxDB write status: "
                f"{response.status}"
            )


def write_point(
    token: str,
    fields: dict[str, object],
    timestamp_ns: int,
) -> None:
    write_measurement(
        token,
        "battery_forecast",
        fields,
        timestamp_ns,
    )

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

    expected = scenario_dispatch(
        inputs, forecast, pv_scale, weekday_hour_loads, hour_loads,
        regime_loads, load_days, avg_load, now,
        pv_multiplier=1.0, load_multiplier=1.0,
    )
    conservative = scenario_dispatch(
        inputs, forecast, pv_scale, weekday_hour_loads, hour_loads,
        regime_loads, load_days, avg_load, now,
        pv_multiplier=0.85, load_multiplier=1.15,
    )
    optimistic = scenario_dispatch(
        inputs, forecast, pv_scale, weekday_hour_loads, hour_loads,
        regime_loads, load_days, avg_load, now,
        pv_multiplier=1.10, load_multiplier=0.90,
    )

    expected_hours, expected_time, irradiance_hours, irradiance_time, expected_curve = expected
    conservative_hours, conservative_time, _, _, conservative_curve = conservative
    optimistic_hours, optimistic_time, _, _, optimistic_curve = optimistic

    capacity_kwh = inputs["battery_capacity_ah"] * inputs["battery_voltage_v"] / 1000
    prediction_state = load_prediction_state()
    expected_time, expected_hours, gate_held, gate_reason, prediction_state = apply_daytime_stability_gate(
        now, inputs["battery_soc_pct"], capacity_kwh, battery_points,
        expected_time, expected_hours, prediction_state,
    )

    mode = "discharging" if avg_battery > 25 else "charging" if avg_battery < -25 else "idle"
    validation_event = None
    if not args.dry_run:
        validation_state = load_validation_state()
        validation_state, validation_event = update_validation_cycle(
            token, validation_state, now, mode, inputs["battery_soc_pct"], expected_time,
        )

    accuracy_7d, mean_absolute_error_7d, bias_7d, validation_samples_7d = validation_metrics(token)
    learning_coverage, forecast_confidence, confidence_label, weather_cv = confidence_metrics(
        load_days, len(ratios), validation_samples_7d, mean_absolute_error_7d, forecast,
    )

    generated_at = int(now.timestamp())
    checked_at = generated_at
    v3_fields = {
        "current_soc_pct": inputs["battery_soc_pct"],
        "soc_rate_pct_per_h": soc_rate,
        "avg_load_w_1h": avg_load,
        "avg_battery_power_w_1h": avg_battery,
        "nominal_capacity_kwh": capacity_kwh,
        "hours_to_30_pct": to_30_hours,
        "time_to_30_unix_s": to_30_time,
        "hours_to_30_policy": expected_hours,
        "time_to_30_policy_unix_s": expected_time,
        "hours_to_30_expected": expected_hours,
        "time_to_30_expected_unix_s": expected_time,
        "hours_to_30_conservative": conservative_hours,
        "time_to_30_conservative_unix_s": conservative_time,
        "hours_to_30_optimistic": optimistic_hours,
        "time_to_30_optimistic_unix_s": optimistic_time,
        "hours_to_full_trend": trend_full_hours,
        "time_to_full_trend_unix_s": trend_full_time,
        "hours_to_full_irradiance": irradiance_hours,
        "time_to_full_irradiance_unix_s": irradiance_time,
        "pv_irradiance_scale_w_per_wm2": pv_scale,
        "fill_confidence_pct": learning_coverage,
        "learning_coverage_pct": learning_coverage,
        "forecast_confidence_pct": forecast_confidence,
        "forecast_confidence_label": confidence_label,
        "forecast_accuracy_pct_7d": accuracy_7d,
        "forecast_mean_absolute_error_minutes_7d": mean_absolute_error_7d,
        "forecast_median_absolute_error_minutes_7d": mean_absolute_error_7d,
        "forecast_bias_minutes_7d": bias_7d,
        "forecast_validation_samples_7d": validation_samples_7d,
        "calibration_samples": len(ratios),
        "load_history_days": load_days,
        "completed_load_regimes": completed_load_regimes,
        "load_regime_model": "15m-weekday-slot-v4",
        "irradiance_forecast_hours": len(forecast),
        "weather_variability_cv": weather_cv,
        "operating_mode": mode,
        "forecast_schema_version": 4,
        "forecast_generated_at_unix_s": generated_at,
        "battery_state_checked_at_unix_s": checked_at,
        "daytime_gate_held": gate_held,
        "daytime_gate_reason": gate_reason,
        "daytime_cutoff_hour": DAYTIME_CUTOFF_HOUR,
        "daytime_discharge_threshold_w": DAYTIME_DISCHARGE_THRESHOLD_W,
        "daytime_discharge_duration_min": DAYTIME_DISCHARGE_DURATION_MIN,
        "daytime_energy_deviation_kwh": DAYTIME_ENERGY_DEVIATION_KWH,
        "minimum_forecast_shift_min": MIN_FORECAST_SHIFT_MIN,
        "normal_reserve_pct": 30.0,
        "evening_reserve_pct": 70.0,
        "evening_window_start_hour": 17,
        "evening_window_end_hour": 21,
        "grid_charging_enabled": False,
    }

    legacy_fields = dict(v3_fields)
    legacy_fields["forecast_schema_version"] = 2
    output = {key: value for key, value in v3_fields.items() if value is not None}

    if args.dry_run:
        print(json.dumps(output, indent=2, sort_keys=True))
    else:
        timestamp_ns = int(now.timestamp() * 1_000_000_000)
        write_measurement(token, "battery_forecast", legacy_fields, timestamp_ns, model="v2")
        write_measurement(token, "battery_forecast", v3_fields, timestamp_ns, model="v3")
        write_trajectory(token, expected_curve, conservative_curve, optimistic_curve)
        save_prediction_state(prediction_state)
        event_suffix = f", validation={validation_event}" if validation_event else ""
        print(
            f"energy prediction v3 written: mode={mode}, soc={inputs['battery_soc_pct']:.1f}%, "
            f"confidence={confidence_label}, gate={gate_reason}{event_suffix}"
        )


if __name__ == "__main__":
    main()
