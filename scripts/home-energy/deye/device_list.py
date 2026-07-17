#!/usr/bin/env python3

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


SECRETS_DIRECTORY = Path("/srv/data/node-red/secrets")
ENVIRONMENT_FILE = SECRETS_DIRECTORY / "deye.env"
TOKEN_FILE = SECRETS_DIRECTORY / "deye-token.json"
STATION_LIST_FILE = SECRETS_DIRECTORY / "deye-station-list.json"
OUTPUT_FILE = SECRETS_DIRECTORY / "deye-device-list.json"

SENSITIVE_KEYS = {
    "id",
    "deviceid",
    "stationid",
    "devicesn",
    "sn",
    "serialnumber",
    "loggercode",
    "name",
}


def load_environment(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        values[key] = value

    return values


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle)

    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object in {path}")

    return value


def is_sensitive(key: str) -> bool:
    return key.lower().replace("_", "") in SENSITIVE_KEYS


def summarize(value: Any, path: str = "root", depth: int = 0) -> None:
    if depth > 4:
        return

    if isinstance(value, dict):
        print(f"{path}: object with {len(value)} fields")

        for key in sorted(value):
            if is_sensitive(str(key)):
                continue

            child = value[key]
            child_path = f"{path}.{key}"

            if isinstance(child, dict):
                print(f"  {child_path}: object ({len(child)} fields)")
                summarize(child, child_path, depth + 1)
            elif isinstance(child, list):
                print(f"  {child_path}: list ({len(child)} entries)")
                summarize(child, child_path, depth + 1)
            elif child is None:
                print(f"  {child_path}: null")
            elif isinstance(child, bool):
                print(f"  {child_path}: boolean ({child})")
            elif isinstance(child, (int, float)):
                print(f"  {child_path}: number ({child})")
            else:
                print(f"  {child_path}: string")

    elif isinstance(value, list):
        print(f"{path}: list with {len(value)} entries")

        if value:
            summarize(value[0], f"{path}[0]", depth + 1)


def main() -> int:
    try:
        environment = load_environment(ENVIRONMENT_FILE)
        token_response = load_json(TOKEN_FILE)
        station_response = load_json(STATION_LIST_FILE)

        api_base = environment.get("DEYE_API_BASE")
        access_token = token_response.get("accessToken")

        stations = (
            station_response.get("stationList")
            or station_response.get("list")
            or []
        )

        if len(stations) != 1:
            raise ValueError(
                f"Expected one station; found {len(stations)}."
            )

        station_id = stations[0].get("id") or stations[0].get("stationId")

        if not api_base or not access_token or station_id is None:
            raise ValueError("Required API information is missing.")

        request = urllib.request.Request(
            api_base.rstrip("/") + "/v1.0/station/device",
            data=json.dumps(
                {
                    "stationIds": [station_id]
                }
            ).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))

        OUTPUT_FILE.write_text(
            json.dumps(result, indent=2),
            encoding="utf-8",
        )
        OUTPUT_FILE.chmod(0o600)

        print(f"success: {result.get('success')}")
        print(f"code: {result.get('code')}")
        print(f"message: {result.get('msg')}")
        summarize(result)
        print(f"protected response saved: {OUTPUT_FILE}")

        return 0

    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")
        print(f"HTTP error: {error.code}", file=sys.stderr)
        print(body[:500], file=sys.stderr)
        return 1

    except Exception as error:
        print(
            f"Error: {type(error).__name__}: {error}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
