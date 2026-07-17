# ADR-015: Public Data Publication Layer

## Status

Accepted and implemented.

## Date

2026-07-17

## Context

Hana will eventually provide a public Grafana dashboard at
https://home.ikabbod.com.

The private home_energy bucket contains occupancy-sensitive household-load,
grid, battery-history, device-health, diagnostic, and historical-weather data.
Public Grafana must never query that bucket directly.

Nothing is public by default. Data must pass through an explicit allowlisted
publication layer before it can be read by a public-facing service.

## Decision

Create a dedicated InfluxDB bucket named home_public.

The bucket will use a rolling two-hour retention period. New points will be
published continuously, and InfluxDB will automatically expire points older
than two hours. Publication resumes automatically after an interruption and
does not require reinitialization.

The existing home_energy bucket remains private and retains its unlimited
retention policy.

## Public Measurements

The publication process may write only two measurements:

- public_energy_current
- public_weather_current

Both measurements may use only these tags:

- site=hana
- visibility=public

No source, model, record-type, device, or diagnostic tags may be copied.

## Public Energy Allowlist

The public_energy_current measurement may contain only:

- pv_power_w
- battery_soc_pct
- battery_charge_power_w
- battery_discharge_power_w
- daily_pv_energy_kwh
- telemetry_age_s
- system_healthy

telemetry_age_s is derived from the latest private source timestamp.

system_healthy is a derived boolean. Raw inverter device state and diagnostic
fields are not published.

## Public Weather Allowlist

The public_weather_current measurement may contain only:

- temperature_c
- heat_index_c
- wet_bulb_c
- weather_code
- wind_speed_kmh
- rain_probability_pct

Only the latest current conditions and current-hour rain probability are
published. Future forecast series are not copied.

## Prohibited Data

The publication layer must reject all fields not explicitly allowlisted.

Prohibited data includes:

- Household load and consumption
- Grid import, export, voltage, current, and frequency
- Battery history and cumulative battery-energy counters
- Device state, device health, and collector diagnostics
- Battery forecast, policy, learning, and calibration fields
- Historical weather and future forecast series
- Source, model, and record-type tags
- The permission_test measurement
- Any future private field not added through an explicit ADR update

## Authorization Model

Use separate least-privilege InfluxDB authorizations.

The publisher authorization may:

- Read the home_energy bucket
- Write the home_public bucket

The public Grafana authorization may:

- Read the home_public bucket only

No existing collector, forecast, administrative-dashboard, or public-dashboard
authorization automatically gains access to another bucket.

Secrets remain outside Git in root-owned files with mode 0600.

## Public Dashboard Constraints

Public Grafana may show only current approved values and telemetry freshness.

It must not provide historical charts, Explore access to private data, or a
data source connected to home_energy.

Because Grafana 13.1.0 can log decrypted InfluxDB credentials, public Grafana
must use a release containing the upstream fix before deployment.

## Inventory at Decision Time

The InfluxDB organization is hana.

The home_energy bucket has unlimited retention. No home_public bucket exists.

Measurements in home_energy are:

- home_energy
- home_weather
- battery_forecast
- permission_test

The older authorization named Node-RED home energy writer appears incorrectly
scoped to an organization identifier. It is not changed by this ADR and should
be reviewed separately.

## Implementation Stages

1. Create home_public with a two-hour retention period.
2. Create the publisher and public-reader authorizations.
3. Store tokens in dedicated root-owned Git-excluded secret files.
4. Implement an allowlist-only publication process.
5. Verify allowed fields and tags are written.
6. Prove prohibited measurements, fields, and tags cannot be queried.
7. Document the service, update project documentation, and commit each stage.

Cloudflare Tunnel, public Grafana, analytics Grafana, authentication, and
reverse-proxy deployment are outside this ADR.

## Consequences

The public dashboard repopulates automatically when publication resumes.

An outage longer than two hours may leave the public dashboard empty until a
new point is published.

The short retention window prevents meaningful public historical analysis while
leaving the private source data unchanged.

New private fields remain private automatically because publication is based on
an explicit allowlist rather than field exclusion.

## Verification

Completed:

- Created home_public with a rolling 7,200-second retention period.
- Verified the new bucket contained no measurements before publication.
- Created a publisher authorization limited to reading home_energy and writing
  home_public.
- Created a public-reader authorization limited to reading home_public.
- Stored both tokens in root-owned mode-0600 files outside Git.
- Functionally confirmed both authorizations are denied access outside their
  read scopes.
- Implemented the allowlist-only publisher and hardened one-minute timer.
- Verified exactly two measurements, thirteen fields, and two public tag keys.
- Confirmed representative prohibited fields return no public data.
- Confirmed publication resumes automatically after a timer interruption.
