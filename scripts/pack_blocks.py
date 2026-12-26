"""Puts the saved context blocks of every committed trace into one file, blocks.json, instead of thousands of small ones.

uv run python scripts/pack_blocks.py
A trace names a block by its id, such as "rules-3f2a....txt". Look that id up in the blocks.json next to it.
"""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).parents[1]
for folder in sorted(f for top in ("traces", "evals") for f in (ROOT / top).rglob("blocks") if f.is_dir()):
    target = folder.parent / "blocks.json"
    blocks = json.loads(target.read_text()) if target.exists() else {}
    files = {p.name: p.read_text() for p in sorted(folder.glob("*.txt"))}
    blocks.update(files)
    target.write_text(json.dumps(blocks, indent=0, ensure_ascii=False, sort_keys=True) + "\n")
    assert all(json.loads(target.read_text())[k] == v for k, v in files.items())
    shutil.rmtree(folder)
    print(target.relative_to(ROOT), len(blocks))
