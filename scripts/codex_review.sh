#!/bin/sh
# Ask Codex to review this repository. Read-only. Usage: scripts/codex_review.sh <prompt file> <output file>
exec codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="high" -s read-only --skip-git-repo-check -C "$(dirname "$0")/.." -o "$2" - < "$1"
