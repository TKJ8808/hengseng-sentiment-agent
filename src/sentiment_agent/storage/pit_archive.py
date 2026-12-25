"""
Immutable Point-in-Time (PIT) Raw Archive & Engagement Snapshotter.

Solves engagement leakage and look-ahead bugs:
- Stores BOTH `published_at_utc` and `first_seen_at_utc` for every scraped post/news item.
- Appends immutable `engagement_snapshots` keyed by `(item_key, snapshot_at_utc)` so
  replays never read likes/reposts/replies that arrived after the forecast cutoff.
- Explicitly logs scraper health (`ok` / `empty` / `failed`) in `ingest_runs` so
  "no posts" is never confused with "scraper failed".
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

from pydantic import BaseModel, Field

DEFAULT_ARCHIVE_DB = Path("data/pit_archive/pit_archive.sqlite3")


class ArchiveStats(BaseModel):
    db_path: str
    total_items: int
    total_engagement_snapshots: int
    total_ingest_runs: int
    items_by_exchange: Dict[str, int] = Field(default_factory=dict)
    items_by_source: Dict[str, int] = Field(default_factory=dict)
    failed_runs: int = 0
    earliest_published_utc: str = ""
    latest_snapshot_utc: str = ""


def _iso_utc(value: Any) -> str:
    if isinstance(value, datetime):
        dt = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    text = str(value or "").strip()
    if not text:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if text.endswith("Z"):
        # Handle compact "%Y-%m-%dT%H:%MZ"
        if len(text) == 17:
            text = text[:-1] + ":00Z"
        return text
    try:
        dt = datetime.fromisoformat(text)
        dt = dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return text


def _field(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _content_hash(source: str, ticker: str, text: str) -> str:
    raw = f"{source}|{ticker}|{text.strip()}".encode("utf-8", errors="ignore")
    return hashlib.sha256(raw).hexdigest()


class PointInTimeArchive:
    """SQLite-backed append-only point-in-time archive with causal replay."""

    def __init__(self, db_path: Path | str = DEFAULT_ARCHIVE_DB) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with closing(self._connect()) as conn, conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS raw_items (
                    item_key TEXT PRIMARY KEY,
                    item_kind TEXT NOT NULL,           -- 'social' or 'news'
                    source TEXT NOT NULL,
                    exchange TEXT NOT NULL,
                    ticker TEXT NOT NULL,
                    language TEXT NOT NULL,
                    published_at_utc TEXT NOT NULL,
                    first_seen_at_utc TEXT NOT NULL,
                    publish_date_reliable INTEGER NOT NULL DEFAULT 1,
                    text TEXT NOT NULL,
                    url TEXT NOT NULL DEFAULT '',
                    author TEXT NOT NULL DEFAULT '',
                    content_sha256 TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_raw_ticker_seen
                    ON raw_items(ticker, first_seen_at_utc);

                CREATE TABLE IF NOT EXISTS engagement_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_key TEXT NOT NULL,
                    snapshot_at_utc TEXT NOT NULL,
                    likes INTEGER NOT NULL DEFAULT 0,
                    reposts INTEGER NOT NULL DEFAULT 0,
                    replies INTEGER NOT NULL DEFAULT 0,
                    views INTEGER NOT NULL DEFAULT 0,
                    author_followers INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY(item_key) REFERENCES raw_items(item_key)
                );
                CREATE INDEX IF NOT EXISTS idx_eng_item_snap
                    ON engagement_snapshots(item_key, snapshot_at_utc);

                CREATE TABLE IF NOT EXISTS ingest_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_at_utc TEXT NOT NULL,
                    source TEXT NOT NULL,
                    exchange TEXT NOT NULL,
                    ticker TEXT NOT NULL,
                    status TEXT NOT NULL,              -- 'ok', 'empty', or 'failed'
                    item_count INTEGER NOT NULL DEFAULT 0,
                    error_msg TEXT NOT NULL DEFAULT ''
                );
                """
            )

    def record_ingest_run(
        self,
        source: str,
        exchange: str,
        ticker: str,
        status: str,
        item_count: int = 0,
        error_msg: str = "",
        run_at_utc: Optional[datetime | str] = None,
    ) -> None:
        if status not in ("ok", "empty", "failed"):
            raise ValueError(f"Invalid ingest status: {status}")
        ts = _iso_utc(run_at_utc or datetime.now(timezone.utc))
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                INSERT INTO ingest_runs(run_at_utc, source, exchange, ticker, status, item_count, error_msg)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (ts, source, exchange, ticker, status, int(item_count), str(error_msg)[:300]),
            )

    def record_items(
        self,
        items: Sequence[Any],
        item_kind: str = "social",
        snapshot_at_utc: Optional[datetime | str] = None,
    ) -> Dict[str, int]:
        """Insert unseen items (preserving original `first_seen_at_utc`) and append engagement snapshot."""
        snap_ts = _iso_utc(snapshot_at_utc or datetime.now(timezone.utc))
        inserted = 0
        snapped = 0
        with closing(self._connect()) as conn, conn:
            for item in items:
                source = str(_field(item, "source", _field(item, "src", "unknown")))
                ticker = str(_field(item, "ticker", ""))
                exchange = str(_field(item, "exchange", "KRX" if ticker.endswith(".KS") else "HKEX"))
                raw_text = str(
                    _field(item, "text", _field(item, "txt", _field(item, "title", ""))) or ""
                ).strip()
                if not raw_text:
                    continue
                raw_id = str(
                    _field(item, "post_id", _field(item, "news_id", _field(item, "id", ""))) or ""
                ).strip()
                chash = _content_hash(source, ticker, raw_text)
                item_key = f"{item_kind}:{source}:{ticker}:{raw_id or chash[:16]}"
                pub_raw = _field(item, "timestamp_utc", _field(item, "t", ""))
                reliable = 1 if str(pub_raw or "").strip() else 0
                pub_ts = _iso_utc(pub_raw or snap_ts)
                lang = str(_field(item, "language", _field(item, "lang", "en")) or "en")
                url = str(_field(item, "url", "") or "")
                author = str(_field(item, "author", _field(item, "auth", _field(item, "dom", ""))) or "")

                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO raw_items(
                        item_key, item_kind, source, exchange, ticker, language,
                        published_at_utc, first_seen_at_utc, publish_date_reliable,
                        text, url, author, content_sha256
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item_key, item_kind, source, exchange, ticker, lang,
                        pub_ts, snap_ts, reliable, raw_text, url, author, chash,
                    ),
                )
                if cur.rowcount > 0:
                    inserted += 1

                if item_kind == "social":
                    conn.execute(
                        """
                        INSERT INTO engagement_snapshots(
                            item_key, snapshot_at_utc, likes, reposts, replies, views, author_followers
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            item_key,
                            snap_ts,
                            int(_field(item, "likes", 0) or 0),
                            int(_field(item, "reposts", _field(item, "rep", 0)) or 0),
                            int(_field(item, "replies", 0) or 0),
                            int(_field(item, "views", 0) or 0),
                            int(_field(item, "author_followers", _field(item, "flw", 0)) or 0),
                        ),
                    )
                    snapped += 1
        return {"inserted": inserted, "snapshots_appended": snapped}

    def replay_as_of(
        self,
        cutoff_utc: datetime | str,
        ticker: Optional[str] = None,
        item_kind: Optional[str] = None,
        require_reliable_date: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Return strictly causal snapshot as of `cutoff_utc`:
        - Only items where `first_seen_at_utc <= cutoff_utc` AND `published_at_utc <= cutoff_utc`.
        - For each social post, attaches ONLY the latest engagement snapshot with `snapshot_at_utc <= cutoff_utc`.
        """
        cutoff = _iso_utc(cutoff_utc)
        clauses = ["r.first_seen_at_utc <= ?", "r.published_at_utc <= ?"]
        params: List[Any] = [cutoff, cutoff]
        if ticker:
            clauses.append("r.ticker = ?")
            params.append(ticker)
        if item_kind:
            clauses.append("r.item_kind = ?")
            params.append(item_kind)
        if require_reliable_date:
            clauses.append("r.publish_date_reliable = 1")

        sql = f"""
            SELECT
                r.*,
                e.snapshot_at_utc,
                COALESCE(e.likes, 0) AS likes,
                COALESCE(e.reposts, 0) AS reposts,
                COALESCE(e.replies, 0) AS replies,
                COALESCE(e.views, 0) AS views,
                COALESCE(e.author_followers, 0) AS author_followers
            FROM raw_items r
            LEFT JOIN engagement_snapshots e
                ON e.id = (
                    SELECT e2.id
                    FROM engagement_snapshots e2
                    WHERE e2.item_key = r.item_key AND e2.snapshot_at_utc <= ?
                    ORDER BY e2.snapshot_at_utc DESC, e2.id DESC
                    LIMIT 1
                )
            WHERE {' AND '.join(clauses)}
            ORDER BY r.published_at_utc ASC
        """
        with closing(self._connect()) as conn:
            rows = conn.execute(sql, [cutoff, *params]).fetchall()
        return [dict(row) for row in rows]

    def get_stats(self) -> ArchiveStats:
        with closing(self._connect()) as conn:
            n_items = int(conn.execute("SELECT COUNT(*) FROM raw_items").fetchone()[0])
            n_snaps = int(conn.execute("SELECT COUNT(*) FROM engagement_snapshots").fetchone()[0])
            n_runs = int(conn.execute("SELECT COUNT(*) FROM ingest_runs").fetchone()[0])
            n_fail = int(conn.execute("SELECT COUNT(*) FROM ingest_runs WHERE status = 'failed'").fetchone()[0])
            by_ex = {r[0]: int(r[1]) for r in conn.execute("SELECT exchange, COUNT(*) FROM raw_items GROUP BY exchange").fetchall()}
            by_src = {r[0]: int(r[1]) for r in conn.execute("SELECT source, COUNT(*) FROM raw_items GROUP BY source").fetchall()}
            ep = conn.execute("SELECT MIN(published_at_utc) FROM raw_items").fetchone()[0] or ""
            ls = conn.execute("SELECT MAX(snapshot_at_utc) FROM engagement_snapshots").fetchone()[0] or ""
        return ArchiveStats(
            db_path=str(self.db_path),
            total_items=n_items,
            total_engagement_snapshots=n_snaps,
            total_ingest_runs=n_runs,
            items_by_exchange=by_ex,
            items_by_source=by_src,
            failed_runs=n_fail,
            earliest_published_utc=ep,
            latest_snapshot_utc=ls,
        )


def seed_archive_from_report_html(
    report_html_path: Path = Path("reports/report.html"),
    db_path: Path = DEFAULT_ARCHIVE_DB,
    snapshot_at_utc: Optional[str] = None,
) -> ArchiveStats:
    """Seed the immutable PIT archive from the live corpus inside `reports/report.html`."""
    import re

    html = report_html_path.read_text(encoding="utf-8")
    m = re.search(r"const DETAILS = (.*);", html)
    if not m:
        raise ValueError(f"Could not locate DETAILS payload in {report_html_path}")
    det = json.loads(m.group(1))
    arch = PointInTimeArchive(db_path)
    ts = snapshot_at_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    for tk, payload in det.items():
        ex = "KRX" if tk.endswith(".KS") else "HKEX"
        posts = [{**p, "ticker": tk, "exchange": ex} for p in payload.get("posts", [])]
        news = [{**n, "ticker": tk, "exchange": ex} for n in payload.get("news", [])]
        res_p = arch.record_items(posts, item_kind="social", snapshot_at_utc=ts)
        res_n = arch.record_items(news, item_kind="news", snapshot_at_utc=ts)
        arch.record_ingest_run("report_seed_social", ex, tk, "ok" if posts else "empty", res_p["inserted"], run_at_utc=ts)
        arch.record_ingest_run("report_seed_news", ex, tk, "ok" if news else "empty", res_n["inserted"], run_at_utc=ts)
    return arch.get_stats()


if __name__ == "__main__":
    stats = seed_archive_from_report_html()
    print(stats.model_dump_json(indent=2))
