"""Local vocabulary notebook storage (JSON + Markdown export)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from config import DATA_DIR

VOCAB_PATH = DATA_DIR / "vocab.json"
VOCAB_MD_PATH = DATA_DIR / "vocab.md"


@dataclass
class VocabEntry:
    query: str
    direction: str
    phonetic: str
    meaning: str
    engine: str
    saved_at: str


def _read_raw() -> list[VocabEntry]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not VOCAB_PATH.exists():
        return []
    try:
        data = json.loads(VOCAB_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    entries: list[VocabEntry] = []
    for item in data if isinstance(data, list) else []:
        if isinstance(item, dict) and item.get("query"):
            entries.append(
                VocabEntry(
                    query=item.get("query", ""),
                    direction=item.get("direction", ""),
                    phonetic=item.get("phonetic", ""),
                    meaning=item.get("meaning", ""),
                    engine=item.get("engine", ""),
                    saved_at=item.get("saved_at", ""),
                )
            )
    return entries


def _write_raw(entries: list[VocabEntry]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    VOCAB_PATH.write_text(
        json.dumps([asdict(e) for e in entries], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def list_entries(keyword: str = "") -> list[VocabEntry]:
    entries = _read_raw()
    kw = keyword.strip().lower()
    if not kw:
        return entries
    return [
        e
        for e in entries
        if kw in e.query.lower() or kw in e.meaning.lower()
    ]


def is_saved(query: str) -> bool:
    target = query.strip().lower()
    return any(e.query.strip().lower() == target for e in _read_raw())


def add_entry(
    query: str,
    direction: str,
    phonetic: str,
    meaning: str,
    engine: str,
) -> int:
    entries = _read_raw()
    target = query.strip().lower()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    new_item = VocabEntry(
        query=query.strip(),
        direction=direction,
        phonetic=phonetic.strip(),
        meaning=meaning.strip(),
        engine=engine,
        saved_at=now,
    )
    entries = [e for e in entries if e.query.strip().lower() != target]
    entries.insert(0, new_item)
    _write_raw(entries)
    return len(entries)


def remove_entry(query: str) -> int:
    target = query.strip().lower()
    entries = [e for e in _read_raw() if e.query.strip().lower() != target]
    _write_raw(entries)
    return len(entries)


def count_entries() -> int:
    return len(_read_raw())


def export_markdown(path: Path | None = None) -> Path:
    out_path = path or VOCAB_MD_PATH
    entries = _read_raw()
    lines = ["# Word Lens 生词本", "", f"共 {len(entries)} 条记录。", ""]
    for e in entries:
        header = f"## {e.query}"
        if e.phonetic:
            header += f"  `{e.phonetic}`"
        lines.append(header)
        lines.append(f"- {e.direction} · {e.engine} · {e.saved_at}")
        lines.append("")
        lines.append(e.meaning)
        lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path
