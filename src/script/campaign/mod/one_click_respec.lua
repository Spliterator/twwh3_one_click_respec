-- One Click Respec (campaign)
--
-- Adds a button next to the skill points counter in the character details panel. Clicking it
-- (and confirming) refunds every skill point the character has spent. Unlike the game's own
-- "Reset all skill points" button, the character is NOT wounded and it works on any lord or hero.
-- A cost and a once-per-character limit can be switched on in MCT.
--
-- How the reset works:
--   1. Read the character's skill tree from the UI context (CcoCampaignCharacter.SkillList).
--   2. Work out, per skill, how many levels the character got for free (script/one_click_respec/
--      skill_data.lua, generated from the game's db): levels that auto-unlock at a rank (mounts,
--      Army of Renown, lord uniques...), points given on creation, background (innate) skills,
--      skills vanilla scripts hand out (immortality, lair mounts...) and hidden rows (indent 7+).
--   3. Remove only the purchased levels with cm:remove_skill_point(char, skill, true), which
--      refunds the point. Free levels are never touched, so they stay unlocked.
--   4. Re-add any rank auto-unlock the character should have but is missing (for example one
--      lost to an older version of this mod) with cm:add_skill(..., ignore requirements and points).
--   Skills from mods that aren't in the vanilla data are refunded too, except on the top row
--   (indent 0), which modded lords use for their free skills.
--
-- The click goes through CampaignUI.TriggerCampaignScriptEvent -> UITrigger so the model
-- changes happen in a synchronised event (multiplayer safe), like vanilla's ritual dialogues.
-- No database tables are used, so game patches that change table formats can't break it.

local MOD_KEY = "one_click_respec"
local VERSION = "@VERSION@"
local LOG_PATH = "one_click_respec_log.txt"
local BUTTON_ID = "one_click_respec_button"
local DIALOG_ID = "one_click_respec_confirm"
local TRIGGER_PREFIX = "one_click_respec:"
local USED_PREFIX = "one_click_respec_used_"
local ICON = "ui/skins/default/icon_swap.png"

local DEFAULTS = {
    cost = 0,
    once_per_character = false,
    debug_log = false,
}

---------------------------------------------------------------------------
-- settings / logging
---------------------------------------------------------------------------

local function read_setting(key)
    if get_mct then
        local ok, val = pcall(function()
            local mod = get_mct():get_mod_by_key(MOD_KEY)
            local opt = mod and mod:get_option_by_key(key)
            return opt and opt:get_finalized_setting()
        end)
        if ok and val ~= nil then
            return val
        end
    end
    return DEFAULTS[key]
end

local function log(fmt, ...)
    local ok, msg = pcall(string.format, fmt, ...)
    if not ok then
        msg = tostring(fmt)
    end
    out("[one_click_respec] " .. msg)
    if not read_setting("debug_log") then
        return
    end
    local f = io.open(LOG_PATH, "a")
    if f then
        f:write(os.date("%Y-%m-%d %H:%M:%S "), msg, "\n")
        f:close()
    end
end

-- Public hook for submods: one_click_respec.cost_override(character) may return a number to use
-- instead of the MCT cost, and one_click_respec.unlimited_override(character) may return true to
-- ignore the once-per-character limit.
one_click_respec = one_click_respec or {}

local function respec_cost(character)
    local cost = read_setting("cost")
    if one_click_respec.cost_override then
        local ok, v = pcall(one_click_respec.cost_override, character)
        if ok and type(v) == "number" then
            cost = v
        end
    end
    cost = math.floor(tonumber(cost) or 0)
    return cost < 0 and 0 or cost
end

local function is_limited(character)
    if one_click_respec.unlimited_override then
        local ok, v = pcall(one_click_respec.unlimited_override, character)
        if ok and v == true then
            return false
        end
    end
    return read_setting("once_per_character") == true
end

local function used_key(character)
    return USED_PREFIX .. tostring(character:command_queue_index())
end

local function was_used(character)
    return cm:get_saved_value(used_key(character)) == true
end

---------------------------------------------------------------------------
-- skills
---------------------------------------------------------------------------

local function load_skill_data()
    local errs = {}
    for _, path in ipairs({
        "script/one_click_respec/skill_data",
        "script.one_click_respec.skill_data",
        "one_click_respec/skill_data",
    }) do
        local ok, res = pcall(require, path)
        if ok and type(res) == "table" then
            return res
        end
        table.insert(errs, path .. ": " .. tostring(res))
    end
    out("[one_click_respec] could not load skill data, only modded-lord rules apply: " .. table.concat(errs, " | "))
    return nil
