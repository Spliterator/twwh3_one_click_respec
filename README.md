# One Click Respec

A Total War: Warhammer III mod. It adds a button to the character skills panel that refunds every skill
point a lord or hero has spent. The character isn't wounded, and it works on lords who can't be replaced.
The game's own "Reset all skill points" button is hidden.

- Skills the character got for free stay unlocked (mounts and Army of Renown from ranks, starting skills,
  innate traits, campaign rewards).
- Free and unlimited by default. With the Mod Configuration Tool you can add a gold cost, limit it to once
  per character, or turn on a debug log. The mod also works without it.
- Checked in-game in single player on a legendary lord. Modded lords, heroes and multiplayer haven't been
  tried in-game.

It is a new implementation of the idea behind DrunkFlamingo's "One Button Respec".

## Build and install

The mod is built from source on Windows. You need:

- Total War: Warhammer III
- Python 3.13 or later
- [twwh3_tools](https://github.com/KevinDieu/twwh3_tools), the tools my mods share, cloned next to this
  repo

```powershell
git clone https://github.com/KevinDieu/twwh3_tools
git clone https://github.com/KevinDieu/twwh3_one_click_respec
cd twwh3_one_click_respec
python -m venv .venv
.venv\Scripts\activate
pip install zstandard pillow lupa pytest
$env:TWWH3_DIR = "C:\Program Files (x86)\Steam\steamapps\common\Total War WARHAMMER III"  # your game folder
python tools/wh3.py deploy
```

`deploy` builds `dist/one_click_respec.pack` and copies it into the game's `data` folder. Quit the game
first, then enable the mod in the launcher. `deploy --build-only` only builds the pack.

## Development

`python -m pytest` runs the mod's script against a fake game and against skill lists recorded in-game.
After a game patch that changes skill trees, run `python tools/gen_skill_data.py` to regenerate
`src/script/one_click_respec/skill_data.lua`. How the mod works is described in [CLAUDE.md](CLAUDE.md).

## License

[MIT](LICENSE). Total War: Warhammer III and its content belong to their owners; this is an unofficial
fan mod.
