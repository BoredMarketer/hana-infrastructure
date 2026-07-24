import urllib.parse
import urllib.request

from dotenv import dotenv_values

SECRETS = "/srv/scripts/home-events/secrets/telegram.env"


def send(message, chat="HOUSEHOLD_CHAT_ID"):
    secrets = dotenv_values(SECRETS)

    token = secrets["BOT_TOKEN"]
    chat_id = secrets[chat]

    query = urllib.parse.urlencode({
        "chat_id": chat_id,
        "text": message,
    })

    url = f"https://api.telegram.org/bot{token}/sendMessage?{query}"

    with urllib.request.urlopen(url) as response:
        return response.read().decode()
