"""Tests for saving, continuing and retrying a run."""

import unittest

from tests.helpers import GameTestCase

import pygame

from core.constants import LEVEL_WAVES, SCREEN_WIDTH
from core.types import GameState


class SavedRunTest(GameTestCase):
    def reach_wave(self, wave: int) -> None:
        """Scroll into a wave the way clearing the previous one does."""
        g = self.game
        g.wave = wave - 1
        g.advancing = True
        g.camera_x = wave * SCREEN_WIDTH - 1
        g.player.position.x = (wave + 1) * SCREEN_WIDTH
        g._advance(0.1)

    def die(self) -> None:
        self.game.player.hp = 0
        self.finish_level()

    def finish_level(self) -> None:
        g = self.game
        g.wave = g.wave_count - 1 if g.player.hp > 0 else g.wave
        g.enemies = []
        g.outro_timer = 0.0
        g.update(0.01)

    def test_wave_start_is_saved_and_resumed(self):
        self.start()
        g = self.game
        g.player.hp, g.player.fury, g.player.shield_charges = 50, 30, 2
        g.banked_score, g.player.score = 3000, 1000
        self.reach_wave(2)
        other = self.reopen()
        other.resume_run("Dana")
        self.assertEqual((other.state, other.level, other.wave), (GameState.LEVEL, 1, 2))
        self.assertEqual((other.score, other.player.hp, other.player.fury, other.player.shield_charges), (4000, 50, 30, 2))
        self.assertEqual(other.camera_x, 2 * SCREEN_WIDTH)
        self.assertTrue(other.camera_x < other.player.position.x < other.camera_x + SCREEN_WIDTH)
        self.assertTrue(other.enemies)
        self.assertIsNotNone(other.rally_timer)  # wave 2 of level 1 is the mid-boss
        other.render()

    def test_hero_and_difficulty_are_resumed(self):
        self.game.selected_index, self.game.difficulty_index = 3, 2
        self.start()
        self.reach_wave(1)
        other = self.reopen()
        other.resume_run("Dana")
        self.assertEqual((other.character_name, other.difficulty), (self.game.character_name, "hard"))
        self.assertEqual(other.player.character_name, self.game.character_name)

    def test_resume_drops_the_previous_players_score(self):
        self.start()
        self.reach_wave(1)
        self.start("Avi")
        self.game.player.score = 5000
        self.game._return_home()
        self.game.resume_run("Dana")
        self.assertEqual(self.game.score, 0)

    def test_level_complete_saves_next_level(self):
        self.start()
        self.game.player.hp, self.game.player.score = 20, 700
        self.finish_level()
        self.assertEqual(self.game.state, GameState.LEVEL_COMPLETE)
        run = self.store.get_run("Dana")
        self.assertEqual((run.level, run.wave, run.hp_ratio, run.score), (2, 0, 1.0, 700))
        other = self.reopen()
        other.resume_run("Dana")
        self.assertEqual((other.state, other.story_key), (GameState.STORY, 2))
        other.start_level(2)
        self.assertEqual(other.score, 700)

    def test_retry_restores_level_start(self):
        self.start()
        g = self.game
        g.player.score = 900
        g.ally_calls = 1
        g.rally_best_chain = 9
        g._retry_level()
        self.assertEqual((g.score, g.ally_calls, g.rally_best_chain, g.wave), (0, 0, 0, 0))
        self.assertEqual(g.player.hp, g.player.max_hp)

    def test_retry_after_resume_restores_level_start_score(self):
        self.start()
        self.game.banked_score = 1000
        self.game.start_level(1)
        self.game.player.score = 3000
        self.reach_wave(2)
        other = self.reopen()
        other.resume_run("Dana")
        self.assertEqual(other.score, 4000)
        other._retry_level()
        self.assertEqual(other.score, 1000)

    def test_death_records_score_and_resets_save_to_level_start(self):
        self.start()
        self.reach_wave(2)
        self.game.player.score = 700
        self.die()
        self.assertEqual(self.game.state, GameState.GAME_OVER)
        self.assertEqual(self.store.best_score("Dana"), 700)
        self.assertEqual(self.game.last_result, (700, 700, 1))
        run = self.store.get_run("Dana")
        self.assertEqual((run.wave, run.score, run.hp_ratio), (0, 0, 1.0))

    def test_confirm_on_game_over_retries_without_keeping_points(self):
        self.start()
        self.game.player.score = 700
        self.die()
        self.game._handle_keydown(pygame.K_RETURN)
        self.assertEqual((self.game.state, self.game.score), (GameState.LEVEL, 0))
        self.game.player.score = 50
        self.die()
        self.assertEqual(self.game.last_result, (50, 700, 1))

    def test_victory_records_score_and_clears_save(self):
        self.start()
        self.game.start_level(4)
        self.game.player.score = 900
        self.finish_level()
        self.assertEqual(self.game.state, GameState.FINAL_VICTORY)
        self.assertIsNone(self.store.get_run("Dana"))
        self.assertEqual((self.store.top()[0].level, self.store.top()[0].score), (4, 900))

    def test_quit_to_title_records_score_and_keeps_save(self):
        self.start()
        self.game.player.score = 700
        self.game._return_home()
        self.assertEqual(self.store.best_score("Dana"), 700)
        self.assertIsNotNone(self.store.get_run("Dana"))
        self.assertFalse(self.game.run_active)

    def test_closing_window_records_score(self):
        self.start()
        self.game.player.score = 700
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        self.game.handle_events()
        self.assertEqual(self.store.best_score("Dana"), 700)

    def test_every_wave_of_every_level_can_be_resumed(self):
        self.start()
        for level, waves in LEVEL_WAVES.items():
            self.game.start_level(level)
            for wave in range(1, waves):
                with self.subTest(level=level, wave=wave):
                    self.reach_wave(wave)
                    self.game.resume_run("Dana")
                    self.assertEqual((self.game.level, self.game.wave), (level, wave))

    def test_hero_changed_after_a_level_is_saved(self):
        self.start()
        self.finish_level()
        for key in (pygame.K_c, pygame.K_RIGHT, pygame.K_RETURN):
            self.game._handle_keydown(key)
        self.assertEqual(self.game.state, GameState.STORY)
        run = self.store.get_run("Dana")
        self.assertEqual((run.character, run.level), (self.game.character_name, 2))

    def test_quitting_while_falling_still_costs_the_level(self):
        self.start()
        self.reach_wave(2)
        self.game.player.hp = 0
        self.game.update(0.01)
        self.assertEqual(self.game.state, GameState.LEVEL)  # the fall is still playing
        self.game._return_home()
        self.assertEqual(self.store.get_run("Dana").wave, 0)

    def test_save_after_death_keeps_the_current_hero(self):
        self.start()
        self.reach_wave(2)
        self.game.selected_index = 4
        self.die()
        self.assertEqual(self.store.get_run("Dana").character, self.game.character_name)


if __name__ == "__main__":
    unittest.main()
