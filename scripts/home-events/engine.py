#!/usr/bin/env python3

import argparse
import json
import sys
import urllib.request
from pathlib import Path

import yaml

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

from state import StateManager
from events.manager import collect
from events.dispatcher import dispatch

CONFIG_FILE = BASE / "config.yaml"


TEST_EVENTS = {
    "battery-warning": {
        "type": "battery_warning_test",
        "severity": "warning",
        "target": "HOUSEHOLD_CHAT_ID",
        "message": (
            "🧪 TEST — Battery warning\n"
            "Battery has reached the configured warning threshold.\n"
            "Grid power is unavailable."
        ),
    },
    "battery-critical": {
        "type": "battery_critical_test",
        "severity": "critical",
        "target": "HOUSEHOLD_CHAT_ID",
        "message": (
            "🧪 TEST — Battery critical\n"
            "Battery has reached the configured critical threshold.\n"
            "Grid power is unavailable."
        ),
    },
    "grid-lost": {
        "type": "grid_lost_test",
        "severity": "warning",
        "target": "HOUSEHOLD_CHAT_ID",
        "message": "🧪 TEST — Grid power lost.",
    },
    "grid-restored": {
        "type": "grid_restored_test",
        "severity": "info",
        "target": "HOUSEHOLD_CHAT_ID",
        "message": "🧪 TEST — Grid power restored.",
    },
}


def load_config():
    with open(CONFIG_FILE, "r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def fetch_summary(config):
    with urllib.request.urlopen(
        config["api"]["summary_url"],
        timeout=config["api"]["timeout_seconds"],
    ) as response:
        return json.load(response)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Evaluate Hana home events or send a test notification."
    )

    parser.add_argument(
        "--test",
        choices=sorted(TEST_EVENTS),
        help="Send a test event without changing telemetry or saved state.",
    )

    return parser.parse_args()


def main():
    args = parse_args()

    if args.test:
        dispatch([TEST_EVENTS[args.test]])
        print(f"Test event sent: {args.test}")
        return

    config = load_config()
    state = StateManager(config["state"]["file"])

    try:
        summary = fetch_summary(config)
    except Exception as exc:
        failures = int(state.get("summary_api_failures", 0)) + 1
        state.set("summary_api_failures", failures)

        already_alerted = bool(
            state.get("summary_api_failure_alert_sent", False)
        )

        print(
            f"summary API failure {failures}: "
            f"{type(exc).__name__}: {exc}",
            flush=True,
        )

        # Three consecutive failures = approximately 90 seconds.
        if failures >= 3 and not already_alerted:
            dispatch([{
                "type": "summary_api_unavailable",
                "severity": "warning",
                "target": "HOUSEHOLD_CHAT_ID",
                "message": (
                    "⚠️ Home energy monitoring API is unavailable. "
                    "Grid-state notifications may be delayed."
                ),
            }])
            state.set("summary_api_failure_alert_sent", True)

        return

    previous_failures = int(state.get("summary_api_failures", 0))
    failure_alert_sent = bool(
        state.get("summary_api_failure_alert_sent", False)
    )

    if previous_failures:
        print(
            f"summary API recovered after {previous_failures} failures",
            flush=True,
        )

    if failure_alert_sent:
        dispatch([{
            "type": "summary_api_restored",
            "severity": "info",
            "target": "HOUSEHOLD_CHAT_ID",
            "message": "✅ Home energy monitoring API has recovered.",
        }])

    state.set("summary_api_failures", 0)
    state.set("summary_api_failure_alert_sent", False)

    events = collect(summary, state, config)
    dispatch(events)


if __name__ == "__main__":
    main()
