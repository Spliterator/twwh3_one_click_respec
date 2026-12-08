# Changelog

Release steps:
1. Run `tools/mock_test.py`; test in-game (see CLAUDE.md) when the PC is free.
   After a game patch that changes skill trees, rerun `tools/gen_skill_data.py` first.
2. Bump `version` in `pyproject.toml`; move the Unreleased notes under `## [X.Y.Z] - YYYY-MM-DD`.
3. `tools/deploy.py` (builds `dist/one_click_respec.pack` and copies it to the game's `data` folder).
4. Commit as `<summary> (X.Y.Z)` and tag: `git tag -a vX.Y.Z -m "vX.Y.Z"`.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- A respec button next to the skill points counter in the character skills panel. It refunds every
  skill point a lord or hero has spent, after a confirmation prompt. Unlike the game's own
  "Reset all skill points", the character isn't wounded and it works on lords who can't be replaced.
- Only skill points that were actually spent are refunded. Skills the character gets for free stay
  unlocked: rank auto-unlocks (mounts, Army of Renown, lord uniques, Mentor), points given on
  creation, innate traits, and skills the campaign hands out (immortality, vampire lair mounts).
- Respeccing also restores free rank unlocks the character is missing, so lords hit by the first
  test build get their mounts and Army of Renown levels back.
- Free and unlimited by default. Optional Mod Configuration Tool settings bring back the original
  mod's limits: a gold cost and once per character. There's also a debug log
  (`one_click_respec_log.txt` in the game folder).
- Uses no database tables, so game patches that change table formats shouldn't break it.
