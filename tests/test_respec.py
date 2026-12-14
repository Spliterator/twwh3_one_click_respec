"""The whole respec, from the click to the refunded points, in the fake campaign of mock_game.lua.

The lord there is like Neferata at rank 24. What is free and what was bought comes from the changelog:
skills granted on reaching a rank, starting skills, innate traits and skills the campaign hands out stay.
"""

import re

import pytest
from wh3 import ROOT, testing

SRC = ROOT / "src" / "script"
MOD = SRC / "campaign" / "mod" / "one_click_respec.lua"
BOUGHT = {
    "dark_pact": 1,
    "battle_1": 3,
    "campaign_2": 2,
    "faction_locked": 1,
    "modded_row": 2,
    "other_lords_spell": 1,
}
FREE = {
    "hellsteed": 1,
    "army_of_renown": 2,
    "unique_1": 1,
    "immortality": 1,
    "creation_skill": 1,
    "innate_bg": 1,
    "hidden_row": 1,
    "modded_top": 1,
}
NOT_YET_UNLOCKED = {"mentor": 0, "zombie_dragon": 0, "unspent": 0}


def start(before="", **settings):
    """A loaded campaign with the skills panel open. `before` is Lua to run before the mod loads."""
    lua = testing.new_lua(ROOT / "tests" / "mock_game.lua")
    lua.execute(before)
    if settings:
        lua.globals().set_mct(lua.table_from(settings))
    testing.run_file(lua, MOD)
    lua.execute("cm.first_tick(); open_panel()")
    return lua


def ask(lua):
    lua.execute("click('one_click_respec_button')")


def respec(lua):
    ask(lua)
    lua.execute("click('button_tick'); run_callbacks()")


def levels(lua):
    return {s["key"]: s["level"] for s in lua.globals()["skills"].values()}


def button(lua):
    return lua.eval("find_button()")


def test_refunds_what_was_bought_and_keeps_what_was_free():
    lua = start()
    respec(lua)
    assert levels(lua) == FREE | NOT_YET_UNLOCKED | dict.fromkeys(BOUGHT, 0)
    assert lua.globals().points == 3 + sum(BOUGHT.values())
    assert lua.globals().cleared, "unconfirmed skill choices are dropped first"
    assert lua.globals().closed_panel == "character_details_panel"


def test_is_free_and_unlimited_by_default():
    lua = start()
    respec(lua)
    lua.execute("set_level('battle_1', 1); open_panel()")
    assert button(lua).state == "active"
    respec(lua)
    assert levels(lua)["battle_1"] == 0
    assert lua.eval("money()") == 5000


def test_charges_the_cost_once_per_character():
    lua = start(cost=1000, once_per_character=True)
    respec(lua)
    assert lua.eval("money()") == 4000
    assert lua.eval("used()") is True

    lua.execute("set_level('battle_1', 2); open_panel()")
    assert button(lua).state == "inactive"
    # The model side checks again: in multiplayer the click of the UI can't be trusted.
    lua.execute("CampaignUI.TriggerCampaignScriptEvent(7, 'one_click_respec:42'); run_callbacks()")
    assert levels(lua)["battle_1"] == 2
    assert lua.eval("money()") == 4000


def test_too_poor_means_no_respec_and_no_debt():
    lua = start(cost=5001)  # the faction has 5000
    assert button(lua).state == "inactive"
    lua.execute("CampaignUI.TriggerCampaignScriptEvent(7, 'one_click_respec:42'); run_callbacks()")
    assert levels(lua)["battle_1"] == 3
    assert lua.eval("money()") == 5000


def test_another_faction_cannot_respec_your_lord():
    lua = start()
    lua.execute("CampaignUI.TriggerCampaignScriptEvent(8, 'one_click_respec:42'); run_callbacks()")
    assert levels(lua)["battle_1"] == 3


def test_cancel_changes_nothing():
    lua = start(cost=1000)
    before = levels(lua)
    ask(lua)
    assert lua.eval("dialog_open()")
    lua.execute("click('button_cancel'); run_callbacks()")
    assert not lua.eval("dialog_open()")
    assert levels(lua) == before
    assert lua.eval("money()") == 5000


def test_button_is_inactive_with_nothing_to_refund():
    lua = start("".join(f"set_level('{key}', 0);" for key in BOUGHT))
    assert button(lua).state == "inactive"


def test_button_sits_left_of_the_vanilla_one():
    b = button(start())
    assert (b.x, b.y) == (500 - 38 - 6, 300)  # vanilla button at 500,300; both are 38 wide


def test_vanilla_reset_button_is_hidden_for_good():
    lua = start()
    assert not lua.eval("shown(vanilla_button)")
    assert lua.eval("shown(undo_button)"), "the button that undoes unconfirmed choices stays"
    lua.execute("vanilla_button:SetVisible(true)")  # its layout can do this at any time
    assert not lua.eval("shown(vanilla_button)")
    lua.execute("open_panel()")
    assert not lua.eval("shown(vanilla_button)")
    assert lua.eval("shown(find_button())")


