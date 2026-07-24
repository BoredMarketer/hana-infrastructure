#!/usr/bin/env python3

import csv
import json
import math
import os
import re
import subprocess
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LISTEN_HOST = "172.18.0.1"
LISTEN_PORT = 9123
HEALTHCHECK = "/srv/scripts/healthcheck.sh"

INFLUX_URL = "http://127.0.0.1:8086"
INFLUX_ORG = "hana"
INFLUX_BUCKET = "home_energy"
INFLUX_ENV = "/srv/data/influxdb/secrets/influxdb.env"

ANSI_ESCAPE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")


def clean_output(text: str) -> str:
    return ANSI_ESCAPE.sub("", text).replace("\r", "")


def extract(pattern: str, text: str, default=None):
    m = re.search(pattern, clean_output(text), re.MULTILINE)
    return m.group(1).strip() if m else default


def influx_token():
    with open(INFLUX_ENV) as f:
        for line in f:
            if line.startswith("DOCKER_INFLUXDB_INIT_ADMIN_TOKEN="):
                return line.split("=", 1)[1].strip().strip('"')
    raise RuntimeError("Influx token not found")


def flux_last(measurement):
    token = influx_token()

    flux = f'''
from(bucket:"{INFLUX_BUCKET}")
|> range(start:-30m)
|> filter(fn:(r)=>r._measurement=="{measurement}")
|> last()
'''

    url = (
        f"{INFLUX_URL}/api/v2/query?"
        + urllib.parse.urlencode({"org": INFLUX_ORG})
    )

    req = urllib.request.Request(
        url,
        data=flux.encode(),
        method="POST",
        headers={
            "Authorization": f"Token {token}",
            "Accept": "application/csv",
            "Content-Type": "application/vnd.flux",
        },
    )

    result = {}

    with urllib.request.urlopen(req, timeout=30) as r:
        lines = r.read().decode().splitlines()

    if not lines:
        return result

    reader = csv.reader(
        line for line in lines
        if not line.startswith("#")
    )

    header = next(reader, None)

    if header is None:
        return result

    for cols in reader:
        row = dict(zip(header, cols))

        field = row.get("_field")

        if not field:
            continue

        if field.startswith("_"):
            continue
        value = row.get("_value")

        if field is None:
            continue

        if value in ("true", "false"):
            result[field] = value == "true"
            continue

        try:
            n = float(value)
            result[field] = int(n) if n.is_integer() else round(n, 2)
        except Exception:
            result[field] = value

    return result


def collect_health():
    proc = subprocess.run(
        [HEALTHCHECK],
        text=True,
        capture_output=True,
        timeout=30,
    )

    output = clean_output(proc.stdout)

    status = extract(r"^Overall:\s+([A-Z]+)", output) or "UNKNOWN"

    payload = {
        "status": status,
        "uptime": extract(r"Host uptime:\s+(.+)$", output, "unknown"),
        "containers": int(extract(r"Docker:\s+(\d+)", output, 0)),
        "disk_percent": int(extract(r"Disk:\s+(\d+)", output, 0)),
        "memory_percent": int(extract(r"Memory:.*\((\d+)%\)", output, 0)),
        "tailscale": extract(r"Tailscale:\s+(.+)$", output, "unknown"),
        "failed_units": extract(r"Failed systemd units:\s+(.+)$", output, "unknown"),
        "telemetry_age": extract(r"Energy telemetry:\s+last completed (.+?) ago$", output, "unknown"),
        "weather_age": extract(r"Weather collector:\s+last completed (.+?) ago$", output, "unknown"),
        "forecast_age": extract(r"Battery forecast:\s+last completed (.+?) ago$", output, "unknown"),
        "publisher_age": extract(r"Public data publisher:\s+last completed (.+?) ago$", output, "unknown"),
        "backup_age": extract(r"Newest backup:\s+(.+?) ago$", output, "unknown"),
        "exit_code": proc.returncode,
    }

    return payload, 200


def collect_energy():
    live = flux_last("home_energy")
    forecast = flux_last("battery_forecast")

    payload = {
        "telemetry": live,
        "forecast": forecast,
    }

    return payload, 200


def collect_summary():
    health, _ = collect_health()
    energy, _ = collect_energy()
    return {
        "health": health,
        "energy": energy,
    }, 200


ROUTES = {
    "/": collect_health,
    "/health": collect_health,
    "/energy": collect_energy,
    "/summary": collect_summary,
}


class Handler(BaseHTTPRequestHandler):
    server_version = "HanaOperationsAPI/2.0"

    def do_GET(self):
        handler = ROUTES.get(self.path)

        if handler is None:
            self.send_error(404)
            return

        payload, status = handler()

        body = json.dumps(payload, separators=(",", ":")).encode()

        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        return


if __name__ == "__main__":
    print(f"Hana Operations API listening on http://{LISTEN_HOST}:{LISTEN_PORT}")
    ThreadingHTTPServer((LISTEN_HOST, LISTEN_PORT), Handler).serve_forever()
