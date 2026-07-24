def render(summary):
    t = summary["energy"]["telemetry"]

    state = "Charging" if t["battery_power_w"] < 0 else "Discharging"

    power = abs(t["battery_power_w"]) / 1000

    return f"""🔋 Battery

SOC
{t["battery_soc_pct"]:.0f}%

State
{state}

Power
{power:.2f} kW

Voltage
{t["battery_voltage_v"]:.2f} V

Current
{abs(t["battery_current_a"]):.1f} A

Temperature
{t["battery_temperature_c"]:.1f} °C
"""
