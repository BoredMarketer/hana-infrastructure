def check(summary, state, config):
    telemetry = summary["energy"]["telemetry"]

    grid_online = telemetry["grid_voltage_v"] >= 180

    previous = state.get("grid_previous_online")

    events = []

    if previous is not None:

        if previous and not grid_online:
            events.append({
                "type": "grid_lost",
                "severity": "warning",
                "target": "HOUSEHOLD_CHAT_ID",
                "message": "⚡ Grid power lost."
            })

        elif (not previous) and grid_online:
            events.append({
                "type": "grid_restored",
                "severity": "info",
                "target": "HOUSEHOLD_CHAT_ID",
                "message": "✅ Grid power restored."
            })

    state.set("grid_previous_online", grid_online)

    return events
