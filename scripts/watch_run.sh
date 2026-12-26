#!/bin/sh
# Wait until a live run ends, or until it enters a phase. Usage: scripts/watch_run.sh <run id> [most minutes] [phase]
cd "$(dirname "$0")/.."
end=$(($(date +%s) + ${2:-25} * 60))
want='"ended": true|run closed or token expired'
[ -n "${3:-}" ] && want="$want|\"phase\": \\{\"id\": \"$3\""
while [ "$(date +%s)" -lt "$end" ]; do
    sleep 20
    timeout 40 uv run python scripts/peek.py "$1" > var/peek.txt 2>&1
    grep -qE "$want" var/peek.txt && break
done
date
cut -c1-400 var/peek.txt | tail -8
