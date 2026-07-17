#!/usr/bin/env python3

import csv
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


INFLUX_SECRETS = Path("/srv/data/influxdb/secrets/influxdb.env")
KUMA_SECRETS = Path("/srv/data/home-energy/secrets/uptime-kuma.env")

INFLUX_HOST = "http://localhost:8086"
INFLUX_ORG = "hana"
INFLUX_BUCKET = "home_energy"
MEASUREMENT = "home_energy"

FRESH_AFTER_SECONDS = 600
QUERY_LOOKBACK = "-30d"


def load_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise RuntimeError(f"Required secrets file not found: {path}")

    values = {}

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")

    return values


def query_latest_sample(token: str) -> datetime | None:
    query = f'''
from(bucket: "{INFLUX_BUCKET}")
  |> range(start: {QUERY_LOOKBACK})
  |> filter(fn: (r) => r._measurement == "{MEASUREMENT}")
  |> filter(fn: (r) => r._field == "data_complete")
  |> last()
  |> keep(columns: ["_time", "_value"])
'''

    command = [
        "docker",
        "exec",
        "influxdb",
        "influx",
        "query",
        "--host",
        INFLUX_HOST,
        "--org",
        INFLUX_ORG,
        "--token",
        token,
        "--raw",
        query,
    ]

    result = subprocess.run(
        command,
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )

    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"InfluxDB query failed: {detail}")

    header = None

    for row in csv.reader(result.stdout.splitlines()):
        if not row:
            continue

        if row[0].startswith("#"):
            continue

        if "_time" in row:
            header = row
            continue

        if header is None or len(row) != len(header):
            continue

        record = dict(zip(header, row))
        raw_time = record.get("_time", "").strip()

        if raw_time:
            return datetime.fromisoformat(raw_time.replace("Z", "+00:00"))

    return None


def human_age(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds}s"

    minutes, seconds = divmod(seconds, 60)

    if minutes < 60:
        return f"{minutes}m {seconds}s"

    hours, minutes = divmod(minutes, 60)

    if hours < 24:
        return f"{hours}h {minutes}m"

    days, hours = divmod(hours, 24)
    return f"{days}d {hours}h"


def send_push(base_url: str, status: str, message: str, ping_ms: int = 0) -> None:
    parameters = urllib.parse.urlencode({
        "status": status,
        "msg": message,
        "ping": str(ping_ms),
    })

    url = f"{base_url}?{parameters}"

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "hana-energy-telemetry/1.0"},
    )

    with urllib.request.urlopen(request, timeout=15) as response:
        if not 200 <= response.status < 300:
            raise RuntimeError(
                f"Uptime Kuma returned HTTP {response.status}"
            )


def main() -> int:
    try:
        influx_env = load_env_file(INFLUX_SECRETS)
        kuma_env = load_env_file(KUMA_SECRETS)

        influx_token = influx_env.get(
            "DOCKER_INFLUXDB_INIT_ADMIN_TOKEN",
            "",
        )
        push_url = kuma_env.get(
            "UPTIME_KUMA_ENERGY_PUSH_URL",
            "",
        )

        if not influx_token:
            raise RuntimeError("InfluxDB admin token is not configured.")

        if not push_url:
            raise RuntimeError("Uptime Kuma Push URL is not configured.")

        started = datetime.now(timezone.utc)
        latest_sample = query_latest_sample(influx_token)
        elapsed_ms = int(
            (datetime.now(timezone.utc) - started).total_seconds() * 1000
        )

        if latest_sample is None:
            status = "down"
            message = "No energy telemetry sample found"
        else:
            age_seconds = max(
                0,
                int(
                    (
                        datetime.now(timezone.utc) - latest_sample
                    ).total_seconds()
                ),
            )

            if age_seconds <= FRESH_AFTER_SECONDS:
                status = "up"
                message = f"Telemetry fresh — last sample {human_age(age_seconds)} ago"
            else:
                status = "down"
                message = f"Telemetry stale — last sample {human_age(age_seconds)} ago"

        send_push(push_url, status, message, elapsed_ms)
        print(f"{status.upper()}: {message}")
        return 0

    except Exception as error:
        message = f"Telemetry check failed — {str(error)[:180]}"

        try:
            kuma_env = load_env_file(KUMA_SECRETS)
            push_url = kuma_env.get(
                "UPTIME_KUMA_ENERGY_PUSH_URL",
                "",
            )

            if push_url:
                send_push(push_url, "down", message)
        except Exception as push_error:
            print(
                f"ERROR: {message}; Kuma push also failed: {push_error}",
                file=sys.stderr,
            )
            return 1

        print(f"DOWN: {message}", file=sys.stderr)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
