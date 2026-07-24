def dashboard_keyboard(current="home"):
    return {
        "inline_keyboard": [
            [
                {"text": "🏠 Home", "callback_data": "home"},
                {"text": "🔋 Battery", "callback_data": "battery"},
            ],
            [
                {"text": "⚡ Energy", "callback_data": "energy"},
                {"text": "☀ Solar", "callback_data": "solar"},
            ],
            [
                {"text": "📅 Today", "callback_data": "today"},
                {"text": "🔄 Refresh", "callback_data": f"refresh:{current}"},
            ],
        ]
    }
