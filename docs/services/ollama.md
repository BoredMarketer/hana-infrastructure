# Ollama

## Purpose

Ollama provides the local large-language-model runtime used by the Energy Assistant.

## Deployment

- Service: `ollama.service`
- Local API: `http://127.0.0.1:11434`
- Docker access: `http://host.docker.internal:11434`
- Model: `gemma3:4b`

## Operations

```bash
systemctl status ollama
journalctl -u ollama --since "1 hour ago"
ollama list
curl http://127.0.0.1:11434/api/tags
```

## Security

Keep Ollama private. Do not expose port 11434 publicly.

## Backup and Restore

Models can be downloaded again:

```bash
ollama pull gemma3:4b
```

## Last Updated

2026-07-24
