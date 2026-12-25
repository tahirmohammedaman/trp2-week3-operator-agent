"""One JSON line per step: trigger, agent, what entered its context, model and cost, actions and why, and each world call.

Static context blocks (rules, offer) are stored once under blocks/ and referenced by hash, so a trace stays readable and complete.
"""

from __future__ import annotations

import contextvars
import hashlib
import json
import time
from pathlib import Path

from .config import redact

current: contextvars.ContextVar[dict | None] = contextvars.ContextVar("trace_step", default=None)


class Trace:
    def __init__(self, folder: Path, clock):
        self.dir, self.clock = folder, clock
        (folder / "blocks").mkdir(parents=True, exist_ok=True)

    def block(self, name: str, text: str) -> str:
        h = hashlib.sha256(text.encode()).hexdigest()[:12]
        p = self.dir / "blocks" / f"{name}-{h}.txt"
        if not p.exists():
            p.write_text(redact(text))
        return p.name

    def write(self, row: dict) -> None:
        v = self.clock()
        row = {"at": v, "wall": round(time.time(), 2), **row}
        with (self.dir / f"{v[:10] or 'start'}.jsonl").open("a") as f:
            f.write(json.dumps(redact(row), ensure_ascii=False, default=str) + "\n")

    def call(self, tool: str, args: dict, status: str, replayed: bool, seconds: float) -> None:
        step = current.get() or {}
        self.write({"type": "world_call", "step_id": step.get("step_id"), "agent": step.get("agent"), "tool": tool, "args": args,
                    "status": status, "replayed": replayed, "seconds": round(seconds, 2)})
