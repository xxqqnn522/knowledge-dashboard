"""Multi-platform public knowledge crawlers (stdlib only, polite per-host throttling).

Supported public platforms:
1. B站 (api.bilibili.com) - Video courses, tutorials & public comments
2. 喜马拉雅 (www.ximalaya.com) - Audio albums & paid courses
3. 微信读书 (weread.qq.com) - E-books, ratings & paid books
4. 稀土掘金 (api.juejin.cn) - Tech/career articles & paid booklets (掘金小册)
5. CSDN (so.csdn.net) - IT, exam & AI knowledge posts
"""

import html
import http.cookiejar
import json
import re
import time
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

from . import config

_TAG_RE = re.compile(r"<[^>]+>")

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 Chrome/120 Safari/537.36"
)


def clean_title(raw: str) -> str:
    """Strip HTML highlight tags and unescape HTML entities."""
    if not raw:
        return ""
    return html.unescape(_TAG_RE.sub("", str(raw))).strip()


def _to_int(value: Any) -> int:
    try:
        return int(float(value or 0))
    except (TypeError, ValueError):
        return 0


def _to_float(value: Any) -> float:
    try:
        return round(float(value or 0.0), 2)
    except (TypeError, ValueError):
        return 0.0


class _ThrottledJsonClient:
    """Base HTTP JSON helper with per-instance sequential throttling."""

    def __init__(
        self,
        delay: float = config.OTHER_PLATFORM_DELAY,
        timeout: float = config.REQUEST_TIMEOUT,
        retries: int = config.REQUEST_RETRIES,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> None:
        self.delay = delay
        self.timeout = timeout
        self.retries = retries
        self.cookie_jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookie_jar)
        )
        self.headers = {
            "User-Agent": _UA,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }
        if extra_headers:
            self.headers.update(extra_headers)
        self._last_ts = 0.0

    def _throttle(self) -> None:
        if self._last_ts > 0 and self.delay > 0:
            elapsed = time.monotonic() - self._last_ts
            if elapsed < self.delay:
                time.sleep(self.delay - elapsed)
        self._last_ts = time.monotonic()

    def request_json(
        self,
        url: str,
        method: str = "GET",
        json_body: Optional[Dict[str, Any]] = None,
    ) -> Any:
        body_bytes = (
            json.dumps(json_body).encode("utf-8") if json_body is not None else None
        )
        hdrs = dict(self.headers)
        if body_bytes is not None:
            hdrs["Content-Type"] = "application/json"

        last_exc: Optional[Exception] = None
        for attempt in range(self.retries + 1):
            self._throttle()
            req = urllib.request.Request(url, data=body_bytes, headers=hdrs, method=method)
            try:
                with self.opener.open(req, timeout=self.timeout) as resp:
                    raw = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw)
            except Exception as exc:
                last_exc = exc
                time.sleep(0.8 * (attempt + 1))
        if last_exc is not None:
            raise last_exc
        return None


