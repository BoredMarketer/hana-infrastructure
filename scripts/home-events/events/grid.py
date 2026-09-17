#!/usr/bin/env python3

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path


DIAGNOSTIC_LOG = Path("/srv/scripts/home-events/grid-diagnostics.jsonl")
MAX_LOG_BYTES = 10 * 1024 * 1024


def parse_age_seconds(value):
    """Convert values such as '1 sec', '6 min', or numeric seconds."""
    if value is None:
        return None

    if isinstance(value, (int, float)):
        return float(value)

    text = str(value).strip().lower()
    match = re.search(
        r"([0-9]+(?:\.[0-9]+)?)\s*(sec|second|min|minute|hour|day)",
        text,
    )

    if not match:
        return None

    amount = float(match.group(1))
    unit = match.group(2)

    if unit.startswith("sec"):
        return amount
    if unit.startswith("min"):
        return amount * 60
    if unit.startswith("hour"):
        return amount * 3600
    if unit.startswith("day"):
        return amount * 86400

    return None


def write_diagnostic(record):
    """Append a compact diagnostic record, rotating at approximately 10 MB."""
    try:
        if DIAGNOSTIC_LOG.exists() and DIAGNOSTIC_LOG.stat().st_size >= MAX_LOG_BYTES:
            rotated = DIAGNOSTIC_LOG.with_suffix(".jsonl.1")
            if rotated.exists():
                rotated.unlink()
            DIAGNOSTIC_LOG.rename(rotated)

        with DIAGNOSTIC_LOG.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, separators=(",", ":")) + "\n")
    except Exception as exc:
        print(f"grid diagnostic logging failed: {exc}", flush=True)


def check(summary, state, config):
    telemetry = summary.get("energy", {}).get("telemetry", {})
    health = summary.get("health", {})

    events = []

    voltage = telemetry.get("grid_voltage_v")
    telemetry_age_s = parse_age_seconds(health.get("telemetry_age"))
    stale_threshold_s = (
        config.get("thresholds", {})
        .get("telemetry", {})
        .get("stale_seconds", 180)
    )

    previous_online = state.get("grid_previous_online")
    previous_stale = state.get("telemetry_previous_stale")
    telemetry_stale = (
        telemetry_age_s is None or telemetry_age_s > stale_threshold_s
    )

    # Edge-triggered telemetry health notifications.
    if previous_stale is not None:
        if not previous_stale and telemetry_stale:
            events.append({
                "type": "telemetry_lost",
                "severity": "warning",
                "target": "HOUSEHOLD_CHAT_ID",
                "message": (
                    "⚠️ Energy telemetry is stale or unavailable "
                    f"(older than {stale_threshold_s} seconds)."
                ),
            })

        elif previous_stale and not telemetry_stale:
            events.append({
                "type": "telemetry_restored",
                "severity": "info",
                "target": "HOUSEHOLD_CHAT_ID",
                "message": "✅ Energy telemetry has recovered.",
            })

    state.set("telemetry_previous_stale", telemetry_stale)

    # Do not infer grid state from stale or missing telemetry.
    grid_online = None
    decision = "telemetry_stale"

    if not telemetry_stale and isinstance(voltage, (int, float)):
        grid_online = voltage >= 180
        decision = "no_change"

        if previous_online is not None:
            if previous_online and not grid_online:
                decision = "grid_lost"
                events.append({
                    "type": "grid_lost",
                    "severity": "warning",
                    "target": "HOUSEHOLD_CHAT_ID",
                    "message": "⚡ Grid power lost.",
                })

            elif (not previous_online) and grid_online:
                decision = "grid_restored"
                events.append({
                    "type": "grid_restored",
                    "severity": "info",
                    "target": "HOUSEHOLD_CHAT_ID",
                    "message": "✅ Grid power restored.",
                })

        state.set("grid_previous_online", grid_online)

    elif voltage is None:
        decision = "missing_grid_voltage"

    diagnostic = {
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "telemetry_age_s": telemetry_age_s,
        "telemetry_stale": telemetry_stale,
        "grid_voltage_v": voltage,
        "grid_frequency_hz": telemetry.get("grid_frequency_hz"),
        "grid_current_a": telemetry.get("grid_current_a"),
        "grid_import_power_w": telemetry.get("grid_import_power_w"),
        "grid_export_power_w": telemetry.get("grid_export_power_w"),
        "battery_discharge_power_w": telemetry.get(
            "battery_discharge_power_w"
        ),
        "battery_power_w": telemetry.get("battery_power_w"),
        "load_power_w": telemetry.get("load_power_w"),
        "device_state": telemetry.get("device_state"),
        "data_complete": telemetry.get("data_complete"),
        "previous_grid_online": previous_online,
        "current_grid_online": grid_online,
        "decision": decision,
    }

    write_diagnostic(diagnostic)

    if decision != "no_change":
        print(
            "grid decision: "
            f"{decision}; voltage={voltage}; "
            f"age={telemetry_age_s}; "
            f"previous={previous_online}; current={grid_online}",
            flush=True,
        )

    return events
