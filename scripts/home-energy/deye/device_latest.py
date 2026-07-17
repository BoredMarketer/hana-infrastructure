#!/usr/bin/env python3

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


SECRETS_DIRECTORY = Path("/srv/data/node-red/secrets")
ENVIRONMENT_FILE = SECRETS_DIRECTORY / "deye.env"
TOKEN_FILE = SECRETS_DIRECTORY / "deye-token.json"
DEVICE_LIST_FILE = SECRETS_DIRECTORY / "deye-device-list.json"
OUTPUT_FILE = SECRETS_DIRECTORY / "deye-device-latest.json"

SENSITIVE_FRAGMENTS = (
    "id",
    "sn",
    "serial",
    "name",
    "address",
    "email",
    "phone",
    "token",
    "secret",
    "password",
)


def load_environment(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}

    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()

        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue

        key, value = stripped.split("=", 1)
        values[key] = value

    return values


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle)

    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object in {path}")

    return value


def is_sensitive(key: str) -> bool:
    lowered = key.lower()
    return any(fragment in lowered for fragment in SENSITIVE_FRAGMENTS)


def describe(value: Any) -> str:
    if value is None:
        return "null"

    if isinstance(value, bool):
        return f"boolean ({value})"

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
    if depth > 5:
        return

    if isinstance(value, dict):
        print(f"{path}: object with {len(value)} fields")

        for key in sorted(value):
            if is_sensitive(str(key)):
                continue

            child = value[key]
            child_path = f"{path}.{key}"
            print(f"  {child_path}: {describe(child)}")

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
        device_response = load_json(DEVICE_LIST_FILE)

        api_base = environment.get("DEYE_API_BASE")
        access_token = token_response.get("accessToken")
        devices = device_response.get("deviceListItems") or []

        inverters = [
            device
            for device in devices
            if isinstance(device, dict)
            and device.get("deviceType") == "INVERTER"
        ]

        if len(inverters) != 1:
            raise ValueError(
                f"Expected exactly one inverter; found {len(inverters)}."
            )

        device_sn = inverters[0].get("deviceSn")

        if not api_base:
            raise ValueError("DEYE_API_BASE is missing.")

        if not access_token:
            raise ValueError("Access token is missing.")

        if not device_sn:
            raise ValueError("The inverter serial field is missing.")

        request = urllib.request.Request(
            api_base.rstrip("/") + "/v1.0/device/latest",
            data=json.dumps(
                {
                    "deviceList": [
                        device_sn
                    ]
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
