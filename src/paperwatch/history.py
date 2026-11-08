"""A log of every rename (JSON lines), so `paperwatch undo` can put the old names back."""

from __future__ import annotations

import json
import os
import shutil
import time
import uuid
from pathlib import Path
from typing import Optional

from paperwatch import config


def history_path() -> Path:
    override = os.environ.get("PAPERWATCH_HISTORY")
    return Path(override) if override else config.log_path().parent / "renames.jsonl"


def new_batch(kind: str) -> str:
    """One id per `paperwatch rename` run, or per file renamed by the watcher."""
    return f"{kind}-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"


def _append(entry: dict, path: Optional[Path] = None) -> None:
    path = path or history_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def record(old: Path, new: Path, batch: str, path: Optional[Path] = None) -> None:
    _append({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "batch": batch,
             "old": str(Path(old).absolute()), "new": str(Path(new).absolute())}, path)


def batches(path: Optional[Path] = None) -> list[tuple[str, list[dict]]]:
    """Batches that have not been undone yet, oldest first."""
    path = path or history_path()
    if not path.exists():
        return []
    order: list[str] = []
    entries: dict[str, list[dict]] = {}
    undone: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if "undone" in e:
            undone.add(e["undone"])
        elif "batch" in e:
            if e["batch"] not in entries:
                order.append(e["batch"])
                entries[e["batch"]] = []
            entries[e["batch"]].append(e)
    return [(b, entries[b]) for b in order if b not in undone]


def undo(batch: Optional[str] = None, dry_run: bool = False,
         path: Optional[Path] = None) -> tuple[str, list[tuple[str, str, str]]]:
    """Undo one batch (default: the most recent). Returns (batch, [(new, old, status)])."""
    todo = batches(path)
    if not todo:
        raise LookupError("nothing to undo")
    if batch is None:
        batch, entries = todo[-1]
    else:
        found = dict(todo).get(batch)
        if found is None:
            raise LookupError(f"no batch {batch!r} to undo (see `paperwatch undo --list`)")
        entries = found
    results = []
    for e in reversed(entries):
        new, old = Path(e["new"]), Path(e["old"])
        if not new.exists():
            results.append((str(new), str(old), "missing (moved or deleted since)"))
        elif old.exists():
            results.append((str(new), str(old), "old name is taken, left as is"))
        else:
            if not dry_run:
                old.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(new), str(old))
            results.append((str(new), str(old), "would restore" if dry_run else "restored"))
    if not dry_run:
        _append({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "undone": batch}, path)
    return batch, results
