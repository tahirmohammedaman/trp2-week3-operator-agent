"""Settings from .env, and redaction of credentials before anything is written to disk."""

from __future__ import annotations

import os
import re
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

RELAY_URL = os.getenv("SIMHOURS_RELAY_URL", "https://simhours.10academy.org/api/mcp/relay")
RELAY_KEY = os.getenv("SIMHOURS_RELAY_KEY", "")
VAR = Path(os.getenv("OPERATOR_VAR", str(ROOT / "var")))
VAR.mkdir(parents=True, exist_ok=True)

_SECRET_KEYS = re.compile(r"(token|secret|authorization|api_key|relay_key|password)", re.I)
_SECRET_TEXT = re.compile(r"(swrelay\.v1\.[\w.\-]+|Bearer\s+[\w.\-]+|swanpat_\w+|eyJ[\w\-]{10,}\.[\w\-.]+)")


def redact(value):
    """A copy with credential fields and credential-shaped text removed."""
    if isinstance(value, dict):
        return {k: ("<redacted>" if _SECRET_KEYS.search(str(k)) and isinstance(v, str) else redact(v))
                for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    if isinstance(value, str):
        return _SECRET_TEXT.sub("<redacted>", value)
    return value
