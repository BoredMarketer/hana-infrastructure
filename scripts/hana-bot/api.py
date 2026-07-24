import json
import urllib.request
import yaml
from pathlib import Path

BASE = Path(__file__).resolve().parent

with open(BASE / "config.yaml") as f:
    CONFIG = yaml.safe_load(f)


def summary():
    url = CONFIG["api"]["base_url"] + "/summary"

    with urllib.request.urlopen(url, timeout=5) as response:
        return json.load(response)
