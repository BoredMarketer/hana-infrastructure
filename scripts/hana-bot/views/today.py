def render(summary):
    t = summary["energy"]["telemetry"]

    return f"""📅 Today

☀ Generated
{t["daily_pv_energy_kwh"]:.1f} kWh

🏠 Consumed
{t["daily_consumption_kwh"]:.1f} kWh

⚡ Grid Import
{t["daily_grid_import_kwh"]:.1f} kWh

⚡ Grid Export
{t["daily_grid_export_kwh"]:.1f} kWh

🔋 Battery Charge
{t["daily_battery_charge_kwh"]:.1f} kWh

🔋 Battery Discharge
{t["daily_battery_discharge_kwh"]:.1f} kWh
"""
