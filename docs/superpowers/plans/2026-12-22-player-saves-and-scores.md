# Player Names, Saved Games and Score Table Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Each player enters a name, can continue their run from the last wave, and competes in a local top-ten table.

**Architecture:** A new `core/profiles.py` owns all saved player data and knows nothing about pygame. `core/game.py` turns the running game into a `SavedRun` and back, and drives four new menu states. `ui/renderer.py` gains three screens built from the existing panel, menu-list and text helpers.

**Tech Stack:** Python 3.13, pygame 2.6.1, stdlib `json` and `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-22-player-saves-and-scores-design.md`

## Global Constraints

- No new dependencies. Tests use `unittest`; run all with `.venv/bin/python -m unittest discover -s tests -v`.
- Names: at most 12 characters, Hebrew or English. One save and one best score per player. Table shows ten rows.
- Data lives in `profiles.json` in the project root, ignored by git. A missing, damaged or read-only file never crashes the game.
- Every new string exists in both `"en"` and `"he"` in `core/i18n.py`.
- Never resize or reopen the window.
- Work on branch `player-saves`. `settings.json` has the user's own uncommitted change: never stage it. Stage files by name.
- Game tests set `SDL_VIDEODRIVER=dummy` and `SDL_AUDIODRIVER=dummy` before importing pygame, pass a store in a temp folder, and patch `Settings.save` so real files are untouched.

## Decisions

- Names differing only in letter case are the same player; the latest spelling is displayed.
- Health is saved as a share of maximum, so it stays valid if the hero changes.
- Quitting loses at most the current wave. **Dying** resets the save to the start of the level, the same place "retry" goes, so quitting after death is not better than retrying.
- Retry restores score and bonuses to the start of the level and keeps the current hero.
- A save at wave 0 resumes through that level's story scene; later waves resume straight into the fight.
- Victory deletes the save. A score of 0 is never recorded. Ties rank the earlier result first.
- Closing the window mid-run records the score too.

## Review Focus

1. A Hebrew name while the game is in English: the line keeps its order and only the name is reversed (Task 2).
2. SPACE that opened the name screen, or typing M, - or =: no stray space, no mute or volume change (Task 4).
3. A damaged `profiles.json`: starts empty and keeps the damaged file as `profiles.json.bak` (Task 1).
4. A save with impossible values (level 99, unknown hero): that save is skipped, other players stay (Task 1).
5. Backing out of a new game at hero select: the existing save survives (Task 4).

---

### Task 1: Profile store

**Files:** Create `core/profiles.py`, `tests/__init__.py`, `tests/test_profiles.py`. Modify `.gitignore` (add `profiles.json*`).

**Interfaces — Produces:**

```python
PROFILES_PATH: Path; MAX_NAME_LENGTH = 12; TABLE_SIZE = 10
def clean_name(text: str) -> str   # keep A-Z a-z 0-9 א-ת space ' - ׳ ״; collapse/strip spaces; cut to 12

@dataclass
class SavedRun:
    level: int; wave: int; character: str; difficulty: str
    hp_ratio: float; fury: float; shield_charges: int; score: int
    ally_calls: int; ally_points_mark: int; ally_cost: int
    rally_points_mark: int; rally_best_chain: int; rally_earned: bool; rally_showcased: bool
    level_start: dict | None = None   # asdict() of the run at wave 0 of this level, its own level_start None

@dataclass
class ScoreEntry:
    name: str; score: int; level: int; character: str; difficulty: str

class ProfileStore:
    def __init__(self, path: Path = PROFILES_PATH) -> None   # loads immediately
    last_name: str                                            # "" when none
    def set_last_name(self, name: str) -> None
    def get_run(self, name: str) -> SavedRun | None
    def set_run(self, name: str, run: SavedRun) -> None
    def clear_run(self, name: str) -> None
    def saved_runs(self) -> list[tuple[str, SavedRun]]        # most recently saved first
    def submit_score(self, entry: ScoreEntry) -> int | None   # player's 1-based rank by best score
    def best_score(self, name: str) -> int                    # 0 when none
    def top(self) -> list[ScoreEntry]                         # at most TABLE_SIZE
```

- [ ] **Step 1: Write failing tests** in `tests/test_profiles.py`. `make_run(**changes)` builds a valid level 3, wave 2 run for `"ran"`, `"medium"`; `entry(name, score)` builds a `ScoreEntry`; each test uses a temp path.

