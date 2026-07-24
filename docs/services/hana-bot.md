# Hana Telegram Bot

## Purpose

Provides Telegram access to home-energy status and operational views. Automated notifications are handled under `/srv/scripts/home-events`.

## Deployment

- Application: `/srv/scripts/hana-bot`
- Service: `hana-bot.service`

## Related Files

- `/srv/scripts/hana-bot`
- `/srv/scripts/home-events`

## Operations

```bash
systemctl status hana-bot.service
journalctl -u hana-bot.service --since "1 hour ago"
sudo systemctl restart hana-bot.service
```

## Security

Keep Telegram bot tokens and chat identifiers outside Git and documentation.

## Backup

Back up `/srv/scripts/hana-bot`, `/srv/scripts/home-events`, and the systemd unit. Exclude runtime state and secrets as appropriate.

## Last Updated

2026-07-24
