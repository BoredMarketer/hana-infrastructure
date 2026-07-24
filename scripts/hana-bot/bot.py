import time
from pathlib import Path

from dotenv import dotenv_values

from router import handle_callback, send_dashboard
from telegram import (
    TelegramError,
    answer_callback,
    configure_bot,
    get_updates,
    send_message,
)


BASE = Path(__file__).resolve().parent
SECRETS = dotenv_values(BASE / "secrets" / "telegram.env")
ALLOWED_CHAT_ID = int(SECRETS["HOUSEHOLD_CHAT_ID"])


HELP_TEXT = """🏠 Hana Home Energy Bot

Available commands

/start
Create a new interactive dashboard.

/status
Show the Home dashboard.

/battery
View battery status.

/energy
View current energy flow.

/solar
View solar production.

/today
View today's energy summary.

/refresh
Create a refreshed Home dashboard.

/help
Show this help message.

Automatic notifications

• ⚡ Grid power lost
• ✅ Grid power restored
• 🔋 Battery warning while grid power is unavailable
"""


COMMAND_SCREENS = {
    "/start": "home",
    "/home": "home",
    "/status": "home",
    "/battery": "battery",
    "/energy": "energy",
    "/solar": "solar",
    "/today": "today",
    "/refresh": "home",
}


def initial_offset():
    pending = get_updates(timeout=0).get("result", [])

    if not pending:
        return None

    return pending[-1]["update_id"] + 1


def normalize_command(text):
    command = text.strip().split(maxsplit=1)[0].lower()

    # Telegram group commands can arrive as /status@BotUsername.
    if "@" in command:
        command = command.split("@", 1)[0]

    return command


def configure_telegram_profile():
    try:
        configure_bot()
        print("Telegram commands and bot descriptions configured.")

    except TelegramError as exc:
        # A temporary Telegram API problem should not stop dashboard polling.
        print(f"Telegram profile configuration warning: {exc}")


def handle_message(message):
    chat_id = message["chat"]["id"]

    if chat_id != ALLOWED_CHAT_ID:
        return

    text = message.get("text", "")
    command = normalize_command(text)

    if command == "/help":
        send_message(chat_id, HELP_TEXT)
        return

    screen = COMMAND_SCREENS.get(command)

    if screen is not None:
        # Commands deliberately create a new message. This restores the
        # dashboard after the user clears the chat or deletes an old one.
        send_dashboard(chat_id, screen)


def main():
    configure_telegram_profile()

    offset = initial_offset()

    print("Hana Bot started...")

    while True:
        try:
            updates = get_updates(offset)

            for update in updates.get("result", []):
                offset = update["update_id"] + 1

                try:
                    if "callback_query" in update:
                        callback = update["callback_query"]
                        chat_id = callback["message"]["chat"]["id"]

                        answer_callback(callback["id"])

                        if chat_id == ALLOWED_CHAT_ID:
                            handle_callback(callback)

                        continue

                    message = update.get("message")

                    if message:
                        handle_message(message)

                except TelegramError as exc:
                    print(f"Telegram update error: {exc}")

                except Exception as exc:
                    print(f"Update error: {exc}")

        except KeyboardInterrupt:
            print("\nHana Bot stopped.")
            break

        except Exception as exc:
            print(f"Bot loop error: {exc}")
            time.sleep(5)


if __name__ == "__main__":
    main()