def test_debug_log_compares_the_points_with_what_was_expected():
    lua = start(debug_log=True)
    respec(lua)
    log = list(lua.globals().mock_log.values())
    assert any("after respec 42: 13 points (expected 13)" in line for line in log)


# Real characters -------------------------------------------------------------


def recorded():
    characters = []
    for line in (ROOT / "tests" / "recorded_skills.txt").read_text(encoding="utf-8").splitlines():
        if not line.startswith("#"):
            subtype, rank, points, *skills = line.split()
            name = f"{subtype} {rank}"
            characters.append(pytest.param(subtype, int(rank), int(points), skills, id=name))
    return characters


def start_recorded(subtype, rank, points, skills):
    lua = testing.new_lua()
    data = testing.run_file(lua, SRC / "one_click_respec" / "skill_data.lua")
    testing.run_file(lua, ROOT / "tests" / "mock_game.lua")
    g = lua.globals()
    g.SKILL_DATA, g.subtype, g.rank, g.points = data, subtype, rank, points
    rows = []
    for skill in skills:
        key, level, indent, innate = re.fullmatch(r"(\S+)=(\d+)\(i(\d+)(,bg)?\)", skill).groups()
        rows.append(
            lua.table_from(dict(key=key, level=int(level), indent=int(indent), bg=bool(innate)))
        )
    g["skills"] = lua.table_from(rows)
    testing.run_file(lua, MOD)
    lua.execute("cm.first_tick(); open_panel()")
    return lua


@pytest.mark.parametrize("subtype, rank, points, skills", recorded())
def test_real_characters_get_back_one_point_per_rank_gained(subtype, rank, points, skills):
    # The game gives one skill point per rank after the first, so that's the right total.
    lua = start_recorded(subtype, rank, points, skills)
    before = levels(lua)
    respec(lua)
    assert lua.globals().points == rank - 1
    mounts_and_renown = "nightmare|hellsteed|zombie_dragon|corpse_cart|army_of_renown"
    unlocks = [key for key in before if re.search(mounts_and_renown, key)]
    assert unlocks
    for key in unlocks:
        assert levels(lua)[key] == before[key], f"{key} comes with a rank, so it stays"


@pytest.mark.parametrize("rank", [10, 17])
def test_a_level_is_not_free_before_the_rank_that_grants_it(rank):
    # recorded_skills.txt: the Red Duke at rank 17 does not have his zombie dragon, and the game's table
    # says 17 for it. (The RPFM schema notes the same: "Counts from 0".) So at rank 17 it isn't free.
    lua = start(f"rank = {rank}; set_level('zombie_dragon', 1)")
    respec(lua)
    assert levels(lua)["zombie_dragon"] == 0


def test_a_level_is_free_from_the_rank_that_grants_it():
    # Table value 17, counted from 0, is rank 18 in the game.
    lua = start("rank = 18; set_level('zombie_dragon', 1)")
    respec(lua)
    assert levels(lua)["zombie_dragon"] == 1


# Other files -----------------------------------------------------------------


def test_generated_skill_data_has_the_skills_that_were_once_lost():
    data = testing.run_file(testing.new_lua(), SRC / "one_click_respec" / "skill_data.lua")
    renown = data.auto["wh3_main_skill_all_army_of_renown_legendary_lord"]
    assert sorted(tuple(row.values()) for row in renown.values()) == [(1, 9), (2, 19), (3, 29)]
    assert data.scripted["wh2_main_skill_all_immortality_lord"]
    assert data.vanilla["wh_main_skill_vmp_lord_battle_dark_pact"]


def test_random_innate_traits_are_protected():
    # wh3_campaign_innate_trait_reset.lua gives vampire lords these. The patch of 2026-12-08 changed the call
    # it uses, and the generator silently stopped finding them.
    data = testing.run_file(testing.new_lua(), SRC / "one_click_respec" / "skill_data.lua")
    assert data.scripted["wh2_main_skill_innate_all_cunning"]
    assert data.scripted["wh3_dlc29_skill_innate_vmp_gravebinder"]


def test_settings_page_offers_the_settings_the_mod_reads_with_the_same_defaults():
    lua = testing.new_lua()
    lua.execute("""
        defaults = {}
        local ignore = { __index = function() return function() end end }
        local mod = setmetatable({}, ignore)
        function mod:add_new_option(key)
            return setmetatable({ set_default_value = function(_, v) defaults[key] = v end }, ignore)
        end
        get_mct = function() return { register_mod = function() return mod end } end
    """)
    testing.run_file(lua, SRC / "mct" / "settings" / "one_click_respec.lua")
    # Free, unlimited and no log by default, says the changelog.
    assert dict(lua.globals().defaults.items()) == {
        "cost": 0,
        "once_per_character": False,
        "debug_log": False,
    }
