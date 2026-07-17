# Battery Forecast

## Purpose

The battery forecast calculates short-term battery depletion and PV-only
charging estimates for the Hana home-energy system.

It runs every 15 minutes and stores results in the home_energy InfluxDB bucket
under the battery_forecast measurement.

## Inputs

The calculator reads:

- Current battery state of charge, voltage, capacity, and power
- Household load and PV power
- The previous hour of battery, load, and state-of-charge telemetry
- Up to 28 days of historical household-load telemetry
- Open-Meteo hourly shortwave-radiation forecasts
- Historical PV and shortwave-radiation data for calibration

## Historical Load Model

Household demand is learned using three local-time regimes:

- Overnight: midnight to 6 AM
- Daytime: 6 AM to 5 PM
- Evening: 5 PM to midnight

The model prefers the median load for the same weekday and hour. It then falls
back to the median for that hour across available days, the median for the
completed regime, and finally the most recent one-hour load.

Incomplete regimes are not included in regime-level historical baselines. This
prevents a partially observed evening from being treated as a complete evening
load pattern.

## Battery Policy

The normal minimum battery reserve is 30 percent.

Between 5 PM and 9 PM local time, the minimum reserve is 70 percent. The battery
may serve load above 70 percent during this period. Once it reaches 70 percent,
the grid serves the remaining load until 9 PM.

After 9 PM, the minimum reserve returns to 30 percent.

During daytime PV shortfalls, the battery may serve load down to 30 percent.

Grid energy cannot charge the battery. Forecast battery charging is derived
only from forecast PV surplus.

## Forecast Outputs

The calculator produces:

- A raw 30-percent estimate based on the previous hour of SOC movement
- A policy-aware 30-percent estimate using forecast PV and learned demand
- A PV-only estimate for reaching full charge
- Historical-data and calibration confidence indicators
- Current operating mode and policy metadata

## Limitations

Forecast confidence is intentionally low while historical coverage is limited.
At least one complete week is required before evaluating recurring weekday and
hourly equipment patterns.

The first calibration review is planned after seven days of continuous
collection.

Forecast intervals currently follow the hourly irradiance forecast resolution.
Forecasts are advisory and do not control the inverter, battery, grid, or loads.

## Security

The calculator uses a dedicated InfluxDB authorization with read and write
access only to the home_energy bucket.

The token is stored in
/srv/data/home-energy/secrets/battery-forecast.env and is excluded from Git.

Secrets are never written to logs or forecast fields.

## Operation

The Git-managed systemd definitions are stored under the systemd subdirectory.

The installed units are:

- hana-battery-forecast.service
- hana-battery-forecast.timer

The service is a hardened root-owned oneshot unit. The timer runs it every
15 minutes.

## Verification

The calculator has been syntax checked, dry-run tested, manually written to
InfluxDB, executed successfully through systemd, and automatically triggered by
its enabled timer.
