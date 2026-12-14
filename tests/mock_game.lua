-- A fake campaign with one lord and the character panel. Listeners, find_uicomponent and UITrigger come
-- from the shared mock_core.lua (twwh3_tools).
--
-- What this assumes about the game, and how we know:
--   * force_reset_skills wipes free unlocks too and refunds points for them: seen in-game (CLAUDE.md).
--   * remove_skill_point(.., true) takes one level and refunds one point: verified in-game 2026-12-07.
--   * Skill commands are queued, so the skill list still shows the old levels right after: seen in-game.
--   * The vanilla reset button can make itself visible again: read in its layout. Adopt keeps it hidden:
--     confirmed in-game 2026-12-13.
--   * ClearAllSkillChoices drops unconfirmed choices: assumed, vanilla's undo button uses it.

out = function(s) table.insert(mock_log, s) end
mock_log = {}
io.open = function() return nil end -- keep the debug log out of the project folder

-- Callbacks and queued commands run when the test calls run_callbacks().
local pending = {}
local commands = {}
function run_callbacks()
  local c, p = commands, pending
  commands, pending = {}, {}
  for _, f in ipairs(c) do f() end
  for _, f in ipairs(p) do f() end
end

-- model -------------------------------------------------------------------
local faction = { name_ = "wh_main_emp_empire", cqi = 7, money = 5000 }
function faction:name() return self.name_ end
function faction:command_queue_index() return self.cqi end
function faction:treasury() return self.money end

function faction:subculture() return "wh_main_sc_vmp_vampire_counts" end

-- A Neferata-like rank 24 lord. Free: auto-unlocked mounts / Army of Renown / uniques, the innate
-- trait, a creation-point skill, a script-granted skill, a hidden row, a modded top-row skill.
-- Bought: dark_pact (top row), battle_1, campaign_2, faction_locked (a rank-gated purchase), modded_row (modded, not top row), other_lords_spell (free only for another subtype).
-- zombie_dragon is missing (auto-unlock the engine never granted): the mod must leave it alone.
SKILL_DATA = {
  auto = {
    hellsteed = { {1, 9} },
    zombie_dragon = { {1, 17} },
    mentor = { {1, 29} },
    army_of_renown = { {3, 29}, {2, 19}, {1, 9} },
    unique_1 = { {1, 11} },
  },
  creation = { wh_main_emp_lord = { creation_skill = 1 }, other_lord = { other_lords_spell = 1 } },
  vanilla = {},
  scripted = { immortality = true },
}
skills = {
  { key = "hellsteed", level = 1, indent = 0, bg = false },
  { key = "zombie_dragon", level = 0, indent = 0, bg = false },
  { key = "mentor", level = 0, indent = 0, bg = false },
  { key = "army_of_renown", level = 2, indent = 0, bg = false },
  { key = "dark_pact", level = 1, indent = 0, bg = false },
  { key = "immortality", level = 1, indent = 0, bg = false },
  { key = "creation_skill", level = 1, indent = 3, bg = false },
  { key = "innate_bg", level = 1, indent = 6, bg = true },
  { key = "hidden_row", level = 1, indent = 8, bg = false },
  { key = "unique_1", level = 1, indent = 1, bg = false },
  { key = "battle_1", level = 3, indent = 1, bg = false },
  { key = "campaign_2", level = 2, indent = 5, bg = false },
  { key = "faction_locked", level = 1, indent = 2, bg = false },
  { key = "unspent", level = 0, indent = 2, bg = false },
  { key = "modded_top", level = 1, indent = 0, bg = false },
  { key = "modded_row", level = 2, indent = 2, bg = false },
  { key = "other_lords_spell", level = 1, indent = 3, bg = false },
}
for _, s in ipairs(skills) do
  if not s.key:find("^modded") then SKILL_DATA.vanilla[s.key] = true end
end
package.preload["script/one_click_respec/skill_data"] = function() return SKILL_DATA end
points, rank, subtype = 3, 24, "wh_main_emp_lord"
local char = { cqi = 42 }
function char:command_queue_index() return self.cqi end
function char:faction() return faction end
function char:rank() return rank end
function char:character_subtype_key() return subtype end
function char:is_null_interface() return false end
function char:has_skill(k) for _, s in ipairs(skills) do if s.key == k then return s.level > 0 end end return false end

local saved = {}
cm = {}
function cm:add_first_tick_callback(f) self.first_tick = f end
function cm:callback(f) table.insert(pending, f) end
function cm:get_saved_value(k) return saved[k] end
function cm:set_saved_value(k, v) saved[k] = v end
function cm:get_character_by_cqi(c) return c == 42 and char end -- false when unknown, like the game
function cm:char_lookup_str(c) return "character_cqi:" .. c:command_queue_index() end
function cm:get_local_faction_name() return faction:name() end
function cm:treasury_mod(fk, amt) assert(fk == faction:name()); faction.money = faction.money + amt end
function cm:get_campaign_name() return "main_warhammer" end
function cm:force_reset_skills()
  table.insert(commands, function()
    for _, s in ipairs(skills) do points = points + s.level; s.level = 0 end
  end)