end

local skill_data = load_skill_data()
    or { auto = {}, creation = {}, vanilla = {}, scripted = {}, missing = true }

-- An auto-unlock row may be limited to a faction, subculture or campaign ("" = any).
local function row_applies(row, character)
    local faction = character:faction()
    return (row[3] == "" or row[3] == faction:name())
        and (row[4] == "" or row[4] == faction:subculture())
        and (row[5] == "" or row[5] == cm:get_campaign_name())
end

-- Number of distinct levels of this skill the character auto-unlocks by its current rank.
local function auto_levels(character, key)
    local rows = skill_data.auto[key]
    if not rows then
        return 0
    end
    local rank, levels, n = character:rank(), {}, 0
    for _, row in ipairs(rows) do
        if row[2] <= rank and not levels[row[1]] and row_applies(row, character) then
            levels[row[1]] = true
            n = n + 1
        end
    end
    return n
end

-- How many levels of skill s are free for this character, or nil if the mod must not touch it.
local function free_levels(character, s)
    if s.background or s.indent >= 7 or skill_data.scripted[s.key] then
        return nil
    end
    if not skill_data.vanilla[s.key] and not skill_data.auto[s.key] and s.indent <= 0 then
        return nil -- modded top-row skill: modded lords put their free skills there
    end
    return auto_levels(character, s.key) + (skill_data.creation[s.key] or 0)
end

-- Returns a list of { key, level, indent, background } for every skill in the character's tree,
-- or nil if the UI context isn't available.
local function skill_snapshot(character)
    local ok, result = pcall(function()
        local ctx = cco("CcoCampaignCharacter", character:command_queue_index())
        if not ctx then
            return nil
        end
        local list = {}
        local n = ctx:Call("SkillList.Size") or 0
        for i = 0, n - 1 do
            local at = "SkillList.At(" .. i .. ")"
            table.insert(list, {
                key = ctx:Call(at .. ".Key"),
                level = tonumber(ctx:Call(at .. ".Level")) or 0,
                indent = tonumber(ctx:Call(at .. ".Indent")) or 0,
                background = ctx:Call(at .. ".IsBackgroundSkill") == true,
            })
        end
        return list
    end)
    if not ok then
        log("skill snapshot failed: %s", tostring(result))
        return nil
    end
    return result
end

local function skill_points(character)
    local ok, v = pcall(function()
        return cco("CcoCampaignCharacter", character:command_queue_index()):Call("SkillPointsAvailable")
    end)
    return ok and tonumber(v) or nil
end

-- What a respec would do: { remove = {{key, n}, ...}, add = {{key, n}, ...}, refund = total }.
-- Removal runs from the end of the list backwards, so later tiers go before their parents.
local function plan_respec(character, snapshot)
    local plan = { remove = {}, add = {}, refund = 0 }
    for i = #snapshot, 1, -1 do
        local s = snapshot[i]
        local free = free_levels(character, s)
        if free then
            if s.level > free then
                table.insert(plan.remove, { key = s.key, n = s.level - free })
                plan.refund = plan.refund + s.level - free
            else
                local missing = auto_levels(character, s.key) - s.level
                if missing > 0 then
                    table.insert(plan.add, { key = s.key, n = missing })
                end
            end
        end
    end
    return plan
end

local function describe(snapshot)
    local parts = {}
    for _, s in ipairs(snapshot) do
        if s.level > 0 then
            table.insert(
                parts,
                string.format("%s=%d(i%d%s)", tostring(s.key), s.level, s.indent, s.background and ",bg" or "")
            )
        end
    end
    return table.concat(parts, " ")
end

local function respec_character(character, snapshot)
    local char_str = cm:char_lookup_str(character)
    local plan = plan_respec(character, snapshot)
    local points_before = skill_points(character)
    log(
        "respec %s (%s, rank %d, %s points): refunding %d. Skills: %s",
        tostring(character:command_queue_index()),
        character:character_subtype_key(),
        character:rank(),
        tostring(points_before),
        plan.refund,
        describe(snapshot)
    )

    for _, r in ipairs(plan.remove) do
        log("  remove %s x%d", r.key, r.n)
        for _ = 1, r.n do
            cm:remove_skill_point(char_str, r.key, true)
        end
    end
    for _, a in ipairs(plan.add) do
        log("  re-unlock %s x%d (auto-unlock the character was missing)", a.key, a.n)
        for _ = 1, a.n do
            cm:add_skill(char_str, a.key, true, true)
        end
    end

    -- Skill changes are queued commands; check the result once they've gone through.
    if read_setting("debug_log") then
        local cqi = character:command_queue_index()
        cm:callback(function()
            local c = cm:get_character_by_cqi(cqi)
            if c and not c:is_null_interface() then
                local after = skill_points(c)
                log(
                    "after respec %s: %s points (expected %s). Skills: %s",
                    tostring(cqi),
                    tostring(after),
                    points_before and tostring(points_before + plan.refund) or "?",
                    describe(skill_snapshot(c) or {})
                )
            end
        end, 1)
    end
