"""Run the campaign script against a mocked game (LuaJIT via lupa) and check the respec flow.

usage: mock_test.py
Exits non-zero on failure.
"""

import os
import sys

from lupa import luajit21

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SCRIPT = os.path.join(ROOT, "src", "script", "campaign", "mod", "one_click_respec.lua")
MCT_SCRIPT = os.path.join(ROOT, "src", "script", "mct", "settings", "one_click_respec.lua")

MOCK = r"""
local LOG = {}
out = function(s) table.insert(LOG, s) end
mock_log = LOG

-- listeners / callbacks ---------------------------------------------------
local listeners = {}
core = {}
function core:add_listener(name, event, cond, cb, persist)
  table.insert(listeners, { name = name, event = event, cond = cond, cb = cb, persist = persist })
end
function fire(event, context)
  for i = #listeners, 1, -1 do
    local l = listeners[i]
    if l and l.event == event then
      local ok = l.cond == true or (type(l.cond) == "function" and l.cond(context))
      if ok then
        if not l.persist then table.remove(listeners, i) end
        l.cb(context)
      end
    end
  end
end
local pending = {}
function run_callbacks() local p = pending; pending = {}; for _, f in ipairs(p) do f() end end

-- model -------------------------------------------------------------------
local faction = { name_ = "wh_main_emp_empire", cqi = 7, money = 5000 }
function faction:name() return self.name_ end
function faction:command_queue_index() return self.cqi end
function faction:treasury() return self.money end

-- skills: protected top row (indent 0), background, normal ones
skills = {
  { key = "top_row_unique", level = 1, indent = 0, bg = false },
  { key = "innate_bg", level = 1, indent = 0, bg = true },
  { key = "battle_1", level = 3, indent = 1, bg = false },
  { key = "campaign_2", level = 2, indent = 3, bg = false },
  { key = "unspent", level = 0, indent = 2, bg = false },
}
reset_strips_protected = true
local char = { cqi = 42 }
function char:command_queue_index() return self.cqi end
function char:faction() return faction end
function char:rank() return 12 end
function char:character_subtype_key() return "wh_main_emp_lord" end
function char:is_null_interface() return false end
function char:has_skill(k) for _, s in ipairs(skills) do if s.key == k then return s.level > 0 end end return false end

local saved = {}
cm = {}
function cm:add_first_tick_callback(f) self.first_tick = f end
function cm:callback(f) table.insert(pending, f) end
function cm:get_saved_value(k) return saved[k] end
function cm:set_saved_value(k, v) saved[k] = v end
function cm:get_character_by_cqi(c) if c == 42 then return char end end
function cm:char_lookup_str(c) return "character_cqi:" .. c:command_queue_index() end
function cm:get_local_faction_name() return faction:name() end
function cm:treasury_mod(fk, amt) assert(fk == faction:name()); faction.money = faction.money + amt end
function cm:force_reset_skills(s)
  assert(s == "character_cqi:42")
  for _, sk in ipairs(skills) do
    if reset_strips_protected or not (sk.indent == 0 or sk.bg) then sk.level = 0 end
  end
  reset_count = (reset_count or 0) + 1
end
function cm:add_skill(s, key, ign_req, ign_pts)
  assert(ign_req and ign_pts, "add_skill must ignore requirements and points")
  for _, sk in ipairs(skills) do if sk.key == key then sk.level = sk.level + 1 end end
end
local panel_open = false
function cm:get_campaign_ui_manager() return { is_panel_open = function() return panel_open end } end

cco = function(typ, id)
  assert(typ == "CcoCampaignCharacter" and id == 42)
  return { Call = function(_, expr)
    if expr == "SkillList.Size" then return #skills end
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
function Uic:GetContextObjectId(t) return self.ctx end
UIComponent = function(u) return u end
local ui_root = new("root")
local cdp = new("character_details_panel", ui_root)
local ccp = new("character_context_parent", cdp); ccp.ctx = "42"
local holder = new("skill_pts_holder", ccp)
local sp = new("skill_pts", holder)
local rbh = new("reset_buttons_holder", sp)
local van = new("button_stats_reset_all", rbh); van.x, van.y = 500, 300
function core:get_ui_root() return ui_root end
function find_uicomponent(start, ...)
  local cur = start
  for _, id in ipairs({ ... }) do
    local found
    local function dfs(n) for _, k in ipairs(n.kids) do if k.id == id then found = k return end dfs(k) if found then return end end end
    dfs(cur)
    if not found then return nil end
    cur = found
  end
  return cur
end
function find_button() return find_uicomponent(ui_root, "one_click_respec_button") end
function dialog_open() return find_uicomponent(ui_root, "one_click_respec_confirm") ~= nil end

CampaignUI = {}
function CampaignUI.TriggerCampaignScriptEvent(fcqi, str)
  fire("UITrigger", { trigger = function() return str end, faction_cqi = function() return fcqi end })
end
function CampaignUI.ClosePanel(p) panel_open = false; closed_panel = p end

function open_panel() panel_open = true; fire("PanelOpenedCampaign", { string = "character_details_panel" }); run_callbacks() end
function click(id) fire("ComponentLClickUp", { string = id }) end
function money() return faction.money end
function used() return saved["one_click_respec_used_42"] end
function level(k) for _, s in ipairs(skills) do if s.key == k then return s.level end end end
function set_mct(vals)
  local opts = {}
  for k, v in pairs(vals) do opts[k] = { get_finalized_setting = function() return v end } end
  get_mct = function() return { get_mod_by_key = function() return { get_option_by_key = function(_, k) return opts[k] end } end } end
end
"""