```python
def test_clean_name(self):
    self.assertEqual(clean_name("  דנה   כהן "), "דנה כהן")
    self.assertEqual(clean_name("A\n<b>😀" + "x" * 20), "Ab" + "x" * 10)

def test_run_survives_reload(self):
    run = make_run(hp_ratio=0.4, score=1234)
    self.store.set_run("Dana", run)
    self.assertEqual(ProfileStore(self.path).get_run("dana"), run)

def test_saved_runs_newest_first_and_clear(self):
    for name in ("A", "B", "A"): self.store.set_run(name, make_run())
    self.assertEqual([n for n, _ in self.store.saved_runs()], ["A", "B"])
    self.store.clear_run("A")
    self.assertIsNone(self.store.get_run("A"))

def test_best_score_only_and_rank(self):
    self.assertEqual(self.store.submit_score(entry("Dana", 500)), 1)
    self.assertEqual(self.store.submit_score(entry("Avi", 500)), 2)
    self.assertEqual(self.store.submit_score(entry("DANA", 100)), 1)
    self.assertEqual(self.store.best_score("dana"), 500)
    self.assertEqual(len(self.store.top()), 2)
    self.assertIsNone(self.store.submit_score(entry("New", 0)))

def test_table_is_ten_but_rank_counts_everyone(self):
    for i in range(12): rank = self.store.submit_score(entry(f"P{i}", 1000 - i))
    self.assertEqual((rank, len(self.store.top())), (12, 10))

def test_damaged_file_is_kept_as_backup(self):
    self.path.write_text("{broken", encoding="utf-8")
    self.assertEqual(ProfileStore(self.path).saved_runs(), [])
    self.assertEqual(self.path.with_name("profiles.json.bak").read_text(encoding="utf-8"), "{broken")

def test_bad_records_are_skipped(self):
    # Save Good and Bad, then edit the JSON on disk: set Bad's level to 99; repeat with
    # character "nobody", wave 50, hp_ratio "x", difficulty None.
    self.assertEqual([n for n, _ in ProfileStore(self.path).saved_runs()], ["Good"])

def test_unwritable_location_does_not_raise(self):
    store = ProfileStore(Path(self.tmp.name) / "missing" / "profiles.json")
    store.set_run("Dana", make_run())
    self.assertIsNotNone(store.get_run("Dana"))
```

- [ ] **Step 2:** Run `.venv/bin/python -m unittest tests.test_profiles -v`. Expected: import error for `core.profiles`.
- [ ] **Step 3: Implement.** Write to a sibling temp file then `os.replace`, ignoring `OSError`. Validate on load against `MAX_LEVEL`, `LEVEL_WAVES`, `CHARACTER_HP` and `DIFFICULTIES` from `core.constants`; numbers must be finite, non-negative and not booleans; `hp_ratio` is in (0, 1]; `ally_cost` is above 0. An invalid `level_start` invalidates its run.
- [ ] **Step 4:** Run the same command. Expected: all pass.
- [ ] **Step 5:** Commit these files: `add local player profile store`.

### Task 2: Mixed Hebrew and English text

**Files:** Modify `core/i18n.py` (`visual`), `ui/renderer.py` (`load_fonts`, `_font_for`). Test `tests/test_i18n.py`.

**Interfaces — Produces:** `visual(text)` keeps its signature. Hebrew mode is unchanged; in English mode only Hebrew runs are reversed in place.

- [ ] **Step 1: Write failing tests** (restore the language in `tearDown`).

```python
def test_hebrew_name_in_english_line(self):
    set_language("en")
    self.assertEqual(visual("CONTINUE: דנה כהן · LEVEL 3"), "CONTINUE: ןהכ הנד · LEVEL 3")

def test_hebrew_line_unchanged(self):
    set_language("he")
    self.assertEqual(visual("שלב 3"), "3 בלש")

def test_same_keys_in_both_languages(self):
    self.assertEqual(STRINGS["en"].keys(), STRINGS["he"].keys())
```

- [ ] **Step 2:** Run `.venv/bin/python -m unittest tests.test_i18n -v`. Expected: the first test fails.
- [ ] **Step 3: Implement.** In English mode substitute each run of Hebrew words (joined by spaces, `'`, `-`, `׳`, `״`) with its reverse. In `load_fonts`, also build a Hebrew font for each entry when the language is English, and have `_font_for` return it for text containing Hebrew, because Baskerville, Georgia and Avenir have no Hebrew letters.
- [ ] **Step 4:** Run again. Expected: all pass.
- [ ] **Step 5:** Commit: `draw Hebrew names correctly in English mode`.

### Task 3: Capture, autosave, resume and fair retry

**Files:** Modify `core/game.py`. Test `tests/test_game_saves.py`.

**Interfaces — Consumes:** Task 1. **Produces on `Game`:**

```python
def __init__(self, store: ProfileStore | None = None) -> None   # None means ProfileStore()
store: ProfileStore; player_name: str; run_active: bool
last_result: tuple[int, int, int | None] | None                 # (score, best, rank)
def begin_run(self) -> None              # what confirming a hero does today for a new game, plus run_active = True
def resume_run(self, name: str) -> None
def _capture_run(self, level: int, wave: int) -> SavedRun
def _autosave(self) -> None              # no-op unless run_active and player_name
def _record_score(self) -> None          # submit self.score, set last_result; no-op unless run_active
def _retry_level(self) -> None
```

