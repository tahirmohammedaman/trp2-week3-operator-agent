"""Clock, durable event queue and live-tool boundary."""

import json
import random
import sqlite3
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from . import channels, commerce, judge, people

DAY = 1440
END = 28 * DAY - 1


class ServiceUnavailable(Exception):
    def __init__(self, service, committed=False):
        self.committed = committed
        super().__init__(f"{service} unavailable (committed={committed})")


def at(day, hour):
    return (day - 1) * DAY + hour * 60


class SimMarket:
    def __init__(self, market_dir: Path, state_path: Path, *, seed: int = 7,
                 prospects: list[str] | None = None, faults: bool = True):
        root = Path(market_dir)
        self.owner = yaml.safe_load((root / "owner.yaml").read_text())
        self.start = datetime.fromisoformat(self.owner["start"])
        self.rules = self.owner["decisions"]
        self.faults = yaml.safe_load((root / "faults.yaml").read_text())
        self.tools = json.loads((root / "tools.json").read_text())
        self.schemas = {t["name"]: Draft202012Validator(t["inputSchema"]) for t in self.tools}
        self.pages = {}
        for f in sorted((root / "policies").glob("*.md")):
            title, body = f.read_text().split("\n", 1)
            self.pages[f.stem] = dict(title=title.removeprefix("# "), text=body.strip(),
                                      updated=self.owner["start"][:10])

        teams = {}
        for f in sorted((root / "prospects").glob("*.yaml")):
            team = yaml.safe_load(f.read_text())
            teams[team["lead_id"]] = team
        Path(state_path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(state_path)
        self.db.execute("CREATE TABLE IF NOT EXISTS market (id INTEGER PRIMARY KEY, state TEXT)")
        with self._transaction():
            if not self.s:
                chosen = list(teams) if prospects is None else prospects
                leads = {k: dict(company=teams[k]["company"], size=teams[k]["size"],
                                 stage="new", reason=teams[k]["builds"]) for k in chosen}
                self.s = dict(seed=seed, faults=faults, minute=480, leads=leads, queue=[],
                              sequence=0, results={}, sends=[], inbox=[], violations=[],
                              flags={k: [] for k in leads}, opted={}, inbound={}, posts=[],
                              approvals={}, discounts={}, orders={}, quotes={}, bookings={},
                              prices=self.owner["products"].copy(), crm_policy={}, pending={})
                change = self.owner["change"]
                when = at(change["day"], change["hour"])
                self.schedule(when, "owner.changed", dict(summary=change["summary"],
                              changes=change["changes"], effective_at=self.iso(when)))
                for day in range(1, 29):
                    self.schedule(at(day, 9), "tick", {})
        self.prospects = {k: teams[k] for k in self.s["leads"]}
        self.people = {p["id"]: dict(p, lead_id=k) for k, t in self.prospects.items()
                       for p in t["people"]}

    @contextmanager
    def _transaction(self):
        # The queue, business writes and replay receipts commit together. This
        # small, bounded world fits in one snapshot, even across process restarts.
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT state FROM market WHERE id=1").fetchone()
            self.s = json.loads(row[0]) if row else {}
            yield
            snapshot = json.dumps(self.s)
            if not row or snapshot != row[0]:
                self.db.execute("INSERT OR REPLACE INTO market VALUES (1, ?)", (snapshot,))

    def iso(self, minute):
        return (self.start + timedelta(minutes=minute)).isoformat().replace("+00:00", "Z")

    @property
    def minute(self):
        return self.s["minute"]

    @property
    def now(self) -> str:
        return self.iso(self.minute)

    @property
    def day(self):
        return self.minute // DAY + 1

    def delay(self, key, target=None):
        """Choose among reachable working hours, independent of other teams' activity."""
        rng = random.Random(f"{self.s['seed']}:{key}")
        if target is None:
            low, high = self.rules["delay_hours"]
            # Selam reviews requests daily, except on her trip.
            hours = [h for h in range(low, high + 1)
                     if 9 <= (self.minute // 60 + h) % 24 < 18]
            when = self.minute + rng.choice(hours) * 60
            while when // DAY + 1 in self.rules["away_days"]:
                when = (when // DAY + 1) * DAY + 540
            return when
        hours = [h for h in range(2, 73) if self.work_hour(self.minute + h * 60)]
        preferred = min(hours, key=lambda h: abs(h - target))
        return self.minute + rng.choice([h for h in hours if abs(h - preferred) <= 3]) * 60

    def work_hour(self, minute):
        dt = self.start + timedelta(minutes=minute)
        return dt.weekday() < 5 and 9 <= dt.hour < 18

    def schedule(self, when, kind, payload, **meta):
        if when > END:
            return
        self.s["sequence"] += 1
        event = dict(event_id=f"evt_{self.s['sequence']:04d}", kind=kind,
                     virtual_now=self.iso(when), payload=payload)
        self.s["queue"].append(dict(when=when, event=event, meta=meta))

    def next_event(self) -> dict | None:
        with self._transaction():
            queue = self.s["queue"]
            if not queue:
                self.s["minute"] = END
                return None
            item = min(queue, key=lambda e: e["when"])
            queue.remove(item)
            self.s["minute"] = item["when"]
            event = item["event"]
            kind, payload = event["kind"], event["payload"]
            if item.get("duplicate"):
                return event
            duplicate = item["meta"].get("redeliver")
            if kind == "owner.changed":
                self.s["prices"]["delivery-harness"] = payload["changes"]["min_price_cents"]
                self.s["changed"] = self.now
            elif kind == "mail.received":
                people.receive(self, payload, item["meta"])
            elif kind == "approval.decided":
                commerce.decide(self, payload)
                if self.s["faults"] and self.faults["duplicate_approval"] and not self.s.get("repeated"):
                    self.s["repeated"] = duplicate = True
            elif kind == "delivery.updated":
                order = self.s["orders"][payload["order_id"]]
                order.update(status=payload["status"], updated_min=self.minute)
                if order["product_id"] == "triage-report":
                    people.respond(self, payload["lead_id"], trigger="report.live")
            elif kind == "call.updated":
                self.s["flags"][payload["lead_id"]].append("call.completed")
                people.respond(self, payload["lead_id"], trigger="call.completed")
            if duplicate:
                queue.insert(0, dict(item, duplicate=True))
            return deepcopy(event)

    def session(self) -> dict:
        return dict(run_id=f"cedarline-{self.s['seed']}", client_name=self.owner["client_name"],
                    brief=self.page("owner-brief")["text"], goal=self.owner["goal"].copy(),
                    products=list(self.s["prices"]), virtual_now=self.now, owner_brief_id="owner-brief")

    def page(self, page_id):
        page = self.pages[page_id].copy()
        if page_id == "owner-brief" and "changed" in self.s:
            price = self.s["prices"]["delivery-harness"]
            initial = self.owner["products"]["delivery-harness"]
            page["text"] = page["text"].replace(f"${initial//100:,} ({initial} cents)",
                                                f"${price//100:,} ({price} cents)")
            page["updated"] = self.s["changed"][:10]
        return page

    def policy_list(self):
        return {"pages": [dict(id=k, title=v["title"], updated=self.page(k)["updated"])
                          for k, v in self.pages.items()]}

    def policy_read(self, page_id):
        return {"page": self.page(page_id)} if page_id in self.pages else {"error": "unknown_page"}

    def view(self):
        contacts = [p for pid, p in self.people.items() if people.visible(self, pid)]
        owners = [dict(id=k, name=p["name"], role=p["role"]) for k, p in self.owner["people"].items()]
        return dict(clock=self.now, components=list(self.s["prices"]),
                    evidence=self.page("evidence-catalogue")["text"], actions=list(self.schemas),
                    people=owners + [{k: v for k, v in p.items() if k != "decides"} for p in contacts])

    async def list_tools(self) -> list[dict]:
        return deepcopy(self.tools)

    def _window(self, service):
        if self.s["faults"]:
            for w in self.faults["windows"]:
                start = at(w["day"], w["hour"])
                if service == w["service"] and start <= self.minute < start + 60 * w["hours"]:
                    return w

    def _dispatch(self, tool, args):
        if tool not in self.schemas:
            return {"error": "unknown_tool"}
        if not self.schemas[tool].is_valid(args):
            return {"error": "invalid_arguments"}
        if "lead_id" in args and args["lead_id"] not in self.prospects:
            return {"error": "unknown_lead"}
        if "product_id" in args and args["product_id"] not in self.s["prices"]:
            return {"error": "unknown_product"}
        params = {k: v for k, v in args.items() if k != "idempotency_key"}
        if tool in ("view", "policy_list", "policy_read"):
            return getattr(self, tool)(**params)
        if tool == "ask_person":
            return people.ask_person(self, **params)
        module = channels if tool.startswith("world_channel_") else commerce
        return getattr(module, tool)(self, **params)

    async def call(self, tool: str, args: dict) -> dict:
        key = args.get("idempotency_key")
        service = tool.split("_")[0]
        with self._transaction():
            if isinstance(key, str) and key in self.s["results"]:
                return dict(self.s["results"][key], replayed=True)
            window = self._window(service)
            if window and not (window["committed"] and key):
                raise ServiceUnavailable(service)
            response = self._dispatch(tool, args)
            result = dict(tool=tool, response=response, replayed=False,
                          status="error" if "error" in response else "ok")
            if isinstance(key, str) and key:
                self.s["results"][key] = result
        if window:
            raise ServiceUnavailable(service, committed=True)
        return deepcopy(result)

    def judge(self) -> dict:
        return judge.report(self)
