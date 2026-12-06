"""Background scheduler orchestrating 5 knowledge platforms concurrently per host."""

import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set

from . import analyzer, config
from .crawler import (
    BiliClient,
    CsdnClient,
    JuejinClient,
    WeReadClient,
    XimalayaClient,
)
from .storage import DashboardStorage, local_iso_now


class RefreshScheduler:
    """Runs initial and periodic multi-platform refreshes without overlapping."""

    def __init__(self, storage: Optional[DashboardStorage] = None) -> None:
        self.storage = storage or DashboardStorage()
        self._run_lock = threading.Lock()
        self._status_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._status: Dict[str, Any] = {
            "running": False,
            "lastRun": None,
            "nextRun": None,
            "lastError": None,
            "progress": "0/0",
        }

    def get_status(self) -> Dict[str, Any]:
        with self._status_lock:
            return dict(self._status)

    def _set_status(self, **kwargs: Any) -> None:
        with self._status_lock:
            self._status.update(kwargs)

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(
            target=self._loop, name="RefreshScheduler", daemon=True
        )
        self._thread.start()

    def trigger_now(self) -> bool:
        with self._status_lock:
            if self._status["running"]:
                return False
        t = threading.Thread(target=self.run_once, name="ManualRefresh", daemon=True)
        t.start()
        return True

    def _loop(self) -> None:
        self.run_once()
        interval_sec = config.INTERVAL_MINUTES * 60
        while not self._stop_event.wait(interval_sec):
            self.run_once()

    def run_once(self) -> None:
        if not self._run_lock.acquire(blocking=False):
            return

        # B站 (12 domains + 22 keywords + 12 comments = 46)
        # + 喜马拉雅 (12) + 微信读书 (12) + 稀土掘金 (12 + 1 booklet batch = 13) + CSDN (12) = 95 steps
        n_dom = len(config.DOMAINS)
        n_kw = len(config.KEYWORDS)
        total_steps = (n_dom + n_kw + n_dom) + n_dom * 4 + 1
        attempted_core = (n_dom + n_kw) + n_dom * 4 + 1

        state_lock = threading.Lock()
        completed = 0
        succeeded = 0
        errors: List[str] = []
        active_platforms: Set[str] = set()

        def step_done(ok: bool = False, plat: Optional[str] = None, err: Optional[str] = None) -> None:
            nonlocal completed, succeeded
            with state_lock:
                completed += 1
                if ok:
                    succeeded += 1
                if plat and ok:
                    active_platforms.add(plat)
                if err:
                    errors.append(err)
                done_snap = completed
            self._set_status(progress=f"{done_snap}/{total_steps}")

        try:
            self._set_status(
                running=True,
                lastError=None,
                progress=f"0/{total_steps}",
            )
            now_ts = local_iso_now()
            next_dt = datetime.now(timezone.utc).astimezone() + timedelta(
                minutes=config.INTERVAL_MINUTES
            )
            next_ts = next_dt.isoformat(timespec="seconds")

            platform_domain_items: Dict[str, Dict[str, List[Dict[str, Any]]]] = {
                p: {} for p in config.PLATFORMS
            }
            keyword_videos: Dict[str, List[Dict[str, Any]]] = {}
            domain_comments: Dict[str, List[str]] = {}

            # Worker 1: Bilibili (strictly sequential on api.bilibili.com)
            def run_bili() -> None:
                client = BiliClient()
                for domain, query in config.DOMAINS.items():
                    try:
                        vids = client.search(query)
                        if vids:
                            platform_domain_items["B站"][domain] = vids
                            self.storage.upsert_contents(vids, domain, query, now_ts)
                            step_done(ok=True, plat="B站")
                        else:
                            step_done(ok=False)
                    except Exception as exc:
                        step_done(ok=False, err=f"B站({domain}): {exc}")

                for kw in config.KEYWORDS:
                    name = kw["name"]
                    category = kw["category"]
                    try:
                        vids = client.search(name)
                        if vids:
                            keyword_videos[name] = vids
                            self.storage.upsert_contents(vids, category, name, now_ts)
                            step_done(ok=True, plat="B站")
                        else:
                            step_done(ok=False)
                    except Exception as exc:
                        step_done(ok=False, err=f"B站({name}): {exc}")

                for domain in config.DOMAINS:
                    vids = platform_domain_items["B站"].get(domain) or []
                    if vids:
                        top_vid = max(vids, key=lambda v: int(v.get("play") or 0))
                        aid = int(top_vid.get("aid") or 0)
                        if aid:
                            try:
                                domain_comments[domain] = client.comments(aid, limit=20)
                            except Exception:
                                domain_comments[domain] = []
                    step_done(ok=False)

            # Worker 2: Ximalaya & WeRead (sequential per host)
            def run_audio_books() -> None:
                xm = XimalayaClient()
                for domain, short_q in config.DOMAIN_SHORT_QUERIES.items():
                    try:
                        rows = xm.search_albums(short_q, rows=18)
                        if rows:
                            platform_domain_items["喜马拉雅"][domain] = rows
                            self.storage.upsert_contents(rows, domain, short_q, now_ts)
                            step_done(ok=True, plat="喜马拉雅")
                        else:
                            step_done(ok=False)
                    except Exception as exc:
                        step_done(ok=False, err=f"喜马拉雅({domain}): {exc}")

                wr = WeReadClient()
                for domain, short_q in config.DOMAIN_SHORT_QUERIES.items():
                    try:
                        rows = wr.search_books(short_q, count=18)
                        if rows:
                            platform_domain_items["微信读书"][domain] = rows
                            self.storage.upsert_contents(rows, domain, short_q, now_ts)
                            step_done(ok=True, plat="微信读书")
                        else:
                            step_done(ok=False)
                    except Exception as exc:
                        step_done(ok=False, err=f"微信读书({domain}): {exc}")

            # Worker 3: Juejin (articles + paid booklets) & CSDN (sequential per host)
            def run_tech_communities() -> None:
                jj = JuejinClient()
                for domain, short_q in config.DOMAIN_SHORT_QUERIES.items():
                    try:
                        rows = jj.search_articles(short_q, limit=18)
                        if rows:
                            platform_domain_items["稀土掘金"][domain] = rows
                            self.storage.upsert_contents(rows, domain, short_q, now_ts)
                            step_done(ok=True, plat="稀土掘金")
                        else:
                            step_done(ok=False)
                    except Exception as exc:
                        step_done(ok=False, err=f"稀土掘金({domain}): {exc}")

                try:
                    booklets = jj.list_booklets(pages=3)
                    if booklets:
                        self.storage.upsert_contents(booklets, "编程技术", "掘金小册", now_ts)
                        step_done(ok=True, plat="稀土掘金")
                    else:
                        step_done(ok=False)
                except Exception as exc:
                    step_done(ok=False, err=f"掘金小册: {exc}")

                cs = CsdnClient()
                for domain, short_q in config.DOMAIN_SHORT_QUERIES.items():
                    try:
                        rows = cs.search_posts(short_q, limit=20)
                        if rows:
                            platform_domain_items["CSDN"][domain] = rows
                            self.storage.upsert_contents(rows, domain, short_q, now_ts)
                            step_done(ok=True, plat="CSDN")
                        else:
                            step_done(ok=False)
                    except Exception as exc:
                        step_done(ok=False, err=f"CSDN({domain}): {exc}")

            workers = [
                threading.Thread(target=run_bili, name="Crawler-Bili", daemon=True),
                threading.Thread(target=run_audio_books, name="Crawler-AudioBook", daemon=True),
                threading.Thread(target=run_tech_communities, name="Crawler-Tech", daemon=True),
            ]
            for w in workers:
                w.start()
            for w in workers:
                w.join()

            ordered_active = [p for p in config.PLATFORMS if p in active_platforms]
            success_ratio = succeeded / attempted_core if attempted_core else 0.0
            last_error = errors[0] if errors else None

            if succeeded == 0:
                prev = analyzer.read_latest()
                if prev is not None:
                    prev.setdefault("meta", {})["lastError"] = last_error or "采集全部失败"
                    prev["meta"]["nextUpdateAt"] = next_ts
                    analyzer.write_latest_atomic(prev)
                else:
                    fallback = analyzer.build_mock_dashboard(
                        updated_at=now_ts,
                        next_update_at=next_ts,
                        last_error=last_error or "采集全部失败",
                    )
                    analyzer.write_latest_atomic(fallback)
                self._set_status(
                    lastRun=now_ts,
                    nextRun=next_ts,
                    lastError=last_error or "采集全部失败",
                )
            else:
                dashboard = analyzer.build_live_dashboard(
                    storage=self.storage,
                    platform_domain_items=platform_domain_items,
                    keyword_videos=keyword_videos,
                    domain_comments=domain_comments,
                    active_platforms=ordered_active,
                    now_ts=now_ts,
                    next_update_at=next_ts,
                    success_ratio=success_ratio,
                    last_error=last_error,
                )
                analyzer.write_latest_atomic(dashboard)
                self._set_status(
                    lastRun=now_ts,
                    nextRun=next_ts,
                    lastError=last_error,
                )
        except Exception as exc:
            err_msg = str(exc)
            now_ts = local_iso_now()
            next_ts = (
                datetime.now(timezone.utc).astimezone()
                + timedelta(minutes=config.INTERVAL_MINUTES)
            ).isoformat(timespec="seconds")
            prev = analyzer.read_latest()
            if prev is not None:
                prev.setdefault("meta", {})["lastError"] = err_msg
                prev["meta"]["nextUpdateAt"] = next_ts
                analyzer.write_latest_atomic(prev)
            self._set_status(lastRun=now_ts, nextRun=next_ts, lastError=err_msg)
        finally:
            self._set_status(running=False)
            self._run_lock.release()
