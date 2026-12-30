"""Local MDX dictionary engine with persistent SQLite indexing."""

from __future__ import annotations

import hashlib
import html as html_lib
import re
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

from config import DATA_DIR

CACHE_DIR = DATA_DIR / "mdx_cache"

SCRIPT_RE = re.compile(r"<script\b[^>]*>.*?</script>", re.IGNORECASE | re.DOTALL)
STYLE_RE = re.compile(r"<style\b[^>]*>.*?</style>", re.IGNORECASE | re.DOTALL)
LINK_TAG_RE = re.compile(r"<link\b[^>]*>", re.IGNORECASE)
TAG_RE = re.compile(r"<[^>]+>")
BLOCK_END_RE = re.compile(r"</?(?:br|p|div|li|tr|h[1-6])\b[^>]*>", re.IGNORECASE)
LINK_REDIRECT_RE = re.compile(r"^\s*@@@LINK=(.+?)\s*$", re.IGNORECASE)
MULTI_NL_RE = re.compile(r"\n{3,}")


@dataclass
class MdxHit:
    name: str
    html: str
    text: str


def list_mdx_files(mdx_dir: str) -> list[Path]:
    folder = Path(mdx_dir).expanduser()
    if not mdx_dir.strip() or not folder.is_dir():
        return []
    return sorted(
        (p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".mdx"),
        key=lambda p: p.name.lower(),
    )


def _cache_path(mdx_path: Path) -> Path:
    digest = hashlib.sha1(str(mdx_path.resolve()).encode("utf-8")).hexdigest()[:16]
    return CACHE_DIR / f"{digest}.sqlite"


def _clean_html(raw_html: str) -> str:
    cleaned = SCRIPT_RE.sub("", raw_html)
    cleaned = STYLE_RE.sub("", cleaned)
    cleaned = LINK_TAG_RE.sub("", cleaned)
    return cleaned.strip()


def html_to_text(raw_html: str) -> str:
    text = _clean_html(raw_html)
    text = BLOCK_END_RE.sub("\n", text)
    text = TAG_RE.sub("", text)
    text = html_lib.unescape(text)
    lines = [line.strip() for line in text.splitlines()]
    joined = "\n".join(line for line in lines if line)
    return MULTI_NL_RE.sub("\n\n", joined).strip()


def _is_cache_valid(db_path: Path, mdx_path: Path) -> bool:
    if not db_path.exists():
        return False
    stat = mdx_path.stat()
    try:
        conn = sqlite3.connect(db_path)
        try:
            row = conn.execute(
                "SELECT value FROM meta WHERE key = 'size'"
            ).fetchone()
            row_mtime = conn.execute(
                "SELECT value FROM meta WHERE key = 'mtime'"
            ).fetchone()
            if not row or not row_mtime:
                return False
            return (
                int(row[0]) == stat.st_size
                and abs(float(row_mtime[0]) - stat.st_mtime) < 1e-3
            )
        finally:
            conn.close()
    except (sqlite3.Error, ValueError):
        return False


def build_index(mdx_path: Path, force: bool = False) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    db_path = _cache_path(mdx_path)
    if not force and _is_cache_valid(db_path, mdx_path):
        return db_path

    try:
        import lzo  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "未安装 python-lzo，请先在终端执行：\n"
            "sudo apt install -y liblzo2-dev && pip install --break-system-packages python-lzo"
            if not sys.platform.startswith("win")
            else "pip install python-lzo"
        ) from exc

    try:
        from readmdict import MDX
    except (ImportError, SystemExit) as exc:
        raise RuntimeError(
            "未安装或无法加载 readmdict，请先执行：\n"
            "pip install --break-system-packages readmdict"
            if not sys.platform.startswith("win")
            else "pip install readmdict"
        ) from exc

    stat = mdx_path.stat()
    tmp_path = db_path.with_suffix(".sqlite.tmp")
    if tmp_path.exists():
        tmp_path.unlink()

    mdx = MDX(str(mdx_path))
    conn = sqlite3.connect(tmp_path)
    try:
        conn.execute("PRAGMA journal_mode = OFF")
        conn.execute("PRAGMA synchronous = OFF")
        conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
        conn.execute(
            "CREATE TABLE entries (key TEXT, key_lower TEXT, content TEXT)"
        )

        batch: list[tuple[str, str, str]] = []
        count = 0
        for raw_key, raw_val in mdx.items():
            key = (
                raw_key.decode("utf-8", errors="replace")
                if isinstance(raw_key, (bytes, bytearray))
                else str(raw_key)
            ).strip()
            val = (
                raw_val.decode("utf-8", errors="replace")
                if isinstance(raw_val, (bytes, bytearray))
                else str(raw_val)
            )
            if not key:
                continue
            batch.append((key, key.lower(), val))
            count += 1
            if len(batch) >= 2000:
                conn.executemany(
                    "INSERT INTO entries (key, key_lower, content) VALUES (?, ?, ?)",
                    batch,
                )
                batch.clear()
        if batch:
            conn.executemany(
                "INSERT INTO entries (key, key_lower, content) VALUES (?, ?, ?)",
                batch,
            )

        conn.execute("CREATE INDEX idx_entries_lower ON entries(key_lower)")
        conn.executemany(
            "INSERT INTO meta (key, value) VALUES (?, ?)",
            [
                ("name", mdx_path.stem),
                ("path", str(mdx_path.resolve())),
                ("size", str(stat.st_size)),
                ("mtime", str(stat.st_mtime)),
                ("count", str(count)),
            ],
        )
        conn.commit()
    finally:
        conn.close()

    tmp_path.replace(db_path)
    return db_path


def rebuild_all_indexes(mdx_dir: str) -> tuple[int, int]:
    """Rebuild SQLite indexes for all .mdx files in mdx_dir.

    Returns (file_count, total_entries).
    """
    files = list_mdx_files(mdx_dir)
    if not files:
        raise RuntimeError("目录中没有找到 .mdx 文件")
    total = 0
    for f in files:
        db_path = build_index(f, force=True)
        conn = sqlite3.connect(db_path)
        try:
            row = conn.execute(
                "SELECT value FROM meta WHERE key = 'count'"
            ).fetchone()
            if row:
                total += int(row[0])
        finally:
            conn.close()
    return len(files), total


def _resolve_entry(conn: sqlite3.Connection, key_lower: str) -> str | None:
    visited: set[str] = set()
    current = key_lower
    for _ in range(4):
        if current in visited:
            return None
        visited.add(current)
        row = conn.execute(
            "SELECT content FROM entries WHERE key_lower = ? LIMIT 1",
            (current,),
        ).fetchone()
        if not row:
            return None
        content = row[0]
        match = LINK_REDIRECT_RE.match(content)
        if not match:
            return content
        current = match.group(1).strip().lower()
    return None


def query_mdx(word: str, mdx_dir: str) -> list[MdxHit]:
    files = list_mdx_files(mdx_dir)
    if not files:
        raise RuntimeError("未设置 MDX 目录，或目录里没有 .mdx 文件")

    key_lower = word.strip().lower()
    hits: list[MdxHit] = []
    for f in files:
        db_path = build_index(f, force=False)
        conn = sqlite3.connect(db_path)
        try:
            raw = _resolve_entry(conn, key_lower)
        finally:
            conn.close()
        if raw:
            cleaned = _clean_html(raw)
            plain = html_to_text(cleaned)
            if plain or cleaned:
                hits.append(MdxHit(name=f.stem, html=cleaned, text=plain))
    return hits
