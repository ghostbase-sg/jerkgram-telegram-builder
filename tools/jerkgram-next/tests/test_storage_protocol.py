"""Synthetic capture contract traces. No Telegram databases or Postbox bindings."""
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
import errno
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest


MODELS = ("same-transaction", "sqlite-outbox", "journal-outbox")


@dataclass(frozen=True)
class Deletion:
    account: str
    chat: int
    namespace: int
    message: int
    capture: bool
    text: str = "synthetic message"
    media: str | None = None

    @property
    def identity(self):
        # The fixture exercises one delete event per message.
        return json.dumps([self.account, self.chat, self.namespace, self.message, "delete"])

    @property
    def payload(self):
        return json.dumps(asdict(self), sort_keys=True)


def fail(mode):
    if mode == "full":
        raise OSError(errno.ENOSPC, "injected full storage")
    if mode == "interrupt":
        raise InterruptedError("injected interruption")


class CaptureFixture:
    """One synthetic source transaction, with one of three commit layouts."""

    def __init__(self, root, model):
        self.model = model
        self.source = root / "source.sqlite"
        self.sink = root / "history.sqlite" if model == "sqlite-outbox" else self.source
        self.journal = root / "history.jsonl"
        with closing(sqlite3.connect(self.source)) as connection, connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS mutation (key TEXT PRIMARY KEY);
                CREATE TABLE IF NOT EXISTS outbox (key TEXT PRIMARY KEY, payload TEXT);
            """)
        if model == "journal-outbox":
            self.journal.touch(exist_ok=True)
            self.read_journal()  # Recover a dropped final frame before accepting work.
        else:
            with closing(sqlite3.connect(self.sink)) as connection, connection:
                connection.execute("CREATE TABLE IF NOT EXISTS event (key TEXT PRIMARY KEY, payload TEXT)")

    @staticmethod
    def put(connection, table, key, payload):
        # table is an internal fixture constant.
        existing = connection.execute(f"SELECT payload FROM {table} WHERE key = ?", (key,)).fetchone()
        if existing is None:
            connection.execute(f"INSERT INTO {table} VALUES (?, ?)", (key, payload))
        elif existing[0] != payload:
            raise ValueError("conflicting capture payload")

    def replay(self, deletions, fault=None):
        with closing(sqlite3.connect(self.source)) as connection, connection:
            if fault == "sqlite-full":
                page_count = connection.execute("PRAGMA page_count").fetchone()[0]
                connection.execute(f"PRAGMA max_page_count={page_count}")
            for deletion in deletions:
                connection.execute("INSERT OR IGNORE INTO mutation VALUES (?)", (deletion.identity,))
                if deletion.capture:
                    table = "event" if self.model == "same-transaction" else "outbox"
                    self.put(connection, table, deletion.identity, deletion.payload)
            fail(fault)

    def read_journal(self):
        raw = self.journal.read_bytes()
        end = raw.rfind(b"\n") + 1
        if end < len(raw):
            with self.journal.open("r+b") as handle:
                handle.truncate(end)
                os.fsync(handle.fileno())
        events = {}
        for frame in raw[:end].splitlines():
            key, payload = json.loads(frame)
            if events.setdefault(key, payload) != payload:
                raise ValueError("conflicting journal payload")
        return events

    def deliver(self, fault=None, lose_ack=False):
        with closing(sqlite3.connect(self.source)) as connection:
            pending = connection.execute("SELECT key, payload FROM outbox ORDER BY key").fetchall()
        for key, payload in pending:
            if self.model == "journal-outbox":
                existing = self.read_journal().get(key)
                if existing is not None and existing != payload:
                    raise ValueError("conflicting journal payload")
                if existing is None:
                    frame = (json.dumps([key, payload]) + "\n").encode()
                    with self.journal.open("ab", buffering=0) as handle:
                        # Force the journal variant to recover a real partial tail.
                        data = frame[:len(frame) // 2] if fault else frame
                        handle.write(data)
                        os.fsync(handle.fileno())
                        fail(fault)
            else:
                with closing(sqlite3.connect(self.sink)) as connection, connection:
                    self.put(connection, "event", key, payload)
                    fail(fault)
            if not lose_ack:
                with closing(sqlite3.connect(self.source)) as connection, connection:
                    connection.execute("DELETE FROM outbox WHERE key = ?", (key,))

    def keys(self, table):
        with closing(sqlite3.connect(self.source)) as connection:
            return {key for (key,) in connection.execute(f"SELECT key FROM {table}")}

    def events(self):
        if self.model == "journal-outbox":
            return self.read_journal()
        with closing(sqlite3.connect(self.sink)) as connection:
            return dict(connection.execute("SELECT key, payload FROM event"))


class StorageProtocolFixtures(unittest.TestCase):
    @contextmanager
    def model(self, name):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            yield root, CaptureFixture(root, name)

    def test_mixed_policy_is_per_message_and_media_is_optional(self):
        kept = Deletion("prod:1", 4, 0, 1, True, media="missing.bin")
        ignored = Deletion("prod:1", 5, 0, 2, False)
        for model in MODELS:
            with self.subTest(model=model), self.model(model) as (root, store):
                store.replay([kept, ignored])
                store.deliver()
                self.assertFalse((root / kept.media).exists())
                self.assertEqual(store.keys("mutation"), {kept.identity, ignored.identity})
                self.assertEqual(store.events(), {kept.identity: kept.payload})

    def test_duplicate_replay_and_equal_ids_in_distinct_accounts(self):
        first = Deletion("prod:1", 4, 0, 1, True)
        other = Deletion("test:1", 4, 0, 1, True, text="independent")
        for model in MODELS:
            with self.subTest(model=model), self.model(model) as (root, store):
                store.replay([first, other, first])
                store.deliver()
                reopened = CaptureFixture(root, model)
                reopened.replay([other, first])
                reopened.deliver()
                self.assertEqual(reopened.events(), {first.identity: first.payload, other.identity: other.payload})
                self.assertEqual(reopened.keys("outbox"), set())

    def test_lost_ack_reopens_and_keeps_one_event(self):
        deletion = Deletion("prod:1", 4, 0, 1, True)
        for model in MODELS:
            with self.subTest(model=model), self.model(model) as (root, store):
                store.replay([deletion])
                store.deliver(lose_ack=True)
                self.assertEqual(store.events(), {deletion.identity: deletion.payload})
                self.assertEqual(store.keys("outbox"), set() if model == "same-transaction" else {deletion.identity})
                reopened = CaptureFixture(root, model)
                reopened.deliver()
                self.assertEqual(reopened.events(), {deletion.identity: deletion.payload})
                self.assertEqual(reopened.keys("outbox"), set())

    def test_source_interruption_or_full_storage_keeps_mutation_and_intent_together(self):
        deletion = Deletion("prod:1", 4, 0, 1, True)
        for model in MODELS:
            for fault in ("interrupt", "full"):
                with self.subTest(model=model, fault=fault), self.model(model) as (root, store):
                    with self.assertRaises(OSError):
                        store.replay([deletion], fault=fault)
                    reopened = CaptureFixture(root, model)
                    self.assertEqual(reopened.keys("mutation"), set())
                    self.assertEqual(reopened.keys("outbox"), set())
                    self.assertEqual(reopened.events(), {})
                    reopened.replay([deletion])
                    reopened.deliver()
                    self.assertEqual(reopened.events(), {deletion.identity: deletion.payload})

    def test_real_sqlite_full_rolls_back_synthetic_source_transaction(self):
        small = Deletion("prod:1", 4, 0, 1, True)
        oversized = Deletion("prod:1", 4, 0, 2, True, text="x" * (1024 * 1024))
        for model in MODELS:
            with self.subTest(model=model), self.model(model) as (root, store):
                with self.assertRaises(sqlite3.OperationalError) as error:
                    store.replay([small, oversized], fault="sqlite-full")
                self.assertEqual(error.exception.sqlite_errorcode, sqlite3.SQLITE_FULL)
                reopened = CaptureFixture(root, model)
                self.assertEqual(reopened.keys("mutation"), set())
                self.assertEqual(reopened.keys("outbox"), set())
                self.assertEqual(reopened.events(), {})
                reopened.replay([small])
                reopened.deliver()
                self.assertEqual(reopened.events(), {small.identity: small.payload})

    def test_sink_interruption_or_full_storage_preserves_intent_for_retry(self):
        first = Deletion("prod:1", 4, 0, 1, True)
        second = Deletion("prod:1", 4, 0, 2, True)
        for model in ("sqlite-outbox", "journal-outbox"):
            for fault in ("interrupt", "full"):
                with self.subTest(model=model, fault=fault), self.model(model) as (root, store):
                    store.replay([first])
                    store.deliver()
                    store.replay([second])
                    with self.assertRaises(OSError):
                        store.deliver(fault=fault)
                    reopened = CaptureFixture(root, model)
                    self.assertEqual(reopened.events(), {first.identity: first.payload})
                    self.assertEqual(reopened.keys("outbox"), {second.identity})
                    reopened.deliver()
                    self.assertEqual(reopened.events(), {first.identity: first.payload, second.identity: second.payload})
                    self.assertEqual(reopened.keys("outbox"), set())

    def test_conflicting_retry_does_not_overwrite_event(self):
        first = Deletion("prod:1", 4, 0, 1, True)
        conflict = Deletion("prod:1", 4, 0, 1, True, text="changed")
        for model in MODELS:
            with self.subTest(model=model), self.model(model) as (_, store):
                store.replay([first])
                store.deliver()
                with self.assertRaisesRegex(ValueError, "conflicting"):
                    store.replay([conflict])
                    store.deliver()
                self.assertEqual(store.events(), {first.identity: first.payload})
                self.assertEqual(store.keys("outbox"), set() if model == "same-transaction" else {conflict.identity})


if __name__ == "__main__":
    unittest.main()
