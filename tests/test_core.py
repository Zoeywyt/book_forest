import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from book_forest.catalog import BY_ID, PLANTS
from book_forest.store import Store
from book_forest.weread import Client, WeReadError, sync
from book_forest.ui import draw_plant


class StoreTest(unittest.TestCase):
    def test_match_is_persistent_and_backup_can_restore_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "local.sqlite3"
            store = Store(path)
            first = store.upsert_book("book1", "一本书", "作者")
            store.update_progress("book1", 31)
            store.put_notes("book1", [{"note_id": "h:1", "kind": "highlight", "content": "原句"}])
            backup = Path(tmp) / "backup.sqlite3"
            store.backup(backup)
            store.upsert_book("book1", "一本书·新版", "作者")
            store.update_progress("book1", 48)
            store.put_notes("book1", [{"note_id": "h:1", "kind": "highlight", "content": "原句"}])
            self.assertEqual(len(store.notes("book1")), 1)
            self.assertEqual(store.get_book("book1")["plant_id"], first["plant_id"])
            rescue = store.restore(backup)
            self.assertTrue(rescue.exists())
            self.assertEqual(store.get_book("book1")["progress"], 31)
            self.assertEqual(len(store.events("book1")), 1)
            self.assertEqual(store.get_book("book1")["plant_id"], first["plant_id"])
            store.close()

    def test_catalog_has_unique_species(self):
        self.assertEqual(len(PLANTS), len(BY_ID))
        self.assertGreaterEqual(len(PLANTS), 40)


class ClientTest(unittest.TestCase):
    def test_official_pagination_and_distinct_note_kinds(self):
        seen = []

        def transport(body):
            seen.append(body)
            self.assertEqual(body["skill_version"], "1.0.6")
            self.assertNotIn("params", body)
            endpoint = body["api_name"]
            if endpoint == "/shelf/sync":
                return {"books": [{"bookId": "a", "title": "书"}], "albums": [{"albumInfo": {"name": "有声"}}]}
            if endpoint == "/user/notebooks":
                if "lastSort" not in body:
                    return {"books": [{"bookId": "a", "sort": 10}], "hasMore": 1}
                return {"books": [{"bookId": "b", "sort": 9}], "hasMore": 0}
            if endpoint == "/book/getprogress":
                return {"book": {"progress": 1, "chapterUid": 42}}
            if endpoint == "/book/bookmarklist":
                return {"updated": [{"bookmarkId": "one", "type": 1, "markText": "一段文字", "chapterUid": 42},
                                    {"bookmarkId": "two", "type": 0, "markText": "书签"}],
                        "chapters": [{"chapterUid": 42, "title": "第二章"}]}
            if endpoint == "/review/list/mine":
                if body["synckey"] == 0:
                    return {"reviews": [{"review": {"reviewId": "r1", "content": "自己的想法", "abstract": "一段文字", "chapterUid": 42}}],
                            "hasMore": 1, "synckey": 123}
                return {"reviews": [{"review": {"reviewId": "r2", "content": "整本书的想法"}}], "hasMore": 0}
            raise AssertionError(endpoint)

        client = Client("test-key", transport)
        self.assertEqual(len(client.shelf()), 1)
        self.assertEqual(set(client.notebooks()), {"a", "b"})
        self.assertEqual(client.progress("a")["progress"], 1)
        notes = client.notes("a")
        self.assertEqual([n["kind"] for n in notes], ["highlight", "thought", "thought"])
        self.assertEqual(notes[0]["chapter_name"], "第二章")
        self.assertEqual(notes[1]["excerpt"], "一段文字")
        self.assertEqual(seen[-1]["synckey"], 123)

    def test_progress_requires_official_percentage(self):
        client = Client("test-key", lambda _: {"book": {"progress": 101}})
        with self.assertRaises(WeReadError):
            client.progress("a")

    def test_temporary_gateway_error_retries_once(self):
        attempts = []
        def transport(body):
            attempts.append(body["api_name"])
            return {"errcode": 499, "errmsg": "暂时受限"} if len(attempts) == 1 else {"books": []}
        with patch("book_forest.weread.time.sleep"):
            self.assertEqual(Client("test-key", transport).shelf(), [])
        self.assertEqual(len(attempts), 2)

    def test_sync_keeps_book_when_progress_request_fails(self):
        def transport(body):
            if body["api_name"] == "/shelf/sync":
                return {"books": [{"bookId": "a", "title": "已在书架"}]}
            if body["api_name"] == "/user/notebooks":
                return {"books": [], "hasMore": 0}
            return {"errcode": 500, "errmsg": "暂时不可用"}
        events = []
        with patch("book_forest.weread.time.sleep"):
            sync(Client("test-key", transport), lambda k, p: events.append((k, p)), delay=0)
        self.assertEqual(events[0][0], "shelf")
        self.assertEqual(len(events[0][1]), 1)
        fetched = [p for k, p in events if k == "book"]
        self.assertEqual(len(fetched), 1)
        self.assertEqual(fetched[0][0]["title"], "已在书架")
        self.assertIsNone(fetched[0][1])
        self.assertEqual(events[-1], ("done", (0, 1)))

    def test_plant_archetypes_render_without_display(self):
        class Canvas:
            def __getattr__(self, name):
                if name.startswith("create_"):
                    return lambda *args, **kwargs: None
                raise AttributeError(name)
        for plant in PLANTS:
            draw_plant(Canvas(), 100, 200, plant, 67, 8, 5)


if __name__ == "__main__":
    unittest.main()
