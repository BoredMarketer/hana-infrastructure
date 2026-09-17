#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path

CORE_PATH = Path('/srv/scripts/home-energy/forecast/battery-forecast.py')
spec = importlib.util.spec_from_file_location('hana_battery_forecast', CORE_PATH)
if spec is None or spec.loader is None:
    raise RuntimeError(f'Cannot import {CORE_PATH}')
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)
SITE_TZ = core.SITE_TZ


def interpolate_hourly_radiation(forecast):
    ordered = sorted(forecast)
    result = []
    for index, (start, value) in enumerate(ordered):
        next_value = ordered[index + 1][1] if index + 1 < len(ordered) else value
        for quarter in range(4):
            fraction = quarter / 4.0
            result.append((
                start + timedelta(minutes=15 * quarter),
                value + (next_value - value) * fraction,
            ))
    return result


def expected_load_for_slot(timestamp, weekday_slots, slots, regimes,
                           recent_load, load_days, current_day_factor, now):
    local = timestamp.astimezone(SITE_TZ)
    quarter = local.minute // 15
    learned = weekday_slots.get(
        (local.weekday(), local.hour, quarter),
        slots.get(
            (local.hour, quarter),
            regimes.get(core.load_regime(local.hour), recent_load),
        ),
    )

    horizon_h = max(0.0, (timestamp - now).total_seconds() / 3600.0)
    if horizon_h < 1:
        recent_weight = 0.45
    elif horizon_h < 3:
        recent_weight = 0.25
    elif horizon_h < 8:
        recent_weight = 0.10
    else:
        recent_weight = 0.03

    history_weight = min(0.97, max(
        min(0.90, 0.90 * load_days / 14.0),
        1.0 - recent_weight,
    ))
    correction_strength = max(0.0, 1.0 - horizon_h / 8.0)
    day_factor = 1.0 + (current_day_factor - 1.0) * correction_strength
    return (
        history_weight * learned * day_factor
        + (1.0 - history_weight) * recent_load
    )


def main():
    token = core.load_token()
    now = datetime.now(timezone.utc)
    inputs = core.latest_inputs(token)
    load_points = core.history_series(token, 'load_power_w', '-1h')
    recent_load = (
        core.statistics.fmean(value for _, value in load_points)
        if load_points else inputs['load_power_w']
    )

    weekday_slots, slots, regimes, load_days, _ = core.load_profile(token)
    radiation = core.irradiance_forecast(token)
    ratios = core.pv_calibration(token)
    pv_scale = core.median_or_none(ratios)
    if not radiation or pv_scale is None:
        raise RuntimeError('Forecast radiation or PV calibration unavailable')

    now_local = now.astimezone(SITE_TZ)
    q = now_local.minute // 15
    baseline_load = weekday_slots.get(
        (now_local.weekday(), now_local.hour, q),
        slots.get((now_local.hour, q), regimes.get(core.load_regime(now_local.hour), recent_load)),
    )
    current_day_factor = (
        max(0.75, min(1.35, recent_load / baseline_load))
        if baseline_load and baseline_load > 100 else 1.0
    )

    capacity_kwh = inputs['battery_capacity_ah'] * inputs['battery_voltage_v'] / 1000.0
    battery_kwh = capacity_kwh * inputs['battery_soc_pct'] / 100.0
    charge_efficiency = 0.90
    discharge_efficiency = 0.92
    step_h = 0.25
    generated_at = int(now.timestamp())

    points_written = 0
    for timestamp, radiation_w_m2 in interpolate_hourly_radiation(radiation):
        if timestamp <= now:
            continue
        expected_load_w = expected_load_for_slot(
            timestamp, weekday_slots, slots, regimes,
            recent_load, load_days, current_day_factor, now,
        )
        expected_pv_w = max(0.0, radiation_w_m2 * pv_scale)
        expected_net_w = expected_pv_w - expected_load_w
        local = timestamp.astimezone(SITE_TZ)

        if expected_net_w >= 0:
            battery_kwh = min(
                capacity_kwh,
                battery_kwh + expected_net_w * step_h * charge_efficiency / 1000.0,
            )
        else:
            reserve_pct = 70.0 if 17 <= local.hour < 21 else 30.0
            reserve_kwh = capacity_kwh * reserve_pct / 100.0
            available_kwh = max(0.0, battery_kwh - reserve_kwh)
            required_kwh = -expected_net_w * step_h / 1000.0 / discharge_efficiency
            battery_kwh -= min(available_kwh, required_kwh)

        fields = {
            'expected_load_w': float(expected_load_w),
            'expected_pv_w': float(expected_pv_w),
            'expected_net_w': float(expected_net_w),
            'expected_soc_pct': float(100.0 * battery_kwh / capacity_kwh),
            'current_day_load_factor': float(current_day_factor),
            'forecast_generated_at_unix_s': generated_at,
        }
        core.write_measurement(
            token,
            'battery_forecast_curve',
            fields,
            int(timestamp.timestamp() * 1_000_000_000),
            model='v4',
        )
        points_written += 1

    print(
        f'forecast observability written: points={points_written}, '
        f'load_days={load_days}, day_factor={current_day_factor:.3f}'
    )


if __name__ == '__main__':
    main()
