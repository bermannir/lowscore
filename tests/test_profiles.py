"""Tests for the saved player data: names, runs and best scores."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from core.profiles import ProfileStore, SavedRun, ScoreEntry, clean_name


def make_run(**changes) -> SavedRun:
    values = dict(
        level=3, wave=2, character="ran", difficulty="medium", hp_ratio=1.0, fury=10.0, shield_charges=3,
        score=100, ally_calls=0, ally_points_mark=0, ally_cost=12000, rally_points_mark=0,
        rally_best_chain=0, rally_earned=False, rally_showcased=True,
    )
    values.update(changes)
    return SavedRun(**values)


def entry(name: str, score: int) -> ScoreEntry:
    return ScoreEntry(name, score, 2, "ran", "medium")


class ProfileStoreTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "profiles.json"
        self.store = ProfileStore(self.path)

    def test_clean_name(self):
        self.assertEqual(clean_name("  דנה   כהן "), "דנה כהן")
        self.assertEqual(clean_name("A\n<b>😀" + "x" * 20), "Ab" + "x" * 10)

    def test_last_name_survives_reload(self):
        self.assertEqual(self.store.last_name, "")
        self.store.set_last_name("דנה")
        self.assertEqual(ProfileStore(self.path).last_name, "דנה")

    def test_run_survives_reload(self):
        run = make_run(hp_ratio=0.4, score=1234)
        self.store.set_run("Dana", run)
        self.assertEqual(ProfileStore(self.path).get_run("dana"), run)

    def test_saved_runs_newest_first_and_clear(self):
        for name in ("A", "B", "A"):
            self.store.set_run(name, make_run())
        self.assertEqual([n for n, _ in self.store.saved_runs()], ["A", "B"])
        self.assertEqual([n for n, _ in ProfileStore(self.path).saved_runs()], ["A", "B"])
        self.store.clear_run("A")
        self.assertIsNone(self.store.get_run("A"))
        self.assertIsNone(ProfileStore(self.path).get_run("A"))

    def test_best_score_only_and_rank(self):
        self.assertEqual(self.store.submit_score(entry("Dana", 500)), 1)
        self.assertEqual(self.store.submit_score(entry("Avi", 500)), 2)
        self.assertEqual(self.store.submit_score(entry("DANA", 100)), 1)
        self.assertEqual(self.store.best_score("dana"), 500)
        self.assertEqual(len(self.store.top()), 2)
        self.assertIsNone(self.store.submit_score(entry("New", 0)))
        self.assertEqual(ProfileStore(self.path).best_score("Dana"), 500)

    def test_table_is_ten_but_rank_counts_everyone(self):
        for i in range(12):
            rank = self.store.submit_score(entry(f"P{i}", 1000 - i))
        self.assertEqual((rank, len(self.store.top())), (12, 10))

    def test_damaged_file_is_kept_as_backup(self):
        self.path.write_text("{broken", encoding="utf-8")
        self.assertEqual(ProfileStore(self.path).saved_runs(), [])
        self.assertEqual(self.path.with_name("profiles.json.bak").read_text(encoding="utf-8"), "{broken")

    def test_wrong_shapes_load_as_empty(self):
        for text in ("[]", "null", '{"runs": 5, "scores": {"a": 1}, "last_name": 7}', '{"runs": [1, null], "scores": [[]]}'):
            with self.subTest(text=text):
                self.path.write_text(text, encoding="utf-8")
                store = ProfileStore(self.path)
                self.assertEqual((store.saved_runs(), store.top(), store.last_name), ([], [], ""))

    def test_bad_records_are_skipped(self):
        self.store.set_run("Good", make_run())
        self.store.set_run("Bad", make_run(level_start={**make_run(wave=0).__dict__}))
        original = self.path.read_text(encoding="utf-8")
        bad_values = (
            ("level", 99), ("level", True), ("character", "nobody"), ("character", []), ("wave", 50),
            ("hp_ratio", "x"), ("hp_ratio", 0), ("fury", float("nan")), ("difficulty", None),
            ("ally_cost", 0), ("rally_earned", "yes"), ("level_start", {"level": 1}),
        )
        for field, value in bad_values:
            with self.subTest(field=field, value=value):
                data = json.loads(original)
                record = next(r for r in data["runs"] if r["name"] == "Bad")
                self.assertIn(field, record["run"])
                record["run"][field] = value
                self.path.write_text(json.dumps(data), encoding="utf-8")
                self.assertEqual([n for n, _ in ProfileStore(self.path).saved_runs()], ["Good"])

    def test_unwritable_location_does_not_raise(self):
        store = ProfileStore(Path(self.tmp.name) / "missing" / "profiles.json")
        store.set_run("Dana", make_run())
        self.assertIsNotNone(store.get_run("Dana"))

    def test_absurd_numbers_are_skipped(self):
        self.store.set_run("Good", make_run())
        self.store.set_run("Bad", make_run())
        original = self.path.read_text(encoding="utf-8")
        for field in ("hp_ratio", "fury", "score"):
            with self.subTest(field=field):
                data = json.loads(original)
                next(r for r in data["runs"] if r["name"] == "Bad")["run"][field] = 10 ** 400
                self.path.write_text(json.dumps(data), encoding="utf-8")
                self.assertEqual([n for n, _ in ProfileStore(self.path).saved_runs()], ["Good"])

    def test_unknown_keys_are_dropped(self):
        run = make_run(level_start=dict(make_run(wave=0).__dict__))
        self.store.set_run("Dana", run)
        data = json.loads(self.path.read_text(encoding="utf-8"))
        data["runs"][0]["run"]["level_start"]["new_field"] = 1
        self.path.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(ProfileStore(self.path).get_run("Dana"), run)

    def test_unreadable_file_is_not_overwritten(self):
        self.store.set_run("Dana", make_run())
        original = self.path.read_bytes()
        with mock.patch.object(Path, "read_bytes", side_effect=PermissionError):
            store = ProfileStore(self.path)
        store.set_last_name("Avi")
        self.assertEqual(self.path.with_name("profiles.json.bak").read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
