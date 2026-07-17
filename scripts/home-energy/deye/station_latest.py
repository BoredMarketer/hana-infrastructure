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
OUTPUT_FILE = SECRETS_DIRECTORY / "deye-station-latest.json"

SENSITIVE_KEY_FRAGMENTS = (
    "id",
    "sn",
    "serial",
    "name",
    "address",
    "email",
    "phone",
    "longitude",
    "latitude",
    "token",
    "secret",
    "password",
)


def load_environment(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}

    if not path.is_file():
        raise FileNotFoundError(f"Required environment file not found: {path}")

    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()

        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue

        key, value = stripped.split("=", 1)
        values[key] = value

    return values


def load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Required JSON file not found: {path}")

    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle)

    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in: {path}")

    return value


def is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return any(fragment in lowered for fragment in SENSITIVE_KEY_FRAGMENTS)


def describe_value(value: Any) -> str:
    if value is None:
        return "null"

    if isinstance(value, bool):
        return "boolean"

    if isinstance(value, (int, float)):
        return f"number ({value})"

    if isinstance(value, str):
        return "string"

    if isinstance(value, list):
        return f"list ({len(value)} entries)"

    if isinstance(value, dict):
        return f"object ({len(value)} fields)"

    return type(value).__name__


def summarize(value: Any, path: str = "root", depth: int = 0) -> None:
    if depth > 4:
        return

    if isinstance(value, dict):
        print(f"{path}: object with {len(value)} fields")

        for key in sorted(value):
            if is_sensitive_key(str(key)):
                continue

            child = value[key]
            child_path = f"{path}.{key}"
            print(f"  {child_path}: {describe_value(child)}")

            if isinstance(child, (dict, list)):
                summarize(child, child_path, depth + 1)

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

        if not api_base:
            raise ValueError("DEYE_API_BASE is missing from the protected environment file.")

        if not access_token:
            raise ValueError("No access token exists in the protected token response.")

        station_list = (
            station_response.get("stationList")
            or station_response.get("list")
            or []
        )

        if not isinstance(station_list, list):
            raise ValueError("The protected station-list response has an unexpected format.")

        if len(station_list) != 1:
            raise ValueError(
                f"Expected exactly one accessible station; found {len(station_list)}."
            )

        station = station_list[0]

        if not isinstance(station, dict):
            raise ValueError("The station entry has an unexpected format.")

        station_id = station.get("id") or station.get("stationId")

        if station_id is None:
            raise ValueError("No station ID was found in the protected response.")

        url = api_base.rstrip("/") + "/v1.0/station/latest"
        payload = json.dumps({"stationId": station_id}).encode("utf-8")

        request = urllib.request.Request(
            url,
            data=payload,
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

    except urllib.error.URLError as error:
        print(f"Network error: {error.reason}", file=sys.stderr)
        return 1

    except (FileNotFoundError, ValueError, json.JSONDecodeError) as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 1

    except Exception as error:
        print(
            f"Unexpected error: {type(error).__name__}: {error}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
