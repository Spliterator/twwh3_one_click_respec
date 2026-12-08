# One Click Respec (Total War: Warhammer III mod)

Recreation of DrunkFlamingo's abandoned "One Button Respec" (Workshop 2789896451, crashes since the
Nov 2026 patch). Written from scratch: the original repo has no license, so don't copy code from it.

## Layout
- `src/` is the pack contents. `script/campaign/mod/one_click_respec.lua` is the mod;
  `script/mct/settings/one_click_respec.lua` is the MCT page (groovy_mct). Keep the option keys in step
  with `DEFAULTS` in the mod script.
- `tools/deploy.py` builds `dist/one_click_respec.pack` (stamps `@VERSION@` from pyproject.toml) and
  copies it plus `assets/one_click_respec.png` to `H:\SteamLibrary\steamapps\common\Total War WARHAMMER III\data`.
  `--build-only` skips the copy. It never edits launcher settings; the user enables the mod there.
- `tools/mock_test.py` runs the script under LuaJIT (lupa) against a mocked game. Run it after changes.
- `tools/packls.py` lists and extracts game packs (handles zstd-compressed entries), for reading
  vanilla scripts and UI layouts (`data_script.pack`/`data.pack` for Lua, `ui3.pack` for twui.xml).
- Python: 3.13, packages (zstandard, lupa, pillow).

## How it works / findings (game build of 2026-11-03)
- Vanilla now has its own "Reset all skill points" button (`reset_buttons_holder > button_stats_reset_all`,
  CCO `ResetAllSkills`), which wounds the character for 3 turns and is blocked for irreplaceable lords.
  The script call `cm:force_reset_skills(char_str)` is a separate engine function.
- The mod snapshots `CcoCampaignCharacter.SkillList` (Key/Level/Indent/IsBackgroundSkill), calls
  `force_reset_skills`, then re-adds lost protected skills (indent 0, indent 7+, background) with
  `cm:add_skill(char, key, true, true)`.
- Confirmation uses the vanilla `ui/common ui/dialogue_box` pattern; the action goes through
  `CampaignUI.TriggerCampaignScriptEvent` -> `UITrigger` (MP safe). The used flag is a saved value
  `one_click_respec_used_<cqi>`.
- `cm:remove_skill_point` now takes a 3rd argument (vanilla passes `false`); not used here.

## Not yet verified in-game
Needs a live test (only when the user says the PC is free; recipe in the camera presets project's
memory note): button placement, that `force_reset_skills` doesn't wound, whether it strips top-row/
background skills (log shows "restoring protected skill"), that the restored skills don't cost points,
and the treasury deduction. Turn on Debug log in MCT and read `one_click_respec_log.txt`.
