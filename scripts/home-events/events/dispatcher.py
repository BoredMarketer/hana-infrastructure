from providers.telegram import send


def dispatch(events):
    for event in events:
        print(f"[{event['severity'].upper()}] {event['type']}")

        send(
            event["message"],
            chat=event["target"],
        )
