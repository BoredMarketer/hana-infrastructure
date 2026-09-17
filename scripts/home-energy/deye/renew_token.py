#!/usr/bin/env python3

import hashlib
import json
import os
import shutil
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ENV_FILE = Path("/srv/data/node-red/secrets/deye.env")
TOKEN_FILE = Path("/srv/data/node-red/secrets/deye-token.json")

# Check daily, but only renew once the current token file reaches this age.
RENEW_AFTER_DAYS = 45


def log(message):
    print(f"{datetime.now(timezone.utc).isoformat()} {message}", flush=True)


def load_env(path):
    values = {}

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()

    return values


def token_age_days(path):
    modified = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
    return (datetime.now(timezone.utc) - modified).total_seconds() / 86400


def request_new_token(env):
    required = [
        "DEYE_API_BASE",
        "DEYE_APP_ID",
        "DEYE_APP_SECRET",
        "DEYE_ACCOUNT_EMAIL",
        "DEYE_ACCOUNT_PASSWORD",
    ]

    missing = [key for key in required if not env.get(key)]

    if missing:
        raise RuntimeError(
            "Missing required configuration: " + ", ".join(missing)
        )

    password_hash = hashlib.sha256(
        env["DEYE_ACCOUNT_PASSWORD"].encode("utf-8")
    ).hexdigest()

    query = urllib.parse.urlencode({
        "appId": env["DEYE_APP_ID"]
    })

    url = (
        env["DEYE_API_BASE"].rstrip("/")
        + "/v1.0/account/token?"
        + query
    )

    payload = {
        "appSecret": env["DEYE_APP_SECRET"],
        "email": env["DEYE_ACCOUNT_EMAIL"],
        "password": password_hash,
    }

    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(
                response.read().decode("utf-8")
            )
    except urllib.error.HTTPError as exc:
        # Do not print the response body in case the provider ever
        # includes sensitive request information.
        raise RuntimeError(
            f"Deye authentication returned HTTP {exc.code}"
        ) from exc

    if result.get("success") is not True:
        raise RuntimeError(
            "Deye authentication failed: "
            f"code={result.get('code')} "
            f"message={result.get('msg')}"
        )

    if not result.get("accessToken"):
        raise RuntimeError(
            "Deye authentication succeeded but returned no access token"
        )

    if not result.get("refreshToken"):
        raise RuntimeError(
            "Deye authentication succeeded but returned no refresh token"
        )

    return result


def validate_token(env, token):
    url = (
        env["DEYE_API_BASE"].rstrip("/")
        + "/v1.0/station/list"
    )

    payload = {
        "page": 1,
        "size": 1,
    }

    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token['accessToken']}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(
                response.read().decode("utf-8")
            )
    except urllib.error.HTTPError as exc:
        raise RuntimeError(
            f"Token validation returned HTTP {exc.code}"
        ) from exc

    if result.get("success") is not True:
        raise RuntimeError(
            "New token failed validation: "
            f"code={result.get('code')} "
            f"message={result.get('msg')}"
        )



def prune_token_backups(path, keep=3):
    backups = sorted(
        path.parent.glob(f"{path.name}.bak-*"),
        key=lambda p: p.name,
        reverse=True,
    )

    for old_backup in backups[keep:]:
        old_backup.unlink()
        log(f"Removed old token backup {old_backup}")


def atomic_write_token(path, token):
    path.parent.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")

    # Preserve the ownership of the existing token file so Node-RED
    # can continue reading the replacement after renewal.
    if path.exists():
        existing_stat = path.stat()
        target_uid = existing_stat.st_uid
        target_gid = existing_stat.st_gid

        backup = path.with_name(
            f"{path.name}.bak-{stamp}"
        )
        shutil.copy2(path, backup)
        os.chown(backup, target_uid, target_gid)
        os.chmod(backup, 0o600)
        log(f"Existing token backed up to {backup}")
    else:
        # Node-RED data on Hana is owned by UID/GID 1000.
        target_uid = 1000
        target_gid = 1000

    fd, temporary_name = tempfile.mkstemp(
        prefix=".deye-token-",
        suffix=".tmp",
        dir=path.parent,
    )

    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(token, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())

        os.chown(temporary_name, target_uid, target_gid)
        os.chmod(temporary_name, 0o600)

        os.replace(temporary_name, path)

    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)


def main():
    if not ENV_FILE.exists():
        raise RuntimeError(f"Configuration file missing: {ENV_FILE}")

    env = load_env(ENV_FILE)

    if TOKEN_FILE.exists():
        age = token_age_days(TOKEN_FILE)

        log(f"Current Deye token age: {age:.1f} days")

        if age < RENEW_AFTER_DAYS:
            log(
                f"Token is younger than {RENEW_AFTER_DAYS} days; "
                "renewal not required."
            )
            return 0

    else:
        log("Token file is missing; requesting a new token.")

    log("Requesting new Deye access token.")

    token = request_new_token(env)

    log(
        "Deye issued a new token successfully "
        f"(expiresIn={token.get('expiresIn')})."
    )

    log("Validating new token against Deye API.")
    validate_token(env, token)

    log("New token validated successfully.")

    atomic_write_token(TOKEN_FILE, token)
    prune_token_backups(TOKEN_FILE, keep=3)

    log("New token installed successfully.")
    log("NODE_RED_RELOAD_REQUIRED")
    return 10


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        log(f"ERROR: {exc}")
        sys.exit(1)
