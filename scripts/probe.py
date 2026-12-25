"""Recorder: answers the operator contract, saves every payload and the world's tool list, sells nothing."""
import asyncio, json, logging, time
from operator_agent.config import VAR, redact
from operator_agent.frontdoor.relay import RelayTransport
from operator_agent.world.mcp_http import McpHttpClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
answers: dict = {}

async def capture(args):
    w = args["world"]
    d = VAR / "probe" / args["run_id"]; d.mkdir(parents=True, exist_ok=True)
    (d / "session.json").write_text(json.dumps(args, indent=1)); (d / "session.json").chmod(0o600)
    c = McpHttpClient(w["mcp_url"], w["operator_token"], name="operator")
    try:
        (d / "tools.json").write_text(json.dumps(await c.list_tools(), indent=1)); print("TOOLS SAVED", d, flush=True)
    except Exception as e:
        print("TOOLS FAILED", e, flush=True)

async def handler(item):
    tool = item.get("tool") or item.get("kind"); args = item.get("args") or item.get("arguments") or {}
    key = args.get("event_id") or args.get("stop_id") or (args.get("run_id") if tool == "start_session" else None)
    if key and (tool, key) in answers: return "output", answers[(tool, key)]
    print(time.strftime("%H:%M:%S"), tool, json.dumps(redact(args))[:1500], flush=True)
    if tool in ("describe", "health"):
        return "output", {"contract": "operator", "contract_version": "1", "name": "tahir-operator-agent", "version": "0.0.1"}
    if tool == "start_session":
        if str(args.get("world", {}).get("mcp_url", "")).startswith("https://"): asyncio.create_task(capture(args))
        out = {"accepted": True, "message": "session open"}
    elif tool == "deliver": out = {"event_id": args["event_id"], "status": "handled", "summary": "recorded"}
    elif tool == "status": return "output", {"state": "idle", "in_flight": []}
    elif tool == "stop": out = {"stopped": True, "open_actions": 0}
    else: return "error", {"code": "unknown_tool", "message": str(tool)}
    answers[(tool, key)] = out
    return "output", out

asyncio.run(RelayTransport(handler).run())