class BiliClient(_ThrottledJsonClient):
    """Bilibili public search and comment client."""

    def __init__(
        self,
        delay: float = config.REQUEST_DELAY,
        timeout: float = config.REQUEST_TIMEOUT,
        retries: int = config.REQUEST_RETRIES,
    ) -> None:
        super().__init__(
            delay=delay,
            timeout=timeout,
            retries=retries,
            extra_headers={"Referer": "https://www.bilibili.com"},
        )
        self._cookie_ready = False

    def ensure_cookies(self) -> None:
        if self._cookie_ready:
            return
        req = urllib.request.Request("https://www.bilibili.com", headers=self.headers)
        try:
            with self.opener.open(req, timeout=self.timeout) as resp:
                resp.read(1024)
            self._cookie_ready = True
            self._last_ts = time.monotonic()
        except Exception:
            self._cookie_ready = False

    def _get_bili_json(self, url: str) -> Optional[Dict[str, Any]]:
        self.ensure_cookies()
        last_exc: Optional[Exception] = None
        for attempt in range(self.retries + 1):
            self._throttle()
            req = urllib.request.Request(url, headers=self.headers)
            try:
                with self.opener.open(req, timeout=self.timeout) as resp:
                    raw = resp.read().decode("utf-8", errors="replace")
                data = json.loads(raw)
                if isinstance(data, dict) and data.get("code") == 0:
                    return data
                code = data.get("code") if isinstance(data, dict) else "invalid"
                msg = data.get("message") if isinstance(data, dict) else "non-dict"
                last_exc = RuntimeError(f"Bili API code={code} message={msg}")
                if code in (-412, -352):
                    self._cookie_ready = False
                    time.sleep(2.0 * (attempt + 1))
                    self.ensure_cookies()
            except Exception as exc:
                last_exc = exc
                time.sleep(1.0 * (attempt + 1))
        if last_exc is not None:
            raise last_exc
        return None

    def search(self, keyword: str) -> List[Dict[str, Any]]:
        encoded = urllib.parse.quote(keyword)
        url = f"https://api.bilibili.com/x/web-interface/search/all/v2?keyword={encoded}"
        payload = self._get_bili_json(url)
        if not payload:
            return []

        blocks = (payload.get("data") or {}).get("result") or []
        videos: List[Dict[str, Any]] = []
        for blk in blocks:
            if blk.get("result_type") != "video":
                continue
            for item in blk.get("data") or []:
                bvid = str(item.get("bvid") or "").strip()
                if not bvid:
                    continue
                title = clean_title(str(item.get("title") or ""))
                videos.append(
                    {
                        "uid": f"bili:{bvid}",
                        "platform": "B站",
                        "aid": _to_int(item.get("aid")),
                        "bvid": bvid,
                        "title": title,
                        "url": f"https://www.bilibili.com/video/{bvid}",
                        "play": _to_int(item.get("play")),
                        "views": _to_int(item.get("play")),
                        "review": _to_int(item.get("review")),
                        "comments": _to_int(item.get("review")),
                        "favorites": _to_int(item.get("favorites")),
                        "video_review": _to_int(item.get("video_review")),
                        "like": _to_int(item.get("like")),
                        "likes": _to_int(item.get("like")),
                        "price": 0.0,
                        "sales": 0,
                        "pubdate": _to_int(item.get("pubdate")),
                        "tag": str(item.get("tag") or ""),
                        "author": str(item.get("author") or ""),
                    }
                )
            break
        return videos

    def comments(self, aid: int, limit: int = 20) -> List[str]:
        if not aid:
            return []
        endpoints = [
            f"https://api.bilibili.com/x/v2/reply/main?type=1&oid={aid}&mode=3",
            f"https://api.bilibili.com/x/v2/reply?type=1&oid={aid}&sort=2&ps={limit}",
        ]
        for url in endpoints:
            try:
                payload = self._get_bili_json(url)
                if not payload:
                    continue
                replies = (payload.get("data") or {}).get("replies") or []
                texts: List[str] = []
                for rep in replies[:limit]:
                    msg = ((rep.get("content") or {}).get("message") or "").strip()
                    if msg:
                        texts.append(msg)
                if texts:
                    return texts
            except Exception:
                continue
        return []


