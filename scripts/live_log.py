"""What a live run did so far, one line per event, decision and error. Usage: live_log.py <run id> [lines]"""
import json
import sys
from pathlib import Path

out = []
for f in sorted(Path(__file__).parents[1].glob(f"var/runs/{sys.argv[1]}*/traces/*.jsonl")):
    for line in f.read_text().splitlines():
        r = json.loads(line)
        if r["type"] in ("event", "gate", "owner_answer", "recovered") or r.get("error") or str(r.get("result", "")).startswith("refused"):
            what = r.get("reason") or r.get("error") or r.get("answer") or r.get("payload") or r.get("result") or ""
            out.append(f"{r['at'][5:16]} {r['type']} {r.get('kind') or r.get('action') or r.get('person') or r.get('agent') or r.get('tool') or ''} {r.get('lead_id') or ''} {r.get('verdict') or ''} {str(what)[:260]}")
print("\n".join(out[-int(sys.argv[2]) if len(sys.argv) > 2 else 0:]))
