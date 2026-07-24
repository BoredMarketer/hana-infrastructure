#!/usr/bin/env bash

set -uo pipefail

HOST_NAME="$(hostname)"
WARNINGS=0
CRITICALS=0

if [[ -t 1 ]]; then
    GREEN=$'\033[0;32m'
    YELLOW=$'\033[0;33m'
    RED=$'\033[0;31m'
    BOLD=$'\033[1m'
    RESET=$'\033[0m'
else
    GREEN=""
    YELLOW=""
    RED=""
    BOLD=""
    RESET=""
fi

ok() {
    printf '%s✓%s %s\n' "$GREEN" "$RESET" "$1"
}

warn() {
    printf '%s⚠%s %s\n' "$YELLOW" "$RESET" "$1"
    WARNINGS=$((WARNINGS + 1))
}

critical() {
    printf '%s✗%s %s\n' "$RED" "$RESET" "$1"
    CRITICALS=$((CRITICALS + 1))
}

human_age() {
    local seconds="$1"

    if (( seconds < 60 )); then
        printf '%s sec' "$seconds"
    elif (( seconds < 3600 )); then
        printf '%s min' "$((seconds / 60))"
    elif (( seconds < 86400 )); then
        printf '%s hr' "$((seconds / 3600))"
    else
        printf '%s day' "$((seconds / 86400))"
    fi
}

service_age() {
    local service="$1"
    local exit_monotonic_us
    local uptime_us

    exit_monotonic_us="$(systemctl show "$service" \
        --property=ExecMainExitTimestampMonotonic \
        --value 2>/dev/null || true)"

    [[ "$exit_monotonic_us" =~ ^[0-9]+$ ]] || return 1
    (( exit_monotonic_us > 0 )) || return 1

    uptime_us="$(awk '{printf "%.0f", $1 * 1000000}' /proc/uptime)"

    if (( exit_monotonic_us > uptime_us )); then
        return 1
    fi

    printf '%s' "$(((uptime_us - exit_monotonic_us) / 1000000))"
}

printf '%s========================================%s\n' "$BOLD" "$RESET"
printf '%s%s HEALTH REPORT%s\n' "$BOLD" "${HOST_NAME^^}" "$RESET"
printf '%s========================================%s\n\n' "$BOLD" "$RESET"

# Host uptime
UPTIME_SECONDS="$(cut -d. -f1 /proc/uptime)"
ok "Host uptime: $(human_age "$UPTIME_SECONDS")"

# Docker
if ! command -v docker >/dev/null 2>&1; then
    critical "Docker command is not installed"
elif ! docker info >/dev/null 2>&1; then
    critical "Docker daemon is unavailable"
else
    RUNNING_CONTAINERS="$(docker ps -q | wc -l)"
    UNHEALTHY_CONTAINERS="$(
        docker ps \
            --filter health=unhealthy \
            --format '{{.Names}}' |
            paste -sd ', ' -
    )"
    RESTARTING_CONTAINERS="$(
        docker ps \
            --filter status=restarting \
            --format '{{.Names}}' |
            paste -sd ', ' -
    )"

    if [[ -n "$UNHEALTHY_CONTAINERS" ]]; then
        critical "Docker: ${RUNNING_CONTAINERS} running; unhealthy: ${UNHEALTHY_CONTAINERS}"
    elif [[ -n "$RESTARTING_CONTAINERS" ]]; then
        critical "Docker: ${RUNNING_CONTAINERS} running; restarting: ${RESTARTING_CONTAINERS}"
    else
        ok "Docker: ${RUNNING_CONTAINERS} containers running"
    fi
fi

# Root filesystem
ROOT_USE="$(df --output=pcent / | tail -1 | tr -dc '0-9')"
ROOT_FREE="$(df -h --output=avail / | tail -1 | xargs)"

if (( ROOT_USE >= 90 )); then
    critical "Disk: ${ROOT_USE}% used; ${ROOT_FREE} available"
elif (( ROOT_USE >= 80 )); then
    warn "Disk: ${ROOT_USE}% used; ${ROOT_FREE} available"
else
    ok "Disk: ${ROOT_USE}% used; ${ROOT_FREE} available"
fi

# Memory
read -r MEM_TOTAL MEM_AVAILABLE < <(
    awk '
        /MemTotal:/     {total=$2}
        /MemAvailable:/ {available=$2}
        END {print total, available}
    ' /proc/meminfo
)

MEM_USED=$((MEM_TOTAL - MEM_AVAILABLE))
MEM_PERCENT=$((MEM_USED * 100 / MEM_TOTAL))
MEM_USED_GIB="$(awk -v kb="$MEM_USED" 'BEGIN {printf "%.1f", kb/1024/1024}')"
MEM_TOTAL_GIB="$(awk -v kb="$MEM_TOTAL" 'BEGIN {printf "%.1f", kb/1024/1024}')"

