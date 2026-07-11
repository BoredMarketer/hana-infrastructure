# Docker

## Engine

Docker Engine is installed on Ubuntu Server 26.04 LTS.

## Logging

Docker uses the `json-file` logging driver.

Global log rotation is configured in `/etc/docker/daemon.json`.

| Setting | Value |
|---------|-------|
| Driver | json-file |
| max-size | 10m |
| max-file | 5 |
