"""Read-only exploration of one open session, saved to var/probe/<run>/explore.jsonl."""
import asyncio, json, sys, time
from operator_agent.config import VAR, redact
from operator_agent.world.mcp_http import McpHttpClient
run = sys.argv[1]; D = VAR/"probe"/run
async def main():
    w = json.loads((D/"session.json").read_text())["world"]
    c = McpHttpClient(w["mcp_url"], w["operator_token"], name="operator"); out = (D/"explore.jsonl").open("a")
    async def call(t, a):
        t0=time.time()
        try: r = await c.call(t, a, timeout_s=60)
        except Exception as e: r = {"ERR": f"{type(e).__name__} {e}", "data": getattr(e, "data", None)}
        out.write(json.dumps({"tool": t, "args": a, "result": redact(r)})+"\n"); out.flush()
        print(f"--- [{time.time()-t0:.1f}s] {t} {json.dumps(a)}\n{json.dumps(redact(r))[:3500]}", flush=True); return r
    calls = json.loads(sys.argv[2])
    for t, a in calls: await call(t, a)
    await c.close()
asyncio.run(main())
