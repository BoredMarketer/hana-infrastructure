def render(summary):
    t = summary["energy"]["telemetry"]

    battery_power = t["battery_power_w"]
    if battery_power < 0:
        battery = f"Charging {abs(battery_power) / 1000:.2f} kW"
    elif battery_power > 0:
        battery = f"Discharging {battery_power / 1000:.2f} kW"
    else:
        battery = "Idle"

    grid_import = t["grid_current_a"] * t["grid_voltage_v"]
    grid = (
        f"Import {grid_import / 1000:.2f} kW"
        if grid_import >= 50
        else "No significant import"
    )

    return f"""⚡ Energy Flow

☀ Solar
{t["pv_power_w"] / 1000:.2f} kW

🏠 House
{t["load_power_w"] / 1000:.2f} kW

🔋 Battery
{battery}

⚡ Grid
{grid}
"""
