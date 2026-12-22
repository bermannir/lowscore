"""Tests for the name, continue, overwrite and score-table screens."""

import unittest

from tests.helpers import GameTestCase
from tests.test_profiles import entry, make_run

import pygame

from core import i18n
from core.types import GameState
from systems.audio import audio


class MenuTest(GameTestCase):
    def press(self, *keys: int) -> None:
        for key in keys:
            self.game._handle_keydown(key)

    def choose_home(self, option: str, key: int = pygame.K_RETURN) -> None:
        self.game._return_home()
        self.game.home_index = self.game.home_options.index(option)
        self.press(key)

    def enter_name(self, name: str) -> None:
        self.choose_home("menu_start")
        self.game._handle_text(name)
        self.press(pygame.K_RETURN)

    def test_continue_only_with_saves(self):
        self.assertNotIn("menu_continue", self.game.home_options)
        self.store.set_run("Dana", make_run())
        self.assertEqual(self.game.home_options[0], "menu_continue")

    def test_name_entry_typing(self):
        g = self.game
        self.store.set_last_name("Dana")
        self.choose_home("menu_start", pygame.K_SPACE)
        self.assertEqual(g.state, GameState.NAME_ENTRY)
        g._handle_text(" ")  # the SPACE that opened the screen also arrives as text
        self.assertEqual(g.name_text, "Dana")
        g._handle_text("נ")
        self.assertEqual(g.name_text, "נ")
        self.press(pygame.K_BACKSPACE)
        self.assertEqual(g.name_text, "")
        self.press(pygame.K_RETURN)
        self.assertEqual(g.state, GameState.NAME_ENTRY)
        g._handle_text("x" * 20)
        self.assertEqual(g.name_text, "x" * 12)

    def test_name_can_contain_a_space(self):
        self.choose_home("menu_start")
        for letter in "דנה כהן":
            self.game._handle_text(letter)
        self.press(pygame.K_RETURN)
        self.assertEqual(self.game.player_name, "דנה כהן")

    def test_text_events_reach_the_name(self):
        self.choose_home("menu_start")
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.TEXTINPUT, text="ד"))
        self.game.handle_events()
        self.assertEqual(self.game.name_text, "ד")

    def test_backspace_edits_the_suggested_name(self):
        self.store.set_last_name("Dana")
        self.choose_home("menu_start")
        self.press(pygame.K_BACKSPACE)
        self.game._handle_text("i")
        self.assertEqual(self.game.name_text, "Dani")

    def test_shortcuts_off_while_typing(self):
        self.choose_home("menu_start")
        before = (audio.sfx_level, self.game.settings.sfx_level)
        for key in (pygame.K_m, pygame.K_MINUS, pygame.K_EQUALS):
            self.press(key)
            self.assertEqual((audio.sfx_level, self.game.settings.sfx_level), before)
        self.game._handle_keydown(0, pygame.KSCAN_M)
        self.assertEqual((audio.sfx_level, self.game.settings.sfx_level), before)

    def test_new_name_goes_to_hero_select(self):
        self.enter_name("Avi")
        self.assertEqual(self.game.state, GameState.CHARACTER_SELECT)
        self.assertEqual((self.game.player_name, self.store.last_name), ("Avi", "Avi"))
        self.press(pygame.K_RETURN)
        self.assertEqual((self.game.state, self.game.run_active), (GameState.STORY, True))

    def test_existing_save_asks_first(self):
        self.store.set_run("Dana", make_run())
        self.enter_name("dana")
        self.assertEqual(self.game.state, GameState.CONFIRM_OVERWRITE)
        self.press(pygame.K_RETURN)  # the safe answer is the default
        self.assertEqual(self.game.state, GameState.NAME_ENTRY)
        self.press(pygame.K_RETURN, pygame.K_DOWN, pygame.K_RETURN)
        self.assertEqual(self.game.state, GameState.CHARACTER_SELECT)

    def test_backing_out_keeps_old_save(self):
        run = make_run()
        self.store.set_run("Dana", run)
        self.enter_name("Dana")
        self.press(pygame.K_DOWN, pygame.K_RETURN, pygame.K_ESCAPE)
        self.assertEqual(self.game.state, GameState.HOME)
        self.assertEqual(self.store.get_run("Dana"), run)

    def test_continue_with_one_save_resumes_it(self):
        self.store.set_run("Dana", make_run())
        self.choose_home("menu_continue")
        self.assertEqual((self.game.state, self.game.player_name, self.game.wave), (GameState.LEVEL, "Dana", 2))

    def test_continue_with_two_saves_lists_them(self):
        self.store.set_run("Dana", make_run())
        self.store.set_run("Avi", make_run())
        self.choose_home("menu_continue")
        self.assertEqual(self.game.state, GameState.CONTINUE_SELECT)
        self.press(pygame.K_DOWN, pygame.K_RETURN)
        self.assertEqual((self.game.state, self.game.player_name), (GameState.LEVEL, "Dana"))

    def test_score_table_opens_and_closes(self):
        self.choose_home("menu_scores")
        self.assertEqual(self.game.state, GameState.SCORES)
        self.press(pygame.K_RETURN)
        self.assertEqual(self.game.state, GameState.HOME)

    def test_escape_from_each_new_screen_returns_home(self):
        for state in (GameState.NAME_ENTRY, GameState.CONFIRM_OVERWRITE, GameState.CONTINUE_SELECT, GameState.SCORES):
            with self.subTest(state=state):
                self.game.state = state
                self.press(pygame.K_ESCAPE)
                self.assertEqual(self.game.state, GameState.HOME)
                self.assertTrue(self.game.running)

    def test_every_new_screen_renders_in_both_languages(self):
        g = self.game
        for language in i18n.LANGUAGES:
            i18n.set_language(language)
            g.renderer.load_fonts()
            for name in ("דנה", "Dana"):
                with self.subTest(language=language, name=name):
                    g.state = GameState.SCORES
                    g.render()
                    g.player_name = g.name_text = name
                    g.last_result = (1200, 3400, 2)
                    for i in range(12):
                        self.store.set_run(f"{name} {i}", make_run())
                        self.store.submit_score(entry(f"{name} {i}", 1000 + i))
                    g.list_index = 11
                    for state in (
                        GameState.HOME, GameState.NAME_ENTRY, GameState.CONTINUE_SELECT, GameState.SCORES,
                        GameState.GAME_OVER, GameState.FINAL_VICTORY,
                    ):
                        g.state = state
                        g.render()
                    g.list_index = 0
                    g.state = GameState.CONFIRM_OVERWRITE
                    g.render()

    def test_double_space_is_typed_once(self):
        self.choose_home("menu_start")
        for letter in "ab  c":
            self.game._handle_text(letter)
        self.assertEqual(self.game.name_text, "ab c")


if __name__ == "__main__":
    unittest.main()