end

---------------------------------------------------------------------------
-- UI
---------------------------------------------------------------------------

local function panel_character()
    local parent = find_uicomponent(core:get_ui_root(), "character_details_panel", "character_context_parent")
    if not parent then
        return nil
    end
    local cqi = tonumber(parent:GetContextObjectId("CcoCampaignCharacter"))
    if not cqi then
        return nil
    end
    local character = cm:get_character_by_cqi(cqi)
    if not character or character:is_null_interface() then
        return nil
    end
    return character
end

local function get_or_create_button()
    local holder = find_uicomponent(
        core:get_ui_root(),
        "character_details_panel",
        "character_context_parent",
        "skill_pts_holder",
        "skill_pts"
    )
    if not holder then
        log("button parent skill_pts not found")
        return nil
    end
    local button = find_uicomponent(holder, BUTTON_ID)
    if button then
        return button
    end
    button = UIComponent(holder:CreateComponent(BUTTON_ID, "ui/templates/round_small_button"))
    button:SetImagePath(ICON)

    -- Sit just left of the vanilla "reset all" button (or of the reset holder if it's hidden).
    local anchor = find_uicomponent(holder, "reset_buttons_holder", "button_stats_reset_all")
        or find_uicomponent(holder, "reset_buttons_holder")
    if anchor then
        local ax, ay = anchor:Position()
        local _, ah = anchor:Dimensions()
        local bw, bh = button:Dimensions()
        button:MoveTo(ax - bw - 6, ay + math.floor((ah - bh) / 2))
    end
    log("created respec button")
    return button
end

local function state_and_tooltip(character)
    local tt = "[[col:yellow]]One Click Respec[[/col]]\nRefund all spent skill points. The character is not wounded."
    local snapshot = skill_snapshot(character)
    local cost = respec_cost(character)
    local limited = is_limited(character)
    if cost > 0 then
        tt = tt .. "\nCost: " .. cost .. " [[img:icon_money]][[/img]]"
    end
    if limited then
        tt = tt .. "\nCan be used once per character."
    end

    if limited and was_used(character) then
        return "inactive", tt .. "\n\n[[col:red]]Already used on this character.[[/col]]"
    end
    if not snapshot then
        return "inactive", tt .. "\n\n[[col:red]]Couldn't read this character's skills. Close and reopen the panel.[[/col]]"
    end
    local plan = plan_respec(character, snapshot)
    if plan.refund == 0 and #plan.add == 0 then
        return "inactive", tt .. "\n\n[[col:red]]No skill points to refund.[[/col]]"
    end
    if plan.refund > 0 then
        tt = tt .. "\n\nRefunds " .. plan.refund .. " skill point" .. (plan.refund == 1 and "" or "s") .. "."
    end
    if #plan.add > 0 then
        tt = tt
            .. "\nAlso restores "
            .. #plan.add
            .. " skill"
            .. (#plan.add == 1 and "" or "s")
            .. " this character should have unlocked for free by its rank."
    end
    if cost > 0 and character:faction():treasury() < cost then
        return "inactive", tt .. "\n\n[[col:red]]Not enough money.[[/col]]"
    end
    return "active", tt
end

local function refresh_button()
    local button = get_or_create_button()
    if not button then
        return
    end
    local character = panel_character()
    if not character then
        button:SetVisible(false)
        return
    end
    local is_local = character:faction():name() == cm:get_local_faction_name(true)
    button:SetVisible(is_local)
    if not is_local then
        return
    end
    local state, tt = state_and_tooltip(character)
    button:SetState(state)
    button:SetTooltipText(tt, true)
end

local function close_dialog()
    local dialog = find_uicomponent(core:get_ui_root(), DIALOG_ID)
    if dialog then
        dialog:UnLockPriority()
        dialog:Destroy()
    end
end

local function show_confirm(character)
    close_dialog()
    local root = core:get_ui_root()
    local dialog = UIComponent(root:CreateComponent(DIALOG_ID, "ui/common ui/dialogue_box"))
    local text = find_uicomponent(dialog, "DY_text")
    local cost = respec_cost(character)
    local msg = "Refund all skill points spent on this character?"
    if cost > 0 then
        msg = msg .. "\n\nThis costs " .. cost .. " [[img:icon_money]][[/img]]."
    end
    if is_limited(character) then
        msg = msg .. "\nYou can only do this once for this character."
    end
    if text then
        text:SetStateText(msg, "")
    end
    dialog:PropagatePriority(99)
    dialog:LockPriority()

    local cqi = character:command_queue_index()
    local faction_cqi = character:faction():command_queue_index()
    core:add_listener("one_click_respec_confirm", "ComponentLClickUp", function(context)
        return context.string == "button_tick" or context.string == "button_cancel"
    end, function(context)
        close_dialog()
        if context.string == "button_tick" then
            -- Drop uncommitted skill choices first, so they aren't lost or half-applied.
            pcall(function()
                cco("CcoCampaignCharacter", cqi):Call("ClearAllSkillChoices")
            end)
            log("confirmed respec for %s", tostring(cqi))
            CampaignUI.TriggerCampaignScriptEvent(faction_cqi, TRIGGER_PREFIX .. tostring(cqi))
        end
    end, false)
end

---------------------------------------------------------------------------
-- listeners
---------------------------------------------------------------------------

local function on_trigger(context)
    local cqi = tonumber(string.sub(context:trigger(), #TRIGGER_PREFIX + 1))
    local character = cqi and cm:get_character_by_cqi(cqi)
    if not character or character:is_null_interface() then
        log("trigger for unknown character %s", tostring(cqi))
        return
    end
    local faction = character:faction()
    if faction:command_queue_index() ~= context:faction_cqi() then
        log("trigger faction mismatch for %s", tostring(cqi))
        return
    end
    -- Re-check on the model side; the UI state could be stale.
    if is_limited(character) and was_used(character) then
        log("respec refused for %s: already used", tostring(cqi))
        return
    end
    local cost = respec_cost(character)
    if cost > 0 and faction:treasury() < cost then
        log("respec refused for %s: can't afford %d", tostring(cqi), cost)
        return
    end

    local snapshot = skill_snapshot(character)
    if not snapshot then
        log("respec refused for %s: couldn't read the skill list", tostring(cqi))
        return
    end
    respec_character(character, snapshot)
    if cost > 0 then
        cm:treasury_mod(faction:name(), -cost)
    end
    cm:set_saved_value(used_key(character), true)

    if faction:name() == cm:get_local_faction_name(true) then
        CampaignUI.ClosePanel("character_details_panel")
    end
end

local function init()
    log(
        "v%s loaded (cost %s, once per character %s, skill data %s)",
        VERSION,
        tostring(read_setting("cost")),
        tostring(read_setting("once_per_character")),
        skill_data.missing and "MISSING" or "ok"
    )

    core:add_listener("one_click_respec_panel", "PanelOpenedCampaign", function(context)
        return context.string == "character_details_panel"
    end, function()
        cm:callback(refresh_button, 0.1)
    end, true)

    -- Switching character with the panel open, or spending points, changes the button state.
    core:add_listener("one_click_respec_selected", "CharacterSelected", function()
        return cm:get_campaign_ui_manager():is_panel_open("character_details_panel")
    end, function()
        cm:callback(refresh_button, 0.1)
    end, true)

    core:add_listener("one_click_respec_skill", "CharacterSkillPointAllocated", true, function()
        if cm:get_campaign_ui_manager():is_panel_open("character_details_panel") then
            cm:callback(refresh_button, 0.1)
        end
    end, true)

    core:add_listener("one_click_respec_click", "ComponentLClickUp", function(context)
        return context.string == BUTTON_ID
    end, function()
        local character = panel_character()
        if not character then
            log("clicked, but no character in the panel")
            return
        end
        if state_and_tooltip(character) ~= "active" then
            return
        end
        show_confirm(character)
    end, true)

    core:add_listener("one_click_respec_trigger", "UITrigger", function(context)
        return string.sub(context:trigger(), 1, #TRIGGER_PREFIX) == TRIGGER_PREFIX
    end, function(context)
        local ok, err = pcall(on_trigger, context)
        if not ok then
            log("respec failed: %s", tostring(err))
        end
    end, true)
end

cm:add_first_tick_callback(init)
