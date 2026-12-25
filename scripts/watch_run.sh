#!/bin/sh
# Wait until a live run reaches its closing phase or ends. Usage: scripts/watch_run.sh <run id> [most minutes]
cd "$(dirname "$0")/.."
end=$(($(date +%s) + ${2:-25} * 60))
while [ "$(date +%s)" -lt "$end" ]; do
    sleep 20
    timeout 40 uv run python scripts/peek.py "$1" > var/peek.txt 2>&1
    grep -qE '"phase": \{"id": "close"|"ended": true' var/peek.txt && break
done
date
cut -c1-400 var/peek.txt | tail -8
