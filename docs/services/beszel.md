# Beszel

## Purpose

Provides monitoring for the host and Docker containers.

## Components

- Beszel Hub
- Beszel Agent

## Compose Project

`/srv/compose/beszel`

## Persistent Data

Hub:

`/srv/data/beszel`

Agent:

`/srv/data/beszel/agent`

## Docker Network

`homelab`

## Host Port

| Port | Protocol | Purpose |
|------|----------|---------|
| 8090 | HTTP | Beszel Hub |

## Notes

- Agent authenticates using a generated public key and token.
- Runtime configuration stored in `.env`.
- SQLite is used for the Hub database.
