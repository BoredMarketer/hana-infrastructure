# Energy Assistant

## Purpose

Answers natural-language questions about Hana's home-energy system using live data, historical data, and Ollama.

## Deployment

- Compose: `/srv/compose/energy-assistant`
- Container: `energy-assistant`
- Local endpoint: `http://127.0.0.1:8092`
- Health: `http://127.0.0.1:8092/healthz`

## Main Files

- `/srv/compose/energy-assistant/app.py`
- `/srv/compose/energy-assistant/energy_service.py`
- `/srv/compose/energy-assistant/compose.yml`
- `/srv/data/energy-assistant/system_prompt.txt`
- `/srv/data/energy-assistant/domain_knowledge.txt`

## Dependencies

- Ollama and `gemma3:4b`
- InfluxDB
- Dashboard API
- Docker network `homelab`

## Operations

```bash
cd /srv/compose/energy-assistant
sudo docker compose ps
sudo docker compose logs --tail=200
curl http://127.0.0.1:8092/healthz
sudo docker compose up -d --build
```

## Backup

Back up `/srv/compose/energy-assistant` and `/srv/data/energy-assistant`. Keep secrets outside Git.

## Last Updated

2026-07-24
