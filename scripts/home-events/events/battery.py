def check(summary, state, config):
    telemetry = summary["energy"]["telemetry"]

    soc = telemetry["battery_soc_pct"]
    grid_online = telemetry["grid_voltage_v"] >= 180

    warning_threshold = config["thresholds"]["battery"]["warning_soc"]
    hysteresis = config["thresholds"]["battery"]["hysteresis_percent"]

    warning_sent = state.get("battery_warning_sent", False)

    events = []

    #
    # Reset once battery has recovered
    #
    if soc >= warning_threshold + hysteresis:
        warning_sent = False

    #
    # Trigger only while grid is offline
    #
    if (
        not grid_online
        and not warning_sent
        and soc <= warning_threshold
    ):
        warning_sent = True

        events.append({
            "type": "battery_warning",
            "severity": "warning",
            "target": "HOUSEHOLD_CHAT_ID",
            "message": (
                f"🔋 Battery has reached {soc:.0f}%.\n"
                "Grid power is unavailable."
            )
        })

    state.set("battery_warning_sent", warning_sent)
    state.set("battery_soc", soc)

    return events
