# Ikabbod Energy Assistant

Dedicated home-energy question interface.

## Scope

Permitted:

- Solar generation
- Battery status and reserve
- Household load
- Grid usage
- Energy forecasts
- Weather relevant to energy
- Energy telemetry health

Rejected:

- EVE Online
- Travel
- Japanese
- General knowledge
- Unrelated homelab questions

## Security

Current public dashboard data does not require authentication.

Historical and private energy questions require the configured passphrase.
The private analytics backend is intentionally not connected in the first
deployment.

## Local endpoint

http://127.0.0.1:8092
