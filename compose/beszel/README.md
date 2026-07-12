# Beszel

## Purpose

Provides monitoring for the homelab host and Docker containers.

## Compose Project

This directory contains the Docker Compose project for Beszel.

## Files

- `compose.yml` — Docker Compose configuration
- `.env` — Local environment variables (not tracked)
- `.env.example` — Environment variable template

## Persistent Data

- `/srv/data/beszel`
- `/srv/data/beszel/agent`

## Access

http://hana:8090

## Notes

- Uses SQLite for the Hub database.
- The Agent authenticates using a generated public key and token.
- Managed through Docker Compose.
