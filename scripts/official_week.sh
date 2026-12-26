#!/bin/sh
# The four simulated weeks behind RESULTS.md. The process is killed twice on purpose: after the 40th write left and before its
# answer was saved, and after the 150th plan was saved and before it was carried out. Each time the same command is run again.
# Usage: scripts/official_week.sh [home]    Run it again if it stops because the models are out of quota.
set -u
cd "$(dirname "$0")/.."
home=${1:-var/week}
while :; do
    if [ ! -e "$home/killed-1" ]; then at=after_send:40; mark=killed-1
    elif [ ! -e "$home/killed-2" ]; then at=after_plan:150; mark=killed-2
    else at=; mark=; fi
    OPERATOR_CRASH_AT=$at uv run operator-agent week --home "$home"
    code=$?
    if [ $code -eq 137 ] && [ -n "$mark" ]; then
        date -u +%FT%TZ > "$home/$mark"
        echo "killed at $at, starting again"
        continue
    fi
    [ $code -eq 0 ] || exit $code
    break
done
rm -rf traces/week memory/week-*
mkdir -p traces/week memory
cp -r "$home/traces" traces/week/traces
cp "$home/code.txt" "$home/judge.json" "$home/summary.json" "$home/killed-1" "$home/killed-2" traces/week/
cp -r "$home"/memory/* memory/
uv run python scripts/pack_blocks.py
