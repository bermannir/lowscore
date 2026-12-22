"""Shared set-up for tests that run the real game without a window, sound, or the player's own files."""

import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from core import i18n
from core.game import Game
from core.profiles import ProfileStore
from core.settings import Settings


class GameTestCase(unittest.TestCase):
    """Gives each test a Game whose player data lives in a temporary folder."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "profiles.json"
        for patch in (mock.patch.object(Settings, "save"), mock.patch.object(Settings, "load", return_value=Settings())):
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(i18n.set_language, i18n.get_language())
        self.store = ProfileStore(self.path)
        self.game = Game(self.store)

    def reopen(self) -> Game:
        """The game as it would be after closing and starting it again."""
        return Game(ProfileStore(self.path))

    def start(self, name: str = "Dana") -> None:
        """Begin a new run and enter the first fight."""
        self.game.player_name = name
        self.game.begin_run()
        self.game.start_level(1)
