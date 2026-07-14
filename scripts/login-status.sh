#!/usr/bin/env bash

set -euo pipefail

HOSTNAME=$(hostname)
UPTIME=$(uptime -p)

RUNNING_CONTAINERS=$(docker ps -q | wc -l)

ROOT_USAGE=$(df -h / | awk 'NR==2 {print $5}')
SRV_USAGE=$(df -h /srv | awk 'NR==2 {print $5}')

read MEM_TOTAL MEM_USED < <(
free -h | awk '/^Mem:/ {print $2, $3}'
)

echo
echo "------------------------------------------------------------"
echo " Hana Homelab"
echo "------------------------------------------------------------"
echo
echo "Host"
echo "  Hostname : $HOSTNAME"
echo "  Uptime   : $UPTIME"
echo
echo "Docker"
echo "  Running Containers : $RUNNING_CONTAINERS"
echo
echo "Resources"
echo "  Root (/) : $ROOT_USAGE"
echo "  /srv     : $SRV_USAGE"
echo "  Memory   : $MEM_USED / $MEM_TOTAL"
echo
echo "------------------------------------------------------------"
echo
