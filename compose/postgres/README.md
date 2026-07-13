# PostgreSQL

## Purpose

Shared PostgreSQL server for homelab applications.

## Image

timescale/timescaledb:2.22.1-pg17

## Persistent Data

/srv/data/postgres

## Network

homelab

## Exposure

No host ports are published.

Only containers on the Docker network may connect.

## Administration

Use Docker:

docker exec -it postgres psql -U postgres
