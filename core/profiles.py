"""
Module: profiles
Purpose: Saved player data on this computer: names, one run in progress per player, and best scores.
Dependencies: lowscore.core.constants
Used by: core.game (saving, continuing, score table) and ui.renderer (table rows).
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from core.constants import CHARACTER_HP, DIFFICULTIES, LEVEL_WAVES, MAX_LEVEL
from core.paths import DATA_DIR

PROFILES_PATH = DATA_DIR / "profiles.json"
MAX_NAME_LENGTH = 12
TABLE_SIZE = 10
MAX_NUMBER = 10 ** 12  # anything bigger in a file is damage, not a score

_NOT_ALLOWED = re.compile(r"[^A-Za-z0-9א-ת '\-׳״]")


def clean_name(text: str) -> str:
    """A displayable player name: Hebrew/English letters and digits, single spaces, at most 12 characters."""
    return " ".join(_NOT_ALLOWED.sub("", text).split())[:MAX_NAME_LENGTH].rstrip()


@dataclass
class SavedRun:
    """
    Everything needed to continue a run from the start of a wave.

    hp_ratio is the share of full health (0..1]; level_start holds the same data
    (as a dict) for the start of this level, which is where a retry goes back to.
    """

    level: int
    wave: int
    character: str
    difficulty: str
    hp_ratio: float
    fury: float
    shield_charges: int
    score: int
    ally_calls: int
    ally_points_mark: int
    ally_cost: int
    rally_points_mark: int
    rally_best_chain: int
    rally_earned: bool
    rally_showcased: bool
    level_start: dict | None = None


@dataclass
class ScoreEntry:
    """One row of the score table: a player's best result."""

    name: str
    score: int
    level: int
    character: str
    difficulty: str


class ProfileStore:
    """
    Player data kept in memory and written to disk on every change.

    Names that differ only in letter case are the same player. A missing or damaged
    file loads as empty, and a file that can't be written is silently skipped.
    """

    def __init__(self, path: Path = PROFILES_PATH) -> None:
        self.path = path
        self.last_name = ""
        self._writable = True
        self._runs: list[tuple[str, SavedRun]] = []  # most recently saved first
        self._scores: list[ScoreEntry] = []  # best first; ties keep the earlier result first
        self._load()

    def set_last_name(self, name: str) -> None:
        """Remember the name to suggest next time."""
        self.last_name = name
        self._write()

    def get_run(self, name: str) -> SavedRun | None:
        """The player's saved run, if any."""
        return next((run for saved, run in self._runs if _same(saved, name)), None)

    def set_run(self, name: str, run: SavedRun) -> None:
        """Save a run, replacing the player's previous one."""
        self._runs = [(name, run)] + [item for item in self._runs if not _same(item[0], name)]
        self._write()

    def clear_run(self, name: str) -> None:
        """Delete the player's saved run."""
        self._runs = [item for item in self._runs if not _same(item[0], name)]
        self._write()

    def saved_runs(self) -> list[tuple[str, SavedRun]]:
        """(name, run) for every saved run, most recently saved first."""
        return list(self._runs)

    def submit_score(self, entry: ScoreEntry) -> int | None:
        """Record a result if it's the player's best; returns their rank among all players (None if unranked)."""
        if entry.score > self.best_score(entry.name):
            self._add_score(entry)
            self._write()
        return next((i for i, saved in enumerate(self._scores, 1) if _same(saved.name, entry.name)), None)

    def best_score(self, name: str) -> int:
        """The player's best score, 0 if they have none."""
        return next((saved.score for saved in self._scores if _same(saved.name, name)), 0)

    def top(self) -> list[ScoreEntry]:
        """The rows of the score table."""
        return self._scores[:TABLE_SIZE]

    def _add_score(self, entry: ScoreEntry) -> None:
        others = [saved for saved in self._scores if not _same(saved.name, entry.name)]
        self._scores = sorted([*others, entry], key=lambda saved: -saved.score)

    def _load(self) -> None:
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            return
        except OSError:  # it exists but can't be read: move it aside so saving doesn't destroy it
            try:
                os.replace(self.path, self.path.with_name(self.path.name + ".bak"))
            except OSError:
                self._writable = False
            return
        try:
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("not an object")
        except (ValueError, RecursionError):
            try:  # keep what was there: the next save would overwrite it
                self.path.with_name(self.path.name + ".bak").write_bytes(raw)
            except OSError:
                pass
            return
        self.last_name = _valid_name(data.get("last_name")) or ""
        for record in _records(data.get("runs")):
            name, run = _valid_name(record.get("name")), _parse_run(record.get("run"))
            if name and run and self.get_run(name) is None:
                self._runs.append((name, run))
        for record in _records(data.get("scores")):
            entry = _parse_score(record)
            if entry and entry.score > self.best_score(entry.name):
                self._add_score(entry)

    def _write(self) -> None:
        if not self._writable:
            return
        data = {
            "last_name": self.last_name,
            "runs": [{"name": name, "run": asdict(run)} for name, run in self._runs],
            "scores": [asdict(entry) for entry in self._scores],
        }
        temporary = self.path.with_name(self.path.name + ".tmp")
        try:  # write aside, then swap in, so a crash can't leave half a file
            temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(temporary, self.path)
        except OSError:
            pass


def _same(a: str, b: str) -> bool:
    return a.casefold() == b.casefold()


def _records(value: object) -> list[dict]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _valid_name(value: object) -> str | None:
    return (clean_name(value) or None) if isinstance(value, str) else None


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= MAX_NUMBER


def _is_count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= MAX_NUMBER


def _is_choice(value: object, choices) -> bool:
    return isinstance(value, str) and value in choices


def _parse_run(data: object) -> SavedRun | None:
    """A SavedRun from saved data, or None if anything in it is missing or impossible."""
    if not isinstance(data, dict):
        return None
    try:
        run = SavedRun(**{field.name: data[field.name] for field in fields(SavedRun)})
    except KeyError:
        return None
    if run.level_start is not None:
        start = _parse_run(run.level_start)
        if start is None:
            return None
        run.level_start = asdict(start)
    counts = (
        run.level, run.wave, run.shield_charges, run.score, run.ally_calls, run.ally_points_mark,
        run.ally_cost, run.rally_points_mark, run.rally_best_chain,
    )
    valid = (
        all(_is_count(value) for value in counts)
        and 1 <= run.level <= MAX_LEVEL
        and run.wave < LEVEL_WAVES.get(run.level, 3)
        and _is_choice(run.character, CHARACTER_HP)
        and _is_choice(run.difficulty, DIFFICULTIES)
        and _is_number(run.hp_ratio) and 0 < run.hp_ratio <= 1
        and _is_number(run.fury)
        and run.ally_cost > 0
        and isinstance(run.rally_earned, bool)
        and isinstance(run.rally_showcased, bool)
    )
    return run if valid else None


def _parse_score(data: dict) -> ScoreEntry | None:
    """A ScoreEntry from saved data, or None if it isn't valid."""
    name = _valid_name(data.get("name"))
    score, level = data.get("score"), data.get("level")
    character, difficulty = data.get("character"), data.get("difficulty")
    if not (name and _is_count(score) and _is_count(level) and 1 <= level <= MAX_LEVEL):
        return None
    if not (_is_choice(character, CHARACTER_HP) and _is_choice(difficulty, DIFFICULTIES)):
        return None
    return ScoreEntry(name, score, level, character, difficulty)
