# Hana Retro Café

Browser-based SNES game library running on Hana.

## Access

Public:

https://retro.ikabbod.com

Homepage:

Retro Café is listed under Games on the Hana Homepage.

## Architecture

Browser
  -> Cloudflare
  -> Cloudflare Tunnel
  -> retro:80
  -> Nginx
  -> EmulatorJS / SNES9x

The actual SNES emulation runs in the browser.

## Important Locations

Docker Compose:

/srv/compose/retro/compose.yml

Game management script:

/srv/compose/retro/add-game.sh

Web application:

/srv/data/retro/

Game database:

/srv/data/retro/games.json

SNES ROMs:

/srv/data/retro/games/snes/

## Adding a Game

### 1. Copy the archive from Windows

Run from Windows PowerShell:

scp "$env:USERPROFILE\OneDrive\Documents\ROMs\GAME.7z" bodie@hana:/srv/data/retro/games/snes/

### 2. SSH into Hana

ssh hana

### 3. Go to the ROM directory

cd /srv/data/retro/games/snes

### 4. Inspect the archive

7z l "GAME.7z"

Find the desired .smc or .sfc file.

Common tags:

(U)       USA
(E)       Europe
(J)       Japan
[T+Eng]   English translation
[b]       Bad dump
[h]       Modified/hacked ROM
[f]       Fixed ROM
[t]       Trainer

Prefer a normal clean dump when available.

Avoid [b] variants when a better version exists.

### 5. Extract the desired ROM

Example:

7z e "GAME.7z" "GAME (U).smc"

### 6. Rename it if necessary

Simple filenames are easier to maintain.

Example:

mv "GAME (U).smc" "GAME.smc"

### 7. Validate the ROM

file "GAME.smc"

It should identify the file as a Super NES ROM image.

### 8. Add the game to Retro Café

Run:

/srv/compose/retro/add-game.sh "GAME.smc" "Game Title"

Example:

/srv/compose/retro/add-game.sh "Chrono Trigger.smc" "Chrono Trigger"

The script automatically:

- verifies that the ROM exists
- verifies .smc or .sfc format
- creates the game ID
- checks for duplicate games
- backs up games.json
- adds the game
- alphabetizes the library

No Docker restart is required.

Refresh:

https://retro.ikabbod.com

The new game should appear automatically.

## Current Games

- Front Mission
- Front Mission: Gun Hazard
- Metal Marines

## Check Installed ROMs

ls -lh /srv/data/retro/games/snes/*.smc /srv/data/retro/games/snes/*.sfc 2>/dev/null

## Check Game Library

python3 -m json.tool /srv/data/retro/games.json

## Container Management

Status:

cd /srv/compose/retro
sudo docker compose ps

Restart:

sudo docker compose restart

Logs:

sudo docker compose logs --tail=100

Stop:

sudo docker compose down

Start:

sudo docker compose up -d

## Emulator

Frontend: EmulatorJS

Core: SNES9x

Player size: 960x720

Aspect ratio: 4:3

## Cloudflare

Hostname:

retro.ikabbod.com

Tunnel service:

http://retro:80

## Notes

The .7z archives are not required for gameplay after the desired .smc or .sfc ROM has been extracted.

Only use ROM files you are legally entitled to use.
