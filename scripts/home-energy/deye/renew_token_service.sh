#!/bin/bash

set -u

SCRIPT="/srv/scripts/home-energy/deye/renew_token.py"
COMPOSE_DIR="/srv/compose/node-red"

"$SCRIPT"
rc=$?

case "$rc" in
    0)
        echo "Deye token renewal not required."
        exit 0
        ;;

    10)
        echo "Deye token was renewed. Restarting Node-RED."

        cd "$COMPOSE_DIR" || exit 1

        docker compose restart node-red || exit 1

        echo "Waiting for Node-RED to initialize..."
        sleep 15

        if ! docker inspect \
            --format '{{.State.Status}}' node-red 2>/dev/null |
            grep -q '^running$'; then

            echo "ERROR: Node-RED is not running after restart."
            exit 1
        fi

        echo "Node-RED restarted successfully."
        exit 0
        ;;

    *)
        echo "ERROR: Deye token renewal failed with exit code $rc."
        exit "$rc"
        ;;
esac
