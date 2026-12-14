-- One Click Respec: MCT options page. Keys must match DEFAULTS in campaign/mod/one_click_respec.lua.
if not get_mct then
    return
end

local mod = get_mct():register_mod("one_click_respec")
mod:set_title("One Click Respec")
mod:set_author("Kevin")

-- Shown as "Current Version" on the mod's MCT page. tools/deploy.py stamps @VERSION@ from
-- pyproject.toml; MCT also wants a number, so that's major*10000 + minor*100 + patch.
local version = "@VERSION@"
local major, minor, patch = version:match("^(%d+)%.(%d+)%.(%d+)")
if mod.set_version then
    mod:set_version(major and (major * 10000 + minor * 100 + patch) or 0, version)
end
mod:set_description(
    "Adds a button to the character skills panel that refunds every spent skill point. "
        .. "Unlike the game's own reset, the character is not wounded. The game's own reset button is hidden."
)

local cost = mod:add_new_option("cost", "slider")
cost:set_text("Respec cost")
cost:set_tooltip_text("Gold (or your faction's main currency) taken for each respec. 0 makes it free.")
cost:slider_set_min_max(0, 10000)
cost:slider_set_step_size(100)
cost:set_default_value(0)

local once = mod:add_new_option("once_per_character", "checkbox")
once:set_text("Once per character")
once:set_tooltip_text("Each character can only be respecced once per campaign.")
once:set_default_value(false)

local debug_opt = mod:add_new_option("debug_log", "checkbox")
debug_opt:set_text("Debug log")
debug_opt:set_tooltip_text("Write a detailed log to one_click_respec_log.txt in the game folder.")
debug_opt:set_default_value(false)