- [ ] **Step 1: Write failing tests.** Helper `start(name="Dana")` sets `player_name`, calls `begin_run()`, then `start_level(1)`.

```python
def test_wave_start_is_saved_and_resumed(self):
    self.start(); g = self.game
    g.wave = 1; g.advancing = True; g.camera_x = 2 * SCREEN_WIDTH - 1
    g.player.position.x = 3 * SCREEN_WIDTH
    g.player.hp = 50; g.player.fury = 30; g.banked_score = 4000
    g._advance(0.1)
    other = Game(ProfileStore(self.path)); other.resume_run("Dana")
    self.assertEqual((other.state, other.level, other.wave), (GameState.LEVEL, 1, 2))
    self.assertEqual((other.score, other.player.hp, other.player.fury), (4000, 50, 30))
    self.assertEqual(other.camera_x, 2 * SCREEN_WIDTH)
    self.assertTrue(other.camera_x < other.player.position.x < other.camera_x + SCREEN_WIDTH)
    self.assertTrue(other.enemies)
    self.assertIsNotNone(other.rally_timer)      # wave 2 of level 1 is the mid-boss
    other.render()

def test_level_complete_saves_next_level(self):
    # one update() with no enemies, last wave, outro_timer = 0
    run = self.store.get_run("Dana")
    self.assertEqual((run.level, run.wave, run.hp_ratio), (2, 0, 1.0))
    # resuming that save shows the level 2 story

def test_retry_restores_level_start(self):
    self.start(); g = self.game
    g.player.score = 900; g.ally_calls = 1; g.rally_best_chain = 9
    g._retry_level()
    self.assertEqual((g.score, g.ally_calls, g.rally_best_chain), (0, 0, 0))

def test_retry_after_resume_restores_level_start_score(self):
    # save at wave 2 with 4000 points on a level begun with 1000; resume; retry
    self.assertEqual(other.score, 1000)

def test_death_records_score_and_resets_save_to_level_start(self):
    # wave 2, 700 points, player.hp = 0, outro_timer = 0, one update()
    self.assertEqual(self.store.best_score("Dana"), 700)
    self.assertEqual(self.store.get_run("Dana").wave, 0)

def test_victory_records_score_and_clears_save(self):
    self.assertIsNone(self.store.get_run("Dana"))
    self.assertEqual(self.store.top()[0].level, 4)

def test_quit_to_title_records_score_and_keeps_save(self): ...   # best_score 700; get_run not None; run_active False
def test_closing_window_records_score(self): ...                  # post pygame.QUIT, handle_events(); best_score 700
```

- [ ] **Step 2:** Run `.venv/bin/python -m unittest tests.test_game_saves -v`. Expected: failures on the missing `store` argument.
- [ ] **Step 3: Implement.**
  - `start_level` captures the wave 0 run, keeps it as `self.level_start`, then autosaves. `_advance` autosaves right after `_spawn_wave`, before `_on_wave_start`. `_autosave` attaches `level_start`.
  - On level completion save `_capture_run(level + 1, 0)` with full health, zero fury and `SHIELD_CHARGES`.
  - `resume_run` sets hero, difficulty, bonuses and `banked_score`, with a fresh player whose `score` is 0. Wave 0 goes to `start_story(level)`; later waves share setup code with `start_level`, place the camera and hero at `wave * SCREEN_WIDTH`, spawn the wave and call `_on_wave_start()`.
  - `_retry_level` restores `level_start`'s score and bonuses, then calls `start_level`; GAME_OVER confirm calls it.
  - `_record_score` runs on game over, victory, in `_return_home` and on `pygame.QUIT`. `run_active` becomes False on returning home and after victory is recorded.
- [ ] **Step 4:** Run again. Expected: all pass.
- [ ] **Step 5:** Commit: `save runs per wave and make retry restore the level-start score`.

### Task 4: Menus, name entry and score table

**Files:** Modify `core/types.py`, `core/i18n.py`, `core/game.py`, `ui/renderer.py`. Test `tests/test_game_menus.py`.

**Interfaces — Consumes:** Tasks 1–3. **Produces:**

```python
# GameState: NAME_ENTRY, CONFIRM_OVERWRITE, CONTINUE_SELECT, SCORES
# Game
home_options: tuple[str, ...]   # property; "menu_continue" first, only when saves exist, then
                                # "menu_start", "menu_scores", "menu_settings", "menu_quit"
name_text: str; name_prefilled: bool; list_index: int
def _handle_text(self, text: str) -> None       # pygame.TEXTINPUT, only in NAME_ENTRY
# Renderer
def render_list_menu(self, title: str, options: list[str], index: int, hint: str) -> None   # scrolls, 8 visible
def render_name_entry(self, name: str, hint: str) -> None
def render_scores(self, entries: list[ScoreEntry], current: str) -> None                    # highlights current player
# render_message_screen gains note: str = "" drawn below the hint
```