if (( MEM_PERCENT >= 90 )); then
    critical "Memory: ${MEM_USED_GIB}/${MEM_TOTAL_GIB} GiB used (${MEM_PERCENT}%)"
elif (( MEM_PERCENT >= 80 )); then
    warn "Memory: ${MEM_USED_GIB}/${MEM_TOTAL_GIB} GiB used (${MEM_PERCENT}%)"
else
    ok "Memory: ${MEM_USED_GIB}/${MEM_TOTAL_GIB} GiB used (${MEM_PERCENT}%)"
fi

# Tailscale
if ! command -v tailscale >/dev/null 2>&1; then
    warn "Tailscale command is not installed"
elif TAILSCALE_IP="$(tailscale ip -4 2>/dev/null)" && [[ -n "$TAILSCALE_IP" ]]; then
    ok "Tailscale: connected at ${TAILSCALE_IP}"
else
    critical "Tailscale: disconnected"
fi

# UFW
if ! command -v ufw >/dev/null 2>&1; then
    warn "UFW is not installed"
elif sudo -n ufw status 2>/dev/null | grep -q '^Status: active'; then
    ok "UFW: active"
elif ufw status 2>/dev/null | grep -q '^Status: active'; then
    ok "UFW: active"
elif systemctl is-active --quiet ufw.service &&
     systemctl is-enabled --quiet ufw.service; then
    ok "UFW: active"
else
    critical "UFW: inactive or status unavailable"
fi

# Failed systemd units
FAILED_UNITS="$(
    systemctl list-units \
        --state=failed \
        --no-legend \
        --plain 2>/dev/null |
        awk '{print $1}'
)"

if [[ -z "$FAILED_UNITS" ]]; then
    ok "Failed systemd units: none"
else
    critical "Failed systemd units: $(echo "$FAILED_UNITS" | paste -sd ', ' -)"
fi

# Core homelab timer services
for SERVICE_SPEC in \
    "hana-energy-telemetry.service|Energy telemetry|300" \
    "hana-weather-collector.service|Weather collector|1800" \
    "hana-battery-forecast.service|Battery forecast|1800" \
    "hana-public-data-publisher.service|Public data publisher|300"
do
    IFS='|' read -r SERVICE LABEL MAX_AGE <<<"$SERVICE_SPEC"

    if ! systemctl list-unit-files "$SERVICE" --no-legend 2>/dev/null |
        grep -q "^${SERVICE}"; then
        warn "${LABEL}: service not found"
        continue
    fi

    AGE="$(service_age "$SERVICE" || true)"
    RESULT="$(systemctl show "$SERVICE" --property=Result --value 2>/dev/null || true)"

    if [[ "$RESULT" == "failed" ]]; then
        critical "${LABEL}: last run failed"
    elif [[ -z "$AGE" ]]; then
        warn "${LABEL}: no completed run found"
    elif (( AGE > MAX_AGE )); then
        warn "${LABEL}: last completed $(human_age "$AGE") ago"
    else
        ok "${LABEL}: last completed $(human_age "$AGE") ago"
    fi
done

# Backup freshness
if [[ ! -d /srv/backups ]]; then
    warn "Backups: /srv/backups does not exist"
else
    NEWEST_BACKUP="$(
        find /srv/backups -type f -printf '%T@ %p\n' 2>/dev/null |
            sort -nr |
            head -1
    )"

    if [[ -z "$NEWEST_BACKUP" ]]; then
        warn "Backups: no backup files found"
    else
        BACKUP_EPOCH="${NEWEST_BACKUP%% *}"
        BACKUP_PATH="${NEWEST_BACKUP#* }"
        BACKUP_EPOCH="${BACKUP_EPOCH%.*}"
        BACKUP_AGE="$(($(date +%s) - BACKUP_EPOCH))"

        if (( BACKUP_AGE > 604800 )); then
            critical "Newest backup: $(human_age "$BACKUP_AGE") ago (${BACKUP_PATH})"
        elif (( BACKUP_AGE > 172800 )); then
            warn "Newest backup: $(human_age "$BACKUP_AGE") ago (${BACKUP_PATH})"
        else
            ok "Newest backup: $(human_age "$BACKUP_AGE") ago"
        fi
    fi
fi

printf '\n%s========================================%s\n' "$BOLD" "$RESET"

if (( CRITICALS > 0 )); then
    printf '%sOverall: CRITICAL%s — %s critical, %s warning\n' \
        "$RED" "$RESET" "$CRITICALS" "$WARNINGS"
    EXIT_CODE=2
elif (( WARNINGS > 0 )); then
    printf '%sOverall: WARNING%s — %s warning\n' \
        "$YELLOW" "$RESET" "$WARNINGS"
    EXIT_CODE=1
else
    printf '%sOverall: HEALTHY%s\n' "$GREEN" "$RESET"
    EXIT_CODE=0
fi

printf '%s========================================%s\n' "$BOLD" "$RESET"

exit "$EXIT_CODE"
