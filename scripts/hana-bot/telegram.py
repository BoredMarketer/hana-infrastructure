import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from dotenv import dotenv_values


BASE = Path(__file__).resolve().parent
SECRETS = BASE / "secrets" / "telegram.env"

CONFIG = dotenv_values(SECRETS)
TOKEN = CONFIG["BOT_TOKEN"]


class TelegramError(Exception):
    pass


def api(method, payload=None):
    payload = payload or {}
    url = f"https://api.telegram.org/bot{TOKEN}/{method}"
    data = urllib.parse.urlencode(payload).encode()

    try:
        with urllib.request.urlopen(url, data=data, timeout=40) as response:
            result = json.load(response)

    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")

        try:
            description = json.loads(body).get("description", body)
        except json.JSONDecodeError:
            description = body

        raise TelegramError(
            f"{method} failed with HTTP {exc.code}: {description}"
        ) from exc

    except urllib.error.URLError as exc:
        raise TelegramError(
            f"{method} failed: {exc.reason}"
        ) from exc

    if not result.get("ok", False):
        raise TelegramError(
            f"{method} failed: {result.get('description', 'unknown error')}"
        )

    return result


def get_updates(offset=None, timeout=30):
    payload = {"timeout": timeout}

    if offset is not None:
        payload["offset"] = offset

    return api("getUpdates", payload)


def send_message(chat_id, text, reply_markup=None):
    payload = {
        "chat_id": chat_id,
        "text": text,
    }

    if reply_markup is not None:
        payload["reply_markup"] = json.dumps(reply_markup)

    return api("sendMessage", payload)


def edit_message(chat_id, message_id, text, reply_markup=None):
    payload = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
    }

    if reply_markup is not None:
        payload["reply_markup"] = json.dumps(reply_markup)

    try:
        return api("editMessageText", payload)

    except TelegramError as exc:
        message = str(exc).lower()

        if "message is not modified" in message:
            return None

        raise


def answer_callback(callback_id):
    try:
        return api(
            "answerCallbackQuery",
            {"callback_query_id": callback_id},
        )

    except TelegramError as exc:
        message = str(exc).lower()

        if "query is too old" in message:
            return None

        if "query id is invalid" in message:
            return None

        raise


def set_commands():
    commands = [
        {
            "command": "start",
            "description": "Create a new interactive dashboard",
        },
        {
            "command": "status",
            "description": "Show the Home dashboard",
        },
        {
            "command": "battery",
            "description": "View battery status",
        },
        {
            "command": "energy",
            "description": "View energy flow",
        },
        {
            "command": "solar",
            "description": "View solar production",
        },
        {
            "command": "today",
            "description": "View today's energy summary",
        },
        {
            "command": "refresh",
            "description": "Refresh the Home dashboard",
        },
        {
            "command": "help",
            "description": "Show available commands",
        },
    ]

    return api(
        "setMyCommands",
        {
            "commands": json.dumps(commands),
        },
    )


def set_description():
    description = (
        "Hana Home Energy Bot\n\n"
        "Use /start to open the interactive home energy dashboard.\n\n"
        "The bot also sends automatic notifications for grid outages, "
        "grid restoration, and battery warnings."
    )

    return api(
        "setMyDescription",
        {
            "description": description,
        },
    )


def set_short_description():
    description = (
        "Home energy dashboard and automatic system alerts."
    )

    return api(
        "setMyShortDescription",
        {
            "short_description": description,
        },
    )


def configure_bot():
    set_commands()
    set_description()
    set_short_description()
