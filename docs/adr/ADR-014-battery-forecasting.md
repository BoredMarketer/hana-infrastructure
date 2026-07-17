# ADR-014: Battery Forecasting

## Status

Accepted and implemented; seven-day calibration review pending.

## Date

2026-07-17

## Context

Hana records battery, PV, household-load, grid, and weather telemetry in
InfluxDB. Operational decisions would benefit from estimates of when the
battery will reach its reserve threshold and when PV generation may recharge
it fully.

A forecast based only on the most recent hour cannot anticipate recurring
loads such as air conditioners that normally start during particular periods.
The forecast therefore needs both recent observations and learned historical
demand patterns.

The forecast is advisory. It must not control the inverter, battery, grid, or
household equipment.

## Decision

Hana runs a dedicated battery forecast calculator every 15 minutes.

The calculator is stored at
/srv/scripts/home-energy/forecast/battery-forecast.py.

Forecast results are written to the battery_forecast measurement in the
existing home_energy bucket.

The implementation uses only Python standard-library modules. It queries and
writes InfluxDB through its HTTP API.

## Load Regimes

Historical household load is divided into three local-time regimes:

- Overnight: midnight to 6 AM
- Daytime: 6 AM to 5 PM
- Evening: 5 PM to midnight

The model retains hourly detail within each regime. It prefers matching
weekday-and-hour history, then matching hour-of-day history, then completed
regime history, and finally the recent one-hour average.

Incomplete regimes are excluded from regime-level baselines.

Up to 28 days of load history are considered. The initial model must collect
at least seven complete days before its recurring patterns are evaluated.

## Battery Policy

The normal minimum state of charge is 30 percent.

From 5 PM through 9 PM local time, the minimum state of charge is 70 percent.
The battery may discharge above 70 percent. At 70 percent, grid energy supplies
the remaining household demand until 9 PM.

After 9 PM, the minimum returns to 30 percent.

During daytime PV shortfalls, the battery may discharge to 30 percent.

Grid energy cannot charge the battery. All forecast charging is derived from
forecast PV surplus.

## Solar Model

Open-Meteo shortwave-radiation forecasts provide the solar input.

Historical PV power and shortwave radiation are used to calculate a local
PV-to-irradiance calibration ratio. Forecast PV surplus is applied to the
battery with an explicit charging-efficiency assumption.

The estimate for reaching full charge is therefore PV-only.

## Security

A dedicated InfluxDB authorization named hana-battery-forecast has read and
write access only to the home_energy bucket.

Its token is stored at
/srv/data/home-energy/secrets/battery-forecast.env.

The secret file is root-owned, mode 0600, and excluded from Git.

The systemd service uses filesystem protection and reads only the forecast
script and required secret directory.

## Scheduling

The calculator runs as the hardened oneshot unit
hana-battery-forecast.service.

The enabled hana-battery-forecast.timer invokes it every 15 minutes. Its
initial offset follows the weather collector so recently collected irradiance
forecast data is available.

Git-managed copies of both units are stored under
/srv/scripts/home-energy/forecast/systemd.

## Consequences

Forecast history can be compared with actual battery behavior without changing
the energy system.

Early forecasts have deliberately low confidence. Accuracy should improve as
complete daily and weekly demand patterns accumulate.

The hourly weather forecast limits policy-aware prediction resolution to
approximately one hour.

Forecast outputs must be treated as advisory estimates rather than guaranteed
battery behavior.

## Verification

Completed:

- Created a bucket-scoped InfluxDB read-write authorization.
- Stored the token in a root-owned Git-excluded secret file.
- Validated the Python calculator syntax.
- Confirmed dry-run output without writing data.
- Verified a controlled forecast write to InfluxDB.
- Verified all expected forecast fields and data types.
- Installed and manually tested the hardened systemd service.
- Enabled the 15-minute systemd timer.
- Confirmed the timer executed automatically and rescheduled successfully.
- Confirmed grid charging is disabled in the model.

Pending:

- Review prediction accuracy after seven complete days.
- Build the dedicated battery forecast Grafana dashboard after calibration.
