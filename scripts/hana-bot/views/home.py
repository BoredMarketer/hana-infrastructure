def render(summary):
    t = summary["energy"]["telemetry"]

    grid = "🟢 Online" if t["grid_voltage_v"] >= 180 else "🔴 Offline"

    battery_state = (
        "Charging"
        if t["battery_power_w"] < 0
        else "Discharging"
    )

    return f"""🏠 Hana Home

⚡ Grid
{grid}

☀ Solar
{t["pv_power_w"]/1000:.2f} kW

🔋 Battery
{t["battery_soc_pct"]:.0f}% ({battery_state})

🏠 House
{t["load_power_w"]/1000:.2f} kW
"""
