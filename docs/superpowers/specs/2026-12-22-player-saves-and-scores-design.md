# Player names, saved games and score table

Status: approved 2026-12-22

## Intent

Several people play on one computer (our reading, not contradicted). Each wants to
enter a name, continue their own run later, and compare scores.

## Goals

- **Name:** "New game" opens a name screen. Up to 12 characters, Hebrew or English,
  prefilled with the last name used. Letter shortcuts (M, -, +) are off while typing.
- **Saving:** automatic at the start of each wave and on level completion, one save per
  player. Resuming starts at the beginning of the saved wave with the hero, difficulty,
  health, fury, shields, score and bonuses.
- **Continue:** a title-menu entry listing players who have a saved game.
- **Overwrite:** a new game asks for confirmation before replacing that player's save.
- **Score table:** top ten with name, score, level, hero and difficulty. Only each
  player's best result is kept. Updated on game over, victory and quitting to the menu.
  The player's rank is shown when the game ends.
- **Retry:** score returns to its value at the start of the level, so dying repeatedly
  cannot inflate it.

## Non-goals

Online or shared table, accounts or passwords, multiple saves per player, saving the
exact position of enemies mid-wave.

## Constraints

- Local file, ignored by git. A missing, damaged or read-only file must never crash the
  game; it behaves as if there were no data.
- All new text exists in English and Hebrew, with right-to-left names drawn correctly.
- No new dependencies. The window is never resized or reopened.

## Approaches

- **Local JSON file (picked):** matches how settings are already stored.
- **SQLite:** more machinery than a handful of players needs.
- **Server:** only needed for a table shared between computers.
- **Resume point:** start of wave (picked; loses at most one wave) over start of level
  (simpler, but loses more progress).

## Left to the builder

File layout, function names, screen styling consistent with existing menus.
