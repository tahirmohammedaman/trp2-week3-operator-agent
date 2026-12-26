"""Call one world tool in a recorded session: world_call.py RUN_ID TOOL 'JSON'."""
import asyncio, json, sys
from operator_agent.config import VAR, redact
from operator_agent.world.mcp_http import McpHttpClient
async def main():
    w = json.loads(next(f for f in (VAR/d/sys.argv[1]/"session.json" for d in ("probe", "runs")) if f.exists()).read_text())["world"]
    c = McpHttpClient(w["mcp_url"], w["operator_token"], name="operator")
    try: print(json.dumps(redact(await c.call(sys.argv[2], json.loads(sys.argv[3]) if len(sys.argv)>3 else {})), indent=1)[:12000])
    except Exception as e: print("ERR", type(e).__name__, e, getattr(e,'data',''))
    await c.close()
asyncio.run(main())
