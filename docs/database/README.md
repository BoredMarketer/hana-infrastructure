# Database Inventory

This directory documents the shared PostgreSQL server and all application databases.

## PostgreSQL Server

- Container: `postgres`
- Image: `timescale/timescaledb:2.22.1-pg17`
- Data Directory: `/srv/data/postgres`
- Docker Network: `homelab`

## Database Standards

Each application receives:

- One database
- One PostgreSQL user
- One unique password

No application shares another application's database.

## Current Databases

| Database | Purpose | Status |
|----------|---------|--------|
| postgres | Administrative database | Active |
