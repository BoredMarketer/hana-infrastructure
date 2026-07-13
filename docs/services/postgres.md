# PostgreSQL

## Purpose

Shared PostgreSQL server for homelab applications.

One PostgreSQL server hosts multiple application databases.

Each application receives:

- Its own database
- Its own PostgreSQL user
- Its own credentials

## Compose Project

`/srv/compose/postgres`

## Runtime Data

`/srv/data/postgres`

## Image

`timescale/timescaledb:2.22.1-pg17`

## Docker Network

`homelab`

## Exposure

No host ports are published.

Only containers attached to the `homelab` Docker network may connect.

## Administration

Open a PostgreSQL shell:

```bash
docker exec -it postgres psql -U postgres
```

## Standards

- One PostgreSQL server.
- One database per application.
- One PostgreSQL role per application.
- Least-privilege access.# PostgreSQL

## Purpose

Shared PostgreSQL server for homelab applications.

One PostgreSQL server hosts multiple application databases.

Each application receives:

- Its own database
- Its own PostgreSQL user
- Its own credentials

## Compose Project

`/srv/compose/postgres`

## Runtime Data

`/srv/data/postgres`

## Image

`timescale/timescaledb:2.22.1-pg17`

## Docker Network

`homelab`

## Exposure

No host ports are published.

Only containers attached to the `homelab` Docker network may connect.

## Administration

Open a PostgreSQL shell:

```bash
docker exec -it postgres psql -U postgres
```

## Standards

- One PostgreSQL server.
- One database per application.
- One PostgreSQL role per application.
- Least-privilege access.
