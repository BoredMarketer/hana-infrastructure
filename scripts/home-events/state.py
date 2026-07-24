#!/usr/bin/env python3

import json
import os


class StateManager:
    def __init__(self, filename):
        self.filename = filename
        self.state = self.load()

    def load(self):
        if not os.path.exists(self.filename):
            return {}

        with open(self.filename, "r") as f:
            return json.load(f)

    def save(self):
        with open(self.filename, "w") as f:
            json.dump(self.state, f, indent=2)

    def get(self, key, default=None):
        return self.state.get(key, default)

    def set(self, key, value):
        self.state[key] = value
        self.save()
