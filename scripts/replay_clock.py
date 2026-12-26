"""Replays three follow-ups that were skipped in the third full run, with and without the 'now' line. Calls the real model 18 times.

uv run python scripts/replay_clock.py > evals/evidence/clock/results.txt
Columns: step, with the line or not, attempt, number of mails, the model's reason."""
import asyncio
import glob
import json
import sys
from datetime import datetime

sys.path.insert(0, "src")
from operator_agent import llm  # noqa: E402

RUN = "evals/evidence/third-full-week"
STEPS = ("evt_0011:baystitch", "evt_0012:wispbar", "evt_0015:coalfin")
ROUTE = [{"provider": "claude-cli", "name": "claude-sonnet-5-6", "effort": "low"}]


def rows():
    for f in glob.glob(f"{RUN}/traces/*.jsonl"):
        yield from (json.loads(line) for line in open(f))


def block(ref: str) -> str:
    return open(glob.glob(f"{RUN}/**/{ref}*", recursive=True)[0]).read()


async def replay(r: dict, clock: bool, k: int, slots: asyncio.Semaphore) -> tuple:
    user = "\n\n".join(f"## {b['block']}\n{block(b['text'])}" for b in r["context"] if block(b["text"]).strip())
    if clock:
        now = datetime.fromisoformat(r["at"].replace("Z", "+00:00"))
        user = f"## now\n{now:%A %d %B %Y, %H:%M}. This is the only clock of this business. If you were given another date anywhere else, it is wrong here.\n\n" + user
    async with slots:
        d = (await llm.ask(ROUTE, block(r["instructions"]), user, timeout_s=60)).data
    return r["step_id"], clock, k, len(d.get("actions") or []), str(d.get("why"))[:150]


async def main() -> None:
    calls = [r for r in rows() if r["type"] == "model_call" and r["agent"] == "outreach" and r["step_id"] in STEPS]
    slots = asyncio.Semaphore(6)
    for line in sorted(await asyncio.gather(*[replay(r, c, k, slots) for r in calls for c in (False, True) for k in range(3)])):
        print(line)


asyncio.run(main())
