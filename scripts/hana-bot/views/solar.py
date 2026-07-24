def render(summary):
    t = summary["energy"]["telemetry"]
    f = summary["energy"]["forecast"]

    hours = f.get("hours_to_full_irradiance")
    full_text = f"{hours:.1f} hours" if hours is not None else "Unavailable"

    return f"""☀ Solar

Current
{t["pv_power_w"] / 1000:.2f} kW

PV1
{t["pv1_power_w"] / 1000:.2f} kW

PV2
{t["pv2_power_w"] / 1000:.2f} kW

PV3
{t["pv3_power_w"] / 1000:.2f} kW

Inverter Rating
{t["rated_power_w"] / 1000:.1f} kW

Estimated Battery Full
{full_text}
"""
