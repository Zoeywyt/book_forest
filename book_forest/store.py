"""Durable local storage. Only this module touches the live SQLite connection."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import os
import secrets
import sqlite3

from book_forest.catalog import BY_ID, assign_plant


def data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    return (Path(base) if base else Path.home() / ".local" / "share") / "BookForest"


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: Path | None = None):
        self.path = Path(path or data_dir() / "forest.sqlite3")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS books (
                book_id TEXT PRIMARY KEY, title TEXT NOT NULL, author TEXT NOT NULL DEFAULT '',
                plant_id TEXT NOT NULL, progress INTEGER NOT NULL DEFAULT 0,
                chapter_uid INTEGER, reading_seconds INTEGER NOT NULL DEFAULT 0,
                last_read_at INTEGER, finish_at INTEGER, reader_link TEXT,
                created_at TEXT NOT NULL, synced_at TEXT
            );
            CREATE TABLE IF NOT EXISTS notes (
                note_id TEXT PRIMARY KEY, book_id TEXT NOT NULL REFERENCES books(book_id),
                kind TEXT NOT NULL CHECK(kind IN ('highlight','thought')),
                content TEXT NOT NULL, excerpt TEXT NOT NULL DEFAULT '',
                chapter_uid INTEGER, chapter_name TEXT NOT NULL DEFAULT '',
                created_at INTEGER
            );
            CREATE INDEX IF NOT EXISTS idx_notes_book ON notes(book_id,kind);
            CREATE TABLE IF NOT EXISTS progress_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT, book_id TEXT NOT NULL REFERENCES books(book_id),
                old_progress INTEGER, new_progress INTEGER NOT NULL, recorded_at TEXT NOT NULL
            );
        """)

    def close(self):
        self.db.close()

    def books(self, query: str = "") -> list[dict]:
        pattern = "%" + query.strip() + "%"
        return [dict(row) for row in self.db.execute(
            "SELECT * FROM books WHERE title LIKE ? OR author LIKE ? ORDER BY COALESCE(last_read_at,0) DESC, title COLLATE NOCASE",
            (pattern, pattern),
        )]

    def get_book(self, book_id: str) -> dict | None:
        row = self.db.execute("SELECT * FROM books WHERE book_id=?", (book_id,)).fetchone()
        return dict(row) if row else None

    def upsert_book(self, book_id: str, title: str, author: str = "", reader_link: str = "") -> dict:
        if not book_id or not title:
            raise ValueError("book_id and title are required")
        old = self.get_book(book_id)
        if not old:
            used = {row[0] for row in self.db.execute("SELECT plant_id FROM books")}
            plant_id = assign_plant(book_id, used, seed=secrets.randbits(64)).id
            with self.db:
                self.db.execute(
                    "INSERT INTO books(book_id,title,author,plant_id,reader_link,created_at) VALUES(?,?,?,?,?,?)",
                    (book_id, title, author, plant_id, reader_link, now()),
                )
        else:
            with self.db:
                self.db.execute(
                    "UPDATE books SET title=?,author=?,reader_link=COALESCE(NULLIF(?,''),reader_link) WHERE book_id=?",
                    (title, author, reader_link, book_id),
                )
        return self.get_book(book_id)

    def update_progress(self, book_id: str, progress: int, chapter_uid=None, reading_seconds=0,
                        last_read_at=None, finish_at=None):
        old = self.get_book(book_id)
        if not old:
            raise ValueError("book must exist before progress update")
        progress = max(0, min(100, int(progress)))
        with self.db:
            if progress != old["progress"] or old["synced_at"] is None:
                self.db.execute(
                    "INSERT INTO progress_events(book_id,old_progress,new_progress,recorded_at) VALUES(?,?,?,?)",
                    (book_id, old["progress"] if old["synced_at"] else None, progress, now()),
                )
            self.db.execute("""
                UPDATE books SET progress=?,chapter_uid=?,reading_seconds=?,last_read_at=?,finish_at=?,synced_at=?
                WHERE book_id=?
            """, (progress, chapter_uid, reading_seconds, last_read_at, finish_at, now(), book_id))

    def put_notes(self, book_id: str, notes: list[dict]):
        if not self.get_book(book_id):
            raise ValueError("book must exist before saving notes")
        with self.db:
            for note in notes:
                if not note.get("note_id"):
                    continue
                self.db.execute("""
                    INSERT INTO notes(note_id,book_id,kind,content,excerpt,chapter_uid,chapter_name,created_at)
                    VALUES(:note_id,:book_id,:kind,:content,:excerpt,:chapter_uid,:chapter_name,:created_at)
                    ON CONFLICT(note_id) DO UPDATE SET content=excluded.content,excerpt=excluded.excerpt,
                    chapter_uid=excluded.chapter_uid,chapter_name=excluded.chapter_name
                """, {"book_id": book_id, "kind": note["kind"], "content": note["content"],
                       "excerpt": note.get("excerpt", ""), "chapter_uid": note.get("chapter_uid"),
                       "chapter_name": note.get("chapter_name", ""), "created_at": note.get("created_at"),
                       "note_id": note["note_id"]})

    def notes(self, book_id: str) -> list[dict]:
        return [dict(row) for row in self.db.execute(
            "SELECT * FROM notes WHERE book_id=? ORDER BY COALESCE(created_at,0),note_id", (book_id,)
        )]

    def events(self, book_id: str) -> list[dict]:
        return [dict(row) for row in self.db.execute(
            "SELECT * FROM progress_events WHERE book_id=? ORDER BY id", (book_id,)
        )]

    def counts(self) -> tuple[int, int]:
        return (self.db.execute("SELECT count(*) FROM books").fetchone()[0],
                self.db.execute("SELECT count(*) FROM notes").fetchone()[0])

    def remove_demo(self):
        with self.db:
            self.db.execute("DELETE FROM notes WHERE book_id LIKE 'demo:%'")
            self.db.execute("DELETE FROM progress_events WHERE book_id LIKE 'demo:%'")
            self.db.execute("DELETE FROM books WHERE book_id LIKE 'demo:%'")

    def backup(self, target: Path):
        target = Path(target)
        if target.resolve() == self.path.resolve():
            raise ValueError("backup target cannot be the live database")
        target.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(target) as dest:
            self.db.backup(dest)

    def restore(self, source: Path):
        source = Path(source)
        if source.resolve() == self.path.resolve():
            raise ValueError("source cannot be the live database")
        with sqlite3.connect(source) as incoming:
            if incoming.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("备份数据库未通过完整性检查")
            expected = {"books", "notes", "progress_events"}
            found = {r[0] for r in incoming.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not expected.issubset(found):
                raise ValueError("文件不包含书籍森林数据")
            # Validate source before replacing and retain an independent recovery copy.
            rescue = self.path.parent / ("before-restore-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".sqlite3")
            self.backup(rescue)
            incoming.backup(self.db)
        self.db.execute("PRAGMA foreign_keys=ON")
        return rescue

    def plant(self, book_id: str):
        book = self.get_book(book_id)
        return BY_ID.get(book["plant_id"]) if book else None
