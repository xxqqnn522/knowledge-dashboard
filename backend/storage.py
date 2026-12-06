"""SQLite persistence layer for multi-platform contents, snapshots, and comments."""

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

from . import config


class DashboardStorage:
    """Thread-safe SQLite wrapper supporting 5 knowledge platforms."""

    def __init__(self, db_path: Path = config.DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=20)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS videos (
                    bvid TEXT PRIMARY KEY,
                    aid INTEGER,
                    keyword TEXT,
                    domain TEXT,
                    title TEXT,
                    play INTEGER,
                    review INTEGER,
                    favorites INTEGER,
                    "like" INTEGER,
                    pubdate INTEGER,
                    author TEXT,
                    first_seen TEXT,
                    last_seen TEXT
                );

                CREATE TABLE IF NOT EXISTS contents (
                    uid TEXT PRIMARY KEY,
                    platform TEXT,
                    domain TEXT,
                    keyword TEXT,
                    title TEXT,
                    url TEXT,
                    views INTEGER,
                    comments INTEGER,
                    likes INTEGER,
                    favorites INTEGER,
                    price REAL,
                    sales INTEGER,
                    pubdate INTEGER,
                    author TEXT,
                    first_seen TEXT,
                    last_seen TEXT
                );

                CREATE TABLE IF NOT EXISTS snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT,
                    domain TEXT,
                    heat REAL
                );

                CREATE TABLE IF NOT EXISTS comments (
                    aid INTEGER,
                    text TEXT,
                    sentiment TEXT,
                    ts TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_contents_platform ON contents(platform);
                CREATE INDEX IF NOT EXISTS idx_contents_domain ON contents(domain);
                CREATE INDEX IF NOT EXISTS idx_contents_price ON contents(price);
                CREATE INDEX IF NOT EXISTS idx_snapshots_ts ON snapshots(ts);
                CREATE INDEX IF NOT EXISTS idx_comments_aid ON comments(aid);
                """
            )
            # Backfill legacy Bilibili rows from `videos` into `contents`
            conn.execute(
                """
                INSERT OR IGNORE INTO contents (
                    uid, platform, domain, keyword, title, url,
                    views, comments, likes, favorites, price, sales,
                    pubdate, author, first_seen, last_seen
                )
                SELECT
                    'bili:' || bvid, 'B站', domain, keyword, title,
                    'https://www.bilibili.com/video/' || bvid,
                    play, review, "like", favorites, 0.0, 0,
                    pubdate, author, first_seen, last_seen
                FROM videos
                WHERE bvid IS NOT NULL AND bvid != ''
                """
            )

    def upsert_contents(
        self,
        rows: List[Dict[str, Any]],
        domain: str,
        keyword: str,
        seen_ts: str,
    ) -> None:
        if not rows:
            return
        with self._lock, self._connect() as conn:
            for item in rows:
                uid = str(item.get("uid") or "").strip()
                if not uid:
                    continue
                row_domain = str(item.get("domain") or domain)
                conn.execute(
                    """
                    INSERT INTO contents (
                        uid, platform, domain, keyword, title, url,
                        views, comments, likes, favorites, price, sales,
                        pubdate, author, first_seen, last_seen
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(uid) DO UPDATE SET
                        platform = excluded.platform,
                        domain = excluded.domain,
                        keyword = excluded.keyword,
                        title = excluded.title,
                        url = excluded.url,
                        views = excluded.views,
                        comments = excluded.comments,
                        likes = excluded.likes,
                        favorites = excluded.favorites,
                        price = excluded.price,
                        sales = excluded.sales,
                        pubdate = excluded.pubdate,
                        author = excluded.author,
                        last_seen = excluded.last_seen
                    """,
                    (
                        uid,
                        str(item.get("platform") or "B站"),
                        row_domain,
                        keyword,
                        str(item.get("title") or ""),
                        str(item.get("url") or ""),
                        int(item.get("views") or item.get("play") or 0),
                        int(item.get("comments") or item.get("review") or 0),
                        int(item.get("likes") or item.get("like") or 0),
                        int(item.get("favorites") or 0),
                        float(item.get("price") or 0.0),
                        int(item.get("sales") or 0),
                        int(item.get("pubdate") or 0),
                        str(item.get("author") or ""),
                        seen_ts,
                        seen_ts,
                    ),
                )

    def insert_snapshots(self, ts: str, domain_heats: List[Tuple[str, float]]) -> None:
        if not domain_heats:
            return
        with self._lock, self._connect() as conn:
            conn.executemany(
                "INSERT INTO snapshots (ts, domain, heat) VALUES (?, ?, ?)",
                [(ts, domain, float(heat)) for domain, heat in domain_heats],
            )

    def replace_comments(
        self, aid: int, scored_comments: List[Tuple[str, str]], ts: str
    ) -> None:
        if not aid or not scored_comments:
            return
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM comments WHERE aid = ?", (aid,))
            conn.executemany(
                "INSERT INTO comments (aid, text, sentiment, ts) VALUES (?, ?, ?, ?)",
                [(aid, text, sentiment, ts) for text, sentiment in scored_comments],
            )

    def get_platform_counts(self) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT platform, COUNT(*) AS cnt
                FROM contents
                GROUP BY platform
                ORDER BY cnt DESC
                """
            ).fetchall()
            return [{"name": r["platform"], "value": int(r["cnt"])} for r in rows if r["cnt"] > 0]

    def get_paid_contents(self) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT uid, platform, domain, title, price, sales, views, comments, likes
                FROM contents
                WHERE price > 0
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def get_recent_snapshots(self, limit_timestamps: int = 24) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            ts_rows = conn.execute(
                """
                SELECT DISTINCT ts FROM snapshots
                ORDER BY ts DESC
                LIMIT ?
                """,
                (limit_timestamps,),
            ).fetchall()
            if not ts_rows:
                return []
            ts_list = [r["ts"] for r in reversed(ts_rows)]
            placeholders = ",".join("?" for _ in ts_list)
            rows = conn.execute(
                f"""
                SELECT ts, domain, heat FROM snapshots
                WHERE ts IN ({placeholders})
                ORDER BY ts ASC
                """,
                ts_list,
            ).fetchall()
            return [dict(r) for r in rows]

    def get_kpis(self) -> Dict[str, int]:
        today_prefix = datetime.now().strftime("%Y-%m-%d")
        with self._lock, self._connect() as conn:
            total_contents = conn.execute(
                "SELECT COUNT(*) FROM contents"
            ).fetchone()[0]
            stored_comments = conn.execute(
                "SELECT COUNT(*) FROM comments"
            ).fetchone()[0]
            interaction_comments = conn.execute(
                "SELECT COALESCE(SUM(comments), 0) FROM contents"
            ).fetchone()[0]
            today_new = conn.execute(
                "SELECT COUNT(*) FROM contents WHERE first_seen LIKE ?",
                (f"{today_prefix}%",),
            ).fetchone()[0]
            platform_cnt = conn.execute(
                "SELECT COUNT(DISTINCT platform) FROM contents"
            ).fetchone()[0]

        return {
            "totalContents": int(total_contents),
            "domains": len(config.DOMAINS),
            "comments": int(stored_comments + interaction_comments),
            "todayNew": int(today_new),
            "platforms": int(platform_cnt or 1),
        }

    def content_count(self) -> int:
        with self._lock, self._connect() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM contents").fetchone()[0])


def local_iso_now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
