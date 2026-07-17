# Hana Public Data Publisher

## Purpose

Publish an explicit allowlist of current energy and weather values from the
private home_energy bucket into the short-retention home_public bucket.

The publisher is a one-way security boundary. It does not copy arbitrary
fields or tags.

## Buckets

Source: `home_energy`

Destination: `home_public`

`home_public` has rolling two-hour retention and repopulates automatically.

## Public Energy Fields

- `pv_power_w`
- `battery_soc_pct`
- `battery_charge_power_w`
- `battery_discharge_power_w`
- `daily_pv_energy_kwh`
- `telemetry_age_s`
- `system_healthy`

## Public Weather Fields

- `temperature_c`
- `heat_index_c`
- `wet_bulb_c`
- `weather_code`
- `wind_speed_kmh`
- `rain_probability_pct`

## Allowed Tags

- `site=hana`
- `visibility=public`

No other fields or tags are copied.

## Derivations

Battery charge and discharge are derived from signed `battery_power_w`.
Positive power is discharge; negative power is charge.

`telemetry_age_s` uses the latest `data_complete` timestamp.

`system_healthy` is true only when `data_complete` is true and telemetry
is no more than 600 seconds old.

Current weather comes from Open-Meteo current records. Rain probability
uses the latest hourly forecast point at or before publication time.
Future forecast series are not copied.

## Security

Publisher secret: `/srv/data/home-public/secrets/publisher.env`

The publisher can read `home_energy` and write `home_public`. It cannot
read `home_public`.

Reader secret: `/srv/data/home-public/secrets/public-reader.env`

The reader can read `home_public` only. It cannot read `home_energy`.

Both files are root-owned, mode 0600, and excluded from Git.

Household load, grid activity, battery history, device state, diagnostics,
forecast-model data, and historical weather are never published.

## Manual Verification

Validate syntax:

    python3 -m py_compile \
      /srv/scripts/home-energy/publication/publish-home-public.py

Preview without writing:

    sudo python3 \
      /srv/scripts/home-energy/publication/publish-home-public.py \
      --dry-run

Publish one point:

    sudo python3 \
      /srv/scripts/home-energy/publication/publish-home-public.py

## Scheduling

Git-managed units are stored in:

    /srv/scripts/home-energy/publication/systemd

Installed units:

    /etc/systemd/system/hana-public-data-publisher.service
    /etc/systemd/system/hana-public-data-publisher.timer

The hardened oneshot publisher runs every minute.

Public Grafana, Cloudflare Tunnel, and reverse-proxy deployment are
independent and outside this implementation stage.
