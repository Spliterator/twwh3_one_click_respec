# Changelog

Release steps:
1. Run `python -m pytest`; test in-game (see CLAUDE.md) when the PC is free.
   After a game patch that changes skill trees, rerun `tools/gen_skill_data.py` first.
2. Bump `version` in `pyproject.toml`; move the Unreleased notes under `## [X.Y.Z] - YYYY-MM-DD`.
3. `tools/wh3.py deploy` with the game closed (builds `dist/one_click_respec.pack` and copies it to the game's `data` folder).
4. Commit as `<summary> (X.Y.Z)` and tag: `git tag -a vX.Y.Z -m "vX.Y.Z"`.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- MIT license and a README with build and install steps.

## [0.2.1] - 2026-12-14

### Fixed
- A level that comes free with a rank (mounts, Army of Renown) was already treated as free one rank too early.
- Skill data updated for the game patch of 2026-12-08.

## [0.2.0] - 2026-12-13

### Changed
- The game's own "Reset all skill points" button, which wounds the character for 3 turns, is now
  hidden. The button that undoes unconfirmed skill choices is still there.

## [0.1.1] - 2026-12-12

### Added
- The mod's page in the Mod Configuration Tool shows its version ("Current Version").

## [0.1.0] - 2026-12-07

### Added
- A respec button next to the skill points counter in the character skills panel. It refunds every
  skill point a lord or hero has spent, after a confirmation prompt. Unlike the game's own
  "Reset all skill points", the character isn't wounded and it works on lords who can't be replaced.
- Only skill points that were actually spent are refunded. Skills the character gets for free stay
  unlocked: skills the game grants on reaching a rank (mounts, Army of Renown, A Thousand
  Threads...), skills the lord starts with, innate traits, and skills the campaign hands out (immortality, vampire lair mounts).
- Free and unlimited by default. Optional Mod Configuration Tool settings bring back the original
  mod's limits: a gold cost and once per character. There's also a debug log
  (`one_click_respec_log.txt` in the game folder).
- Uses no database tables, so game patches that change table formats shouldn't break it.
