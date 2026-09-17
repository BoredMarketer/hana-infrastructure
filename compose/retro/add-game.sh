#!/usr/bin/env bash

set -euo pipefail

GAMES_JSON="/srv/data/retro/games.json"
ROM_DIR="/srv/data/retro/games/snes"

if [ "$#" -ne 2 ]; then
    echo "Usage:"
    echo "  $0 \"ROM filename.smc\" \"Game Title\""
    echo
    echo "Example:"
    echo "  $0 \"Chrono Trigger.smc\" \"Chrono Trigger\""
    exit 1
fi

ROM_FILE="$1"
TITLE="$2"
ROM_PATH="$ROM_DIR/$ROM_FILE"

if [ ! -f "$ROM_PATH" ]; then
    echo "ERROR: ROM not found:"
    echo "$ROM_PATH"
    exit 1
fi

case "${ROM_FILE,,}" in
    *.smc|*.sfc)
        ;;
    *)
        echo "ERROR: ROM must end in .smc or .sfc"
        exit 1
        ;;
esac

ID=$(printf '%s' "$TITLE" \
    | tr '[:upper:]' '[:lower:]' \
    | sed -E 's/[^a-z0-9]+/-/g; s/^-+//; s/-+$//')

python3 - "$GAMES_JSON" "$ID" "$TITLE" "$ROM_FILE" <<'PY'
import json
import sys
from pathlib import Path

json_file = Path(sys.argv[1])
game_id = sys.argv[2]
title = sys.argv[3]
rom_file = sys.argv[4]

games = json.loads(json_file.read_text())

if any(game["id"] == game_id for game in games):
    print(f"ERROR: Game ID already exists: {game_id}")
    sys.exit(1)

rom_url = f"/games/snes/{rom_file}"

if any(game["rom"] == rom_url for game in games):
    print(f"ERROR: ROM already exists in games.json: {rom_file}")
    sys.exit(1)

games.append({
    "id": game_id,
    "title": title,
    "system": "SNES",
    "rom": rom_url
})

games.sort(key=lambda game: game["title"].lower())

backup = json_file.with_suffix(".json.bak")
backup.write_text(json_file.read_text())

json_file.write_text(
    json.dumps(games, indent=2, ensure_ascii=False) + "\n"
)

print()
print("Game added successfully:")
print(f"  Title: {title}")
print(f"  ID:    {game_id}")
print(f"  ROM:   {rom_file}")
PY
