"""Read-only calls into a live run: metrics, leads, orders. Usage: peek.py <run_id>"""
import asyncio, json, sys
from operator_agent.config import VAR
from operator_agent.world.client import LiveTransport

async def main(run):
    t = LiveTransport(json.loads((VAR / "runs" / run / "session.json").read_text())["world"])
    for tool in ("world_channel_metrics", "crm_list_leads", "calendar_list_bookings"):
        try: print(tool, json.dumps(await t(tool, {}))[:1500])
        except Exception as e: print(tool, repr(e)[:200])
    v = await t("view", {})
    print(json.dumps(v.get("run", v))[:1800])
    await t.close()
asyncio.run(main(sys.argv[1]))