end
local function find_skill(key) for _, sk in ipairs(skills) do if sk.key == key then return sk end end end
function cm:remove_skill_point(s, key, refund)
  assert(s == "character_cqi:42")
  table.insert(commands, function()
    local sk = assert(find_skill(key), key)
    assert(sk.level > 0, "removing a level the skill doesn't have: " .. key)
    sk.level = sk.level - 1
    if refund then points = points + 1 end
  end)
end
function cm:add_skill(s, key)
  table.insert(commands, function() local sk = find_skill(key); sk.level = sk.level + 1 end)
end
local panel_open = false
function cm:get_campaign_ui_manager() return { is_panel_open = function() return panel_open end } end

cco = function(typ, id)
  assert(typ == "CcoCampaignCharacter" and id == 42)
  return { Call = function(_, expr)
    if expr == "SkillList.Size" then return #skills end
    if expr == "SkillPointsAvailable" then return points end
    if expr == "ClearAllSkillChoices" then cleared = true return nil end
    local i, field = expr:match("^SkillList%.At%((%d+)%)%.(%w+)$")
    local s = skills[tonumber(i) + 1]
    if field == "Key" then return s.key elseif field == "Level" then return s.level
    elseif field == "Indent" then return s.indent elseif field == "IsBackgroundSkill" then return s.bg end
  end }
end

-- UI ----------------------------------------------------------------------
local Uic = {}; Uic.__index = Uic
local function new(id, parent)
  local u = setmetatable({ id = id, kids = {}, parent = parent, state = "active", visible = true, x = 0, y = 0 }, Uic)
  if parent then table.insert(parent.kids, u) end
  return u
end
function Uic:Id() return self.id end
function Uic:CreateComponent(id, template)
  local u = new(id, self)
  if template == "ui/common ui/dialogue_box" then new("DY_text", u); new("button_tick", u); new("button_cancel", u) end
  return u
end
function Uic:SetImagePath(p) self.image = p end
function Uic:SetState(s) self.state = s end
function Uic:SetTooltipText(t) self.tooltip = t end
function Uic:SetVisible(v) self.visible = v end
function Uic:SetStateText(t) self.text = t end
function Uic:Position() return self.x, self.y end
function Uic:Dimensions() return 38, 38 end
function Uic:MoveTo(x, y) self.x, self.y = x, y end
function Uic:PropagatePriority() end
function Uic:LockPriority() end
function Uic:UnLockPriority() end
function Uic:Destroy() for i, k in ipairs(self.parent.kids) do if k == self then table.remove(self.parent.kids, i) end end end
function Uic:Address() return self end
function Uic:Adopt(kid)
  for i, k in ipairs(kid.parent.kids) do if k == kid then table.remove(kid.parent.kids, i) end end
  kid.parent = self
  table.insert(self.kids, kid)
end
function Uic:GetContextObjectId(t) if self.ctx then return self.ctx end end -- no value, not nil, like the game
UIComponent = function(u) return u end
local ui_root = new("root")
local cdp = new("character_details_panel", ui_root)
local ccp = new("character_context_parent", cdp); ccp.ctx = "42"
local holder = new("skill_pts_holder", ccp)
local sp = new("skill_pts", holder)
local rbh = new("reset_buttons_holder", sp)
undo_button = new("button_stats_reset", rbh)
local van = new("button_stats_reset_all", rbh); vanilla_button = van; van.x, van.y = 500, 300
function core:get_ui_root() return ui_root end
function find_button() return find_uicomponent(ui_root, "one_click_respec_button") end
function shown(u) while u do if not u.visible then return false end u = u.parent end return true end
function dialog_open() return find_uicomponent(ui_root, "one_click_respec_confirm") ~= false end

function CampaignUI.ClosePanel(p) panel_open = false; closed_panel = p end

function open_panel() panel_open = true; fire("PanelOpenedCampaign", { string = "character_details_panel" }); run_callbacks() end
function click(id) fire("ComponentLClickUp", { string = id }) end
function money() return faction.money end
function used() return saved["one_click_respec_used_42"] end
function level(k) return find_skill(k).level end
function set_level(k, n) find_skill(k).level = n end
function set_mct(vals)
  local opts = {}
  for k, v in pairs(vals) do opts[k] = { get_finalized_setting = function() return v end } end
  get_mct = function() return { get_mod_by_key = function() return { get_option_by_key = function(_, k) return opts[k] end } end } end
end