def check(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)
    print("  ok:", msg)


def fresh(script: str):  # noqa: ANN201 - lupa runtime object
    lua = luajit21.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(MOCK)
    lua.execute(script)
    lua.execute("cm.first_tick()")
    return lua


def main() -> int:
    with open(SCRIPT, encoding="utf-8") as f:
        script = f.read()
    g = None
    try:
        print("MCT: 1000 gold, once per character:")
        lua = fresh(script)
        lua.execute("set_mct({ cost = 1000, once_per_character = true })")
        g = lua.globals()
        lua.execute("open_panel()")
        b = lua.eval("find_button()")
        check(b is not None, "button created in skill_pts")
        check(b.state == "active", "button active with points spent")
        check(b.x == 500 - 38 - 6, "button placed left of vanilla reset button")
        lua.execute("click('one_click_respec_button')")
        check(lua.eval("dialog_open()"), "confirm dialog shown")
        lua.execute("click('button_cancel')")
        check(not lua.eval("dialog_open()"), "cancel closes dialog")
        check(
            lua.eval("money()") == 5000 and lua.eval("level('battle_1')") == 3,
            "cancel changes nothing",
        )

        lua.execute("click('one_click_respec_button')")
        lua.execute("click('button_tick')")
        check(lua.eval("cleared") is True, "pending skill choices cleared")
        check(lua.eval("reset_count") == 1, "force_reset_skills called once")
        check(
            lua.eval("level('battle_1')") == 0 and lua.eval("level('campaign_2')") == 0,
            "normal skills refunded",
        )
        check(lua.eval("level('top_row_unique')") == 1, "top-row skill restored")
        check(lua.eval("level('innate_bg')") == 1, "background skill restored")
        check(lua.eval("money()") == 4000, "1000 gold charged")
        check(lua.eval("used()") is True, "used flag saved")
        check(lua.eval("closed_panel") == "character_details_panel", "panel closed after respec")

        # put points back and reopen: limit should block
        lua.execute("skills[3].level = 2")
        lua.execute("open_panel()")
        check(lua.eval("find_button()").state == "inactive", "button inactive after use")
        lua.execute("CampaignUI.TriggerCampaignScriptEvent(7, 'one_click_respec:42')")
        check(lua.eval("reset_count") == 1, "model side refuses a second respec")

        print("protected skills kept by the engine are not added twice:")
        lua = fresh(script)
        lua.execute(
            "reset_strips_protected = false; open_panel(); click('one_click_respec_button'); click('button_tick')"
        )
        check(lua.eval("level('top_row_unique')") == 1, "top-row skill not doubled")

        print("defaults: free and unlimited:")
        lua = fresh(script)
        lua.execute("open_panel(); click('one_click_respec_button'); click('button_tick')")
        lua.execute("skills[3].level = 1; open_panel()")
        check(lua.eval("find_button()").state == "active", "still active after use when unlimited")
        lua.execute("click('one_click_respec_button'); click('button_tick')")
        check(lua.eval("reset_count") == 2 and lua.eval("money()") == 5000, "two free respecs")

        print("can't afford / nothing spent:")
        lua = fresh(script)
        lua.execute("set_mct({ cost = 9000 }); open_panel()")
        check(lua.eval("find_button()").state == "inactive", "inactive when too poor")
        lua = fresh(script)
        lua.execute(
            "for _, s in ipairs(skills) do if s.indent > 0 then s.level = 0 end end; open_panel()"
        )
        check(lua.eval("find_button()").state == "inactive", "inactive with nothing to refund")

        print("MCT page registers without errors:")
        with open(MCT_SCRIPT, encoding="utf-8") as f:
            mct_script = f.read()
        lua = luajit21.LuaRuntime()
        lua.execute(
            "local opt = setmetatable({}, {__index = function() return function() end end})\n"
            "local mod = setmetatable({ add_new_option = function() return opt end }, "
            "{__index = function() return function() end end})\n"
            "get_mct = function() return { register_mod = function() return mod end } end"
        )
        lua.execute(mct_script)
        check(True, "mct settings script ran")
    except Exception as e:
        print("FAIL:", e)
        if g is not None:
            for line in g.mock_log.values():
                print("   log:", line)
        return 1
    print("all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
