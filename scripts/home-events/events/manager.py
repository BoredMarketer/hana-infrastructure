from events import battery
from events import grid

EVENT_HANDLERS = [
    battery.check,
    grid.check,
]


def collect(summary, state, config):
    events = []

    for handler in EVENT_HANDLERS:
        events.extend(handler(summary, state, config))

    return events
