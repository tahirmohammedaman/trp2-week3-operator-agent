"""Prints what one live run has done so far. Reads its database only. Usage: scripts/run_state.py <run id>"""
import json
import sqlite3
import sys

d = sqlite3.connect(f"file:var/runs/{sys.argv[1]}/state.db?mode=ro", uri=True)
for r in d.execute("SELECT event_id, state, substr(answer, 1, 170) FROM events ORDER BY received"):
    print(r[0][-14:], r[1], (r[2] or "")[-110:])
for (lead,) in d.execute("SELECT DISTINCT lead_id FROM outbox WHERE lead_id IS NOT NULL ORDER BY 1").fetchall():
    done = [(json.loads(a).get("stage") or n) + ("" if s == "done" else f"[{s}]") for n, a, s in d.execute("SELECT action, args, state FROM outbox WHERE lead_id=? ORDER BY created", (lead,))]
    print(lead, done)
print(json.loads((d.execute("SELECT v FROM kv WHERE k='approvals'").fetchone() or ["{}"])[0]))
