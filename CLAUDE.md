# One Click Respec (Total War: Warhammer III mod)

Recreation of DrunkFlamingo's abandoned "One Button Respec" (Workshop 2789896451, crashes since the
Nov 2026 patch). Written from scratch: the original repo has no license, so don't copy code from it.

## Layout
- `src/` is the pack contents. `script/campaign/mod/one_click_respec.lua` is the mod;
  `script/mct/settings/one_click_respec.lua` is the MCT page (groovy_mct). Keep the option keys in step
  with `DEFAULTS` in the mod script.
- `tools/wh3.py deploy` builds `dist/one_click_respec.pack` (stamps `@VERSION@` from pyproject.toml) and
  copies it plus `assets/one_click_respec.png` to `H:\SteamLibrary\steamapps\common\Total War WARHAMMER III\data`.
  `--build-only` skips the copy. It never edits launcher settings; the user enables the mod there.
- `python -m pytest` runs the script under LuaJIT (lupa) against a mocked game, and against skill lists
  recorded in-game (`tests/recorded_skills.txt`). Run it after changes.
- `tools/wh3.py list` and `extract` look inside game packs, for reading
  vanilla scripts and UI layouts (`data_script.pack`/`data.pack` for Lua, `ui3.pack` for twui.xml).
- `tools/wh3.py` runs the tools all WH3 mods share, in `../twwh3_tools`.
- Python: 3.13, packages (zstandard, lupa, pillow, pytest).

## How it works / findings (game build of 2026-11-03)
- Vanilla now has its own "Reset all skill points" button (`reset_buttons_holder > button_stats_reset_all`,
  CCO `ResetAllSkills`), which wounds the character for 3 turns and is blocked for irreplaceable lords.
  The script call `cm:force_reset_skills(char_str)` is a separate engine function.
- That vanilla button is hidden by `Adopt`ing it into an invisible `script_dummy`: its layout has a
  `ContextVisibilitySetter` (`IsGovernor == false`) that can undo `SetVisible(false)`. Leave its
  sibling `button_stats_reset` (undo unconfirmed choices) alone.
- The engine's `force_reset_skills` wipes rank auto-unlocks (mounts, Army of Renown...) and never
  re-grants them; skill commands are also queued, so `has_skill` right after still sees old state.
  v0.1.0's first build used it and broke free unlocks (and inflated points). Don't go back to it.
- Now: snapshot `CcoCampaignCharacter.SkillList` (Key/Level/Indent/IsBackgroundSkill), compute free
  levels per skill from `src/script/one_click_respec/skill_data.lua`, remove only purchased levels with
  `cm:remove_skill_point(char, key, true)` (3rd arg assumed = refund; vanilla passes false for the free
  background skill). Verified in-game 2026-12-07: Neferata 0 -> 19 points, expected 19, mounts and
  Army of Renown kept.
- Free = `character_skills_to_level_reached_criterias` (engine upgrades the skill to level Y on reaching
  rank X: mounts, Army of Renown, A Thousand Threads...) + `character_skill_nodes.points_on_creation` of
  the character's own subtype node sets. NOT `character_skill_level_details.unlocked_at_rank`: that is
  only the minimum rank to buy a level (Deathly Vigour, Court of the Veiled Queen, Queen Bee, Mentor
  are bought). Check: Neferata rank 24 has exactly 23 bought levels = 23 points.
  Never touched: background skills, indent >= 7, skills vanilla campaign scripts grant (`scripted`),
  and modded (non-vanilla) skills on indent 0.
- `tools/gen_skill_data.py` regenerates skill_data.lua from db.pack + vanilla scripts using the RPFM
  schema (`reference/schema_wh3.ron`, auto-downloaded). The shared tools decode the db tables.
  Rerun it after patches. Karak Eight Peaks' script is excluded (it grants normal purchasable skills).
- Don't re-add "missing" skills: `cm:add_skill(..., true, true)` on Queen Bee/Grave Ward silently did
  nothing (they were never free anyway).
- Confirmation uses the vanilla `ui/common ui/dialogue_box` pattern; the action goes through
  `CampaignUI.TriggerCampaignScriptEvent` -> `UITrigger` (MP safe). The used flag is a saved value
  `one_click_respec_used_<cqi>`.

## In-game status
Verified 2026-12-07 on Neferata (rank 24): 23 points refunded, expected 23, mounts / A Thousand Threads /
Army of Renown / Blood Harvest kept. Not yet tried: a modded lord, heroes, multiplayer. The debug log
(MCT "Debug log" -> `one_click_respec_log.txt`) prints refunded vs expected points.

v0.2.0 (vanilla reset button hidden): user confirmed working in-game 2026-12-13.