Copy (`en` / `he`):

| key | en | he |
|---|---|---|
| menu_start (changed) | NEW GAME | משחק חדש |
| menu_continue | CONTINUE: {name} · Level {level} · Wave {wave} | המשך: {name} · שלב {level} · גל {wave} |
| continue_title | CONTINUE | המשך משחק |
| continue_row | {name} · Level {level} · Wave {wave} · {score} | {name} · שלב {level} · גל {wave} · {score} |
| menu_scores | SCORE TABLE | טבלת ניקוד |
| name_title | ENTER YOUR NAME | הקלדת שם |
| name_hint | ENTER  confirm     ESC  back | ENTER  אישור     ESC  חזרה |
| list_hint | UP / DOWN  choose     ENTER  select     ESC  back | למעלה / למטה  בחירה     ENTER  אישור     ESC  חזרה |
| overwrite_title | {name} HAS A SAVED GAME | ל-{name} יש משחק שמור |
| overwrite_no | KEEP THE SAVED GAME | לשמור את המשחק הקיים |
| overwrite_yes | START OVER | להתחיל מחדש |
| scores_empty | No scores yet | אין עדיין תוצאות |
| scores_back | ESC  back | ESC  חזרה |
| col_name / col_score / col_level / col_hero / col_difficulty | NAME / SCORE / LEVEL / HERO / DIFFICULTY | שם / ניקוד / שלב / גיבור / קושי |
| result | Score {score}  ·  Best {best}  ·  Rank {rank} | ניקוד {score}  ·  שיא {best}  ·  מקום {rank} |

- [ ] **Step 1: Write failing tests.** `press(key)` calls `_handle_keydown(key)`.

```python
def test_continue_only_with_saves(self): ...    # "menu_continue" absent, then first after store.set_run

def test_name_entry_typing(self):
    self.open_name_entry(last_name="Dana")      # NEW GAME confirmed with SPACE
    g._handle_text(" ");  self.assertEqual(g.name_text, "Dana")   # leftover SPACE ignored
    g._handle_text("נ");  self.assertEqual(g.name_text, "נ")      # typing replaces the prefilled name
    press(pygame.K_BACKSPACE); self.assertEqual(g.name_text, "")
    press(pygame.K_RETURN);    self.assertEqual(g.state, GameState.NAME_ENTRY)   # empty not accepted
    g._handle_text("x" * 20);  self.assertEqual(len(g.name_text), 12)

def test_shortcuts_off_while_typing(self): ...  # M, -, = leave audio.sfx_level and settings unchanged

def test_new_name_goes_to_hero_select(self): ...   # CHARACTER_SELECT; player_name and store.last_name set
def test_existing_save_asks_first(self): ...       # CONFIRM_OVERWRITE, default "overwrite_no"; that returns to NAME_ENTRY
def test_backing_out_keeps_old_save(self): ...     # overwrite_yes, then ESC at hero select: get_run unchanged
def test_continue_one_resumes_two_lists(self): ... # one save: resumes; two: CONTINUE_SELECT, second row resumes that player
def test_escape_from_each_new_screen_returns_home(self): ...

def test_every_new_screen_renders_in_both_languages(self): ...
    # NAME_ENTRY, CONFIRM_OVERWRITE, CONTINUE_SELECT with 12 saves (last selected), SCORES empty and
    # with 10 rows, HOME with 5 options, GAME_OVER with last_result; names "דנה" and "Dana"
```

- [ ] **Step 2:** Run `.venv/bin/python -m unittest tests.test_game_menus -v`. Expected: failures on missing states.
- [ ] **Step 3: Implement.**
  - Handle NAME_ENTRY before the M/-/= shortcuts. Only RETURN and KP_ENTER confirm there. While `name_prefilled`, spaces are ignored and the first other character replaces the name; Backspace edits it. Call `pygame.key.start_text_input()` on entry.
  - The Continue label shows the most recent save. Display waves as `wave + 1`.
  - `render_message_screen` with a menu extends its text band to fit five options above y = 590.
  - Table columns run right to left in Hebrew. Show the `result` note on game over and victory when `last_result` has a rank.
- [ ] **Step 4:** Run `.venv/bin/python -m unittest discover -s tests -v`. Expected: all pass.
- [ ] **Step 5: Look at it.** Save each new screen in both languages as PNG to the scratchpad and inspect for overlap, cut-off text and reversed names. Fix what is wrong.
- [ ] **Step 6:** Commit: `add name entry, continue and score table screens`.
