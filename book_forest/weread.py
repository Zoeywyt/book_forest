"""Tencent WeChat Reading Agent Gateway client (official skill v1.0.6)."""

from __future__ import annotations

import json
import time
from urllib import request, error

GATEWAY = "https://i.weread.qq.com/api/agent/gateway"
SKILL_VERSION = "1.0.6"


class WeReadError(Exception):
    pass


class Client:
    def __init__(self, api_key: str, transport=None):
        if not api_key.strip():
            raise ValueError("请先输入微信读书 API Key")
        self.api_key = api_key.strip()
        self.transport = transport

    def call(self, api_name: str, **params) -> dict:
        body = {"api_name": api_name, **params, "skill_version": SKILL_VERSION}
        for attempt in range(3):
            try:
                if self.transport:
                    result = self.transport(body)
                else:
                    payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
                    req = request.Request(GATEWAY, payload, {
                        "Authorization": "Bearer " + self.api_key,
                        "Content-Type": "application/json",
                        "User-Agent": "BookForest/0.1",
                    }, method="POST")
                    with request.urlopen(req, timeout=25) as response:
                        result = json.load(response)
            except error.HTTPError as exc:
                if exc.code in (429, 499, 500, 502, 503, 504) and attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise WeReadError(f"微信读书接口返回 HTTP {exc.code}") from None
            except (error.URLError, TimeoutError) as exc:
                if attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise WeReadError("网络连接失败或超时") from exc
            if not isinstance(result, dict):
                raise WeReadError("接口返回内容不是对象")
            code = result.get("errcode")
            if code not in (None, 0, "0"):
                if str(code) in ("429", "499", "500", "502", "503", "504") and attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise WeReadError(str(result.get("errmsg") or result.get("message") or "微信读书接口请求失败"))
            return result
        raise WeReadError("请求重试次数已用完")

    def shelf(self) -> list[dict]:
        response = self.call("/shelf/sync")
        books = response.get("books")
        if not isinstance(books, list):
            raise WeReadError("接口未返回书架 books 列表")
        return [item for item in books if isinstance(item, dict) and item.get("bookId") and item.get("title")]

    def notebooks(self) -> dict[str, dict]:
        result, cursor, seen = {}, None, set()
        while True:
            params = {"count": 100}
            if cursor is not None:
                params["lastSort"] = cursor
            page = self.call("/user/notebooks", **params)
            books = page.get("books", [])
            if not isinstance(books, list):
                raise WeReadError("笔记目录格式错误")
            for item in books:
                if isinstance(item, dict) and item.get("bookId"):
                    result[str(item["bookId"])] = item
            if not page.get("hasMore"):
                break
            next_cursor = books[-1].get("sort") if books else None
            if next_cursor is None or next_cursor in seen:
                raise WeReadError("笔记目录分页游标重复")
            seen.add(next_cursor)
            cursor = next_cursor
        return result

    def progress(self, book_id: str) -> dict:
        response = self.call("/book/getprogress", bookId=book_id)
        book = response.get("book")
        if not isinstance(book, dict) or "progress" not in book:
            raise WeReadError("接口未返回阅读进度")
        value = int(book["progress"])
        if not 0 <= value <= 100:
            raise WeReadError("阅读进度超出范围")
        return book

    def notes(self, book_id: str) -> list[dict]:
        highlights = self.call("/book/bookmarklist", bookId=book_id)
        chapters = {str(c.get("chapterUid")): c.get("title", "")
                    for c in highlights.get("chapters", []) if isinstance(c, dict)}
        entries = []
        for item in highlights.get("updated", []):
            if not isinstance(item, dict) or item.get("type") != 1 or not item.get("bookmarkId"):
                continue
            entries.append({"note_id": "h:" + str(item["bookmarkId"]), "kind": "highlight",
                            "content": item.get("markText") or "", "chapter_uid": item.get("chapterUid"),
                            "chapter_name": chapters.get(str(item.get("chapterUid")), ""),
                            "created_at": item.get("createTime")})
        cursor, seen = 0, set()
        while True:
            page = self.call("/review/list/mine", bookid=book_id, synckey=cursor, count=100)
            for item in page.get("reviews", []):
                review = item.get("review", {}) if isinstance(item, dict) else {}
                if not isinstance(review, dict) or not review.get("reviewId"):
                    continue
                entries.append({"note_id": "t:" + str(review["reviewId"]), "kind": "thought",
                                "content": review.get("content") or "", "excerpt": review.get("abstract") or "",
                                "chapter_uid": review.get("chapterUid"),
                                "chapter_name": review.get("chapterName") or chapters.get(str(review.get("chapterUid")), ""),
                                "created_at": review.get("createTime")})
            if not page.get("hasMore"):
                break
            next_cursor = page.get("synckey")
            if next_cursor is None or next_cursor == cursor or next_cursor in seen:
                raise WeReadError("个人想法分页游标重复")
            seen.add(next_cursor)
            cursor = next_cursor
        return entries


def sync(client: Client, emit, delay=0.18):
    """Fetch only; the UI thread handles SQLite writes when draining the event queue."""
    books = client.shelf()
    emit("shelf", books)
    emit("status", f"书架已载入 {len(books)} 本电子书，正在查询阅读进度和笔记…")
    try:
        notebooks = client.notebooks()
    except WeReadError as exc:
        notebooks = {}
        emit("status", f"笔记目录暂不可用：{exc}。继续同步阅读进度。")
    known = {str(item["bookId"]) for item in books}
    extra = []
    for book_id, item in notebooks.items():
        info = item.get("book") or {}
        if book_id not in known and isinstance(info, dict) and info.get("title"):
            extra.append({"bookId":book_id,"title":info["title"],"author":info.get("author") or "",
                          "readerLink":info.get("readerLink") or "","deepLink":info.get("deepLink") or ""})
    if extra:
        emit("shelf", extra)
        books.extend(extra)
    emit("status", f"正在更新 {len(books)} 本书（含 {len(extra)} 本书架外的笔记书）…")
    successes = failures = 0
    for index, book in enumerate(books, 1):
        book_id = str(book["bookId"])
        progress = notes = None
        errors = []
        try:
            progress = client.progress(book_id)
            time.sleep(delay)
        except (WeReadError, ValueError) as exc:
            errors.append(f"进度：{exc}")
        if book_id in notebooks:
            try:
                notes = client.notes(book_id)
                time.sleep(delay)
            except WeReadError as exc:
                errors.append(f"笔记：{exc}")
        emit("book", (book, progress, notes))
        if errors:
            failures += 1
            emit("status", f"{index}/{len(books)} · {book['title']}：{'；'.join(errors)}")
        else:
            successes += 1
            emit("status", f"正在生长 {index}/{len(books)} · {book['title']}")
    emit("done", (successes, failures))