class XimalayaClient(_ThrottledJsonClient):
    """Ximalaya public audio album & paid course search client."""

    def search_albums(self, keyword: str, rows: int = 18) -> List[Dict[str, Any]]:
        encoded = urllib.parse.quote(keyword)
        url = (
            f"https://www.ximalaya.com/revision/search"
            f"?core=album&kw={encoded}&page=1&rows={rows}"
        )
        payload = self.request_json(url)
        docs = (
            (((payload or {}).get("data") or {}).get("result") or {})
            .get("response") or {}
        ).get("docs") or []

        items: List[Dict[str, Any]] = []
        for doc in docs:
            album_id = doc.get("id")
            if not album_id:
                continue
            price = _to_float(doc.get("discounted_price") or doc.get("price") or 0)
            plays = _to_int(doc.get("play"))
            comments = _to_int(doc.get("comments_count") or doc.get("count_comment"))
            created_ms = _to_int(doc.get("created_at"))
            pubdate = created_ms // 1000 if created_ms > 10_000_000_000 else created_ms
            items.append(
                {
                    "uid": f"xm:{album_id}",
                    "platform": "喜马拉雅",
                    "title": clean_title(doc.get("title") or ""),
                    "url": f"https://www.ximalaya.com/album/{album_id}",
                    "views": plays,
                    "comments": comments,
                    "likes": _to_int(doc.get("tracks")),
                    "favorites": 0,
                    "price": price if doc.get("is_paid") or price > 0 else 0.0,
                    "sales": max(1, plays // 500) if price > 0 else 0,
                    "pubdate": pubdate,
                    "author": str(doc.get("nickname") or ""),
                }
            )
        return items


class WeReadClient(_ThrottledJsonClient):
    """WeRead (微信读书) public book & column search client."""

    def search_books(self, keyword: str, count: int = 18) -> List[Dict[str, Any]]:
        encoded = urllib.parse.quote(keyword)
        url = f"https://weread.qq.com/web/search/global?keyword={encoded}&maxIdx=0&count={count}"
        payload = self.request_json(url)
        books = (payload or {}).get("books") or []

        items: List[Dict[str, Any]] = []
        for entry in books:
            info = entry.get("bookInfo") or {}
            book_id = str(info.get("bookId") or "").strip()
            if not book_id:
                continue
            price = _to_float(info.get("price"))
            rating_cnt = _to_int(info.get("newRatingCount"))
            reading_cnt = _to_int(entry.get("readingCount") or info.get("readingCount"))
            popularity = max(reading_cnt * 20, rating_cnt * 35, 50)
            items.append(
                {
                    "uid": f"wr:{book_id}",
                    "platform": "微信读书",
                    "title": clean_title(info.get("title") or ""),
                    "url": f"https://weread.qq.com/web/search/books?author={urllib.parse.quote(clean_title(info.get('title') or ''))}",
                    "views": popularity,
                    "comments": rating_cnt,
                    "likes": _to_int(info.get("newRating")),
                    "favorites": reading_cnt,
                    "price": price if price > 0 else 0.0,
                    "sales": max(1, rating_cnt + reading_cnt) if price > 0 else 0,
                    "pubdate": int(time.time()),
                    "author": str(info.get("author") or ""),
                }
            )
        return items


class JuejinClient(_ThrottledJsonClient):
    """Juejin (稀土掘金) public article search & paid booklet client."""

    def search_articles(self, keyword: str, limit: int = 18) -> List[Dict[str, Any]]:
        url = "https://api.juejin.cn/search_api/v1/search"
        payload = self.request_json(
            url,
            method="POST",
            json_body={
                "key_word": keyword,
                "id_type": 2,
                "cursor": "0",
                "limit": limit,
                "search_type": 0,
            },
        )
        rows = (payload or {}).get("data") or []
        items: List[Dict[str, Any]] = []
        for row in rows:
            model = row.get("result_model") or {}
            info = model.get("article_info") or {}
            aid = str(info.get("article_id") or "").strip()
            if not aid:
                continue
            items.append(
                {
                    "uid": f"jj:{aid}",
                    "platform": "稀土掘金",
                    "title": clean_title(info.get("title") or ""),
                    "url": f"https://juejin.cn/post/{aid}",
                    "views": _to_int(info.get("view_count")),
                    "comments": _to_int(info.get("comment_count")),
                    "likes": _to_int(info.get("digg_count")),
                    "favorites": _to_int(info.get("collect_count")),
                    "price": 0.0,
                    "sales": 0,
                    "pubdate": _to_int(info.get("ctime")),
                    "author": str((model.get("author_user_info") or {}).get("user_name") or ""),
                }
            )
        return items

    def list_booklets(self, pages: int = 3) -> List[Dict[str, Any]]:
        """Fetch paid Juejin booklets (掘金小册) with real RMB prices and buy_count."""
        url = "https://api.juejin.cn/booklet_api/v1/booklet/listbycategory"
        items: List[Dict[str, Any]] = []
        cursor = "0"
        for _ in range(pages):
            payload = self.request_json(
                url,
                method="POST",
                json_body={"category_id": "0", "cursor": cursor, "limit": 20},
            )
            rows = (payload or {}).get("data") or []
            if not rows:
                break
            for row in rows:
                info = row.get("base_info") or {}
                bid = str(info.get("booklet_id") or "").strip()
                if not bid:
                    continue
                price_yuan = _to_float(_to_int(info.get("price")) / 100.0)
                buy_cnt = _to_int(info.get("buy_count"))
                title = clean_title(info.get("title") or "")
                domain = "AI人工智能" if any(k in title.upper() for k in ("AI", "AGENT", "大模型", "GPT", "LLM")) else "编程技术"
                items.append(
                    {
                        "uid": f"jjb:{bid}",
                        "platform": "稀土掘金",
                        "domain": domain,
                        "title": title,
                        "url": f"https://juejin.cn/book/{bid}",
                        "views": buy_cnt * 15,
                        "comments": 0,
                        "likes": buy_cnt,
                        "favorites": buy_cnt,
                        "price": price_yuan,
                        "sales": buy_cnt,
                        "pubdate": _to_int(info.get("ctime")),
                        "author": str(((row.get("user_info") or {}).get("user_name")) or ""),
                    }
                )
            next_cur = str((payload or {}).get("cursor") or "")
            if not next_cur or next_cur == cursor:
                break
            cursor = next_cur
        return items


class CsdnClient(_ThrottledJsonClient):
    """CSDN public search client."""

    def search_posts(self, keyword: str, limit: int = 20) -> List[Dict[str, Any]]:
        encoded = urllib.parse.quote(keyword)
        url = f"https://so.csdn.net/api/v3/search?q={encoded}&t=all&p=1"
        payload = self.request_json(url)
        rows = (payload or {}).get("result_vos") or []

        items: List[Dict[str, Any]] = []
        for row in rows[:limit]:
            cid = str(row.get("id") or row.get("url") or "").strip()
            if not cid:
                continue
            ctime_ms = _to_int(row.get("create_time"))
            pubdate = ctime_ms // 1000 if ctime_ms > 10_000_000_000 else ctime_ms
            raw_url = str(row.get("url") or "").split("?")[0]
            items.append(
                {
                    "uid": f"csdn:{cid[:64]}",
                    "platform": "CSDN",
                    "title": clean_title(row.get("title") or ""),
                    "url": raw_url,
                    "views": _to_int(row.get("view")),
                    "comments": _to_int(row.get("comment")),
                    "likes": _to_int(row.get("digg")),
                    "favorites": _to_int(row.get("collections")),
                    "price": 0.0,
                    "sales": 0,
                    "pubdate": pubdate,
                    "author": str(row.get("nickname") or row.get("author") or ""),
                }
            )
        return items
