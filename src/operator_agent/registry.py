"""The registries: owner, products, agents and policy as data, checked against a schema before anyone reads them.

An entry that fails its schema raises and is never served. A run starts from the files, and every later change
(a new price, a new rule) is a patch with its own version, source and time, so each message can name the version it used.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import jsonschema
import yaml

from .store import Store


class RegistryError(Exception):
    pass


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else copy.deepcopy(v)
    return out


class Registry:
    def __init__(self, root: Path, store: Store | None = None):
        self.root, self.store = root, store
        self.schemas = {p.name.split(".")[0]: json.loads(p.read_text()) for p in (root / "schemas").glob("*.json")}
        self.owner = self._load("owner", root / "owner.yaml")
        self.policy = self._load("policy", root / "policy.yaml")
        self.products = {p["id"]: p for p in (self._load("product", f) for f in sorted((root / "products").glob("*.yaml")))}
        self.agents = self._agents()
        self.epoch = 0
        for patch in (store.get("registry_patches", []) if store else []):
            self._apply(patch)

    # loading -----------------------------------------------------------------
    def check(self, kind: str, entry: dict, where: str = "") -> dict:
        errors = sorted(jsonschema.Draft202012Validator(self.schemas[kind]).iter_errors(entry), key=lambda e: list(e.path))
        if errors:
            e = errors[0]
            raise RegistryError(f"{kind} entry {entry.get('id', where)} refused: {'/'.join(map(str, e.path)) or 'entry'}: {e.message[:200]}")
        return entry

    def _load(self, kind: str, path: Path) -> dict:
        return self.check(kind, yaml.safe_load(path.read_text()), str(path))

    def _agents(self) -> dict:
        raw = {p.stem: yaml.safe_load(p.read_text()) for p in sorted((self.root / "agents").glob("*.yaml"))}
        base, out = raw.pop("_base"), {}
        for name, entry in raw.items():
            merged = _merge(base, entry)
            # What the base forbids or keeps out holds for every agent: an override can add to it, never remove.
            for field in ("never", "kept_out"):
                merged[field] = list(dict.fromkeys(base.get(field, []) + entry.get(field, [])))
            merged["instructions"] = base["instructions"].rstrip() + "\n\n" + entry["instructions"].strip()
            out[merged["id"]] = self.check("agent", merged, name)
        return out

    # changes during a run ------------------------------------------------------
    def patch(self, target: str, change: dict, *, source: str, at: str) -> dict:
        """target is 'owner' or a product id. The changed entry is validated before it replaces the old one."""
        p = {"target": target, "change": change, "source": source, "at": at}
        self._apply(p)
        if self.store:
            self.store.put("registry_patches", self.store.get("registry_patches", []) + [p])
        return p

    def _apply(self, p: dict) -> None:
        kind = "owner" if p["target"] == "owner" else "product"
        cur = self.owner if kind == "owner" else self.products.get(p["target"], {})
        new = _merge(cur, p["change"])
        new["version"] = int(cur.get("version", 0)) + 1
        new["lineage"] = cur.get("lineage", []) + [{"version": new["version"], "by": p["source"], "at": p["at"]}]
        self.check(kind, new)
        if kind == "owner":
            self.owner = new
        else:
            self.products[p["target"]] = new
        self.epoch += 1

    def add_rule(self, text: str, *, rule_id: str, scope: str, source: str, at: str) -> None:
        rules = [r for r in self.owner["rules"] if r["id"] != rule_id]
        rules.append({"id": rule_id, "text": text, "scope": scope, "owner": source, "from": at})
        self.patch("owner", {"rules": rules}, source=source, at=at)

    # reading -------------------------------------------------------------------
    def versions(self) -> str:
        return ",".join([f"owner@{self.owner['version']}"] + [f"{k}@{v['version']}" for k, v in sorted(self.products.items())])

    def live_products(self) -> list[dict]:
        return [p for p in self.products.values() if p["status"] == "live"]

    def evidence(self) -> dict[str, dict]:
        return {e["id"]: {**e, "product": p["id"]} for p in self.products.values() for e in p["evidence"]}

    def digest(self) -> str:
        blob = json.dumps([self.owner, self.policy, self.products, self.agents], sort_keys=True).encode()
        return hashlib.sha256(blob).hexdigest()[:12]
