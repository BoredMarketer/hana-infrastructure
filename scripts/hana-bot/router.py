from api import summary
from keyboard import dashboard_keyboard
from telegram import edit_message, send_message

from views.home import render as home_render
from views.battery import render as battery_render
from views.energy import render as energy_render
from views.solar import render as solar_render
from views.today import render as today_render


ROUTES = {
    "home": home_render,
    "battery": battery_render,
    "energy": energy_render,
    "solar": solar_render,
    "today": today_render,
}


def normalize_screen(screen):
    return screen if screen in ROUTES else "home"


def render_screen(screen):
    screen = normalize_screen(screen)
    renderer = ROUTES[screen]

    return (
        renderer(summary()),
        dashboard_keyboard(screen),
    )


def send_dashboard(chat_id, screen="home"):
    screen = normalize_screen(screen)
    text, keyboard = render_screen(screen)

    return send_message(
        chat_id,
        text,
        reply_markup=keyboard,
    )


def handle_callback(callback):
    action = callback.get("data", "home")

    if action.startswith("refresh:"):
        action = action.split(":", 1)[1]

    action = normalize_screen(action)

    chat_id = callback["message"]["chat"]["id"]
    message_id = callback["message"]["message_id"]

    text, keyboard = render_screen(action)

    edit_message(
        chat_id,
        message_id,
        text,
        reply_markup=keyboard,
    )
