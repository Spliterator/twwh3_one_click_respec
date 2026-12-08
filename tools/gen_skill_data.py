"""Generate src/script/one_click_respec/skill_data.lua from the game's db.pack.

usage: gen_skill_data.py [--game-dir DIR]

Rerun after a game patch that adds lords or changes skill trees. Needs the RPFM schema in
reference/schema_wh3.ron (downloaded from the rpfm-schemas repo if missing).

The Lua module returns:
  auto[skill]     = { {level, rank, faction, subculture, campaign}, ... }  levels that unlock
                    for free at a rank (character_skill_level_details.unlocked_at_rank > 0);
                    faction/subculture/campaign are "" when not restricted
  creation[subtype][skill] = n   free points the skill gets when a character of that agent
                        subtype is created (character_skill_nodes.points_on_creation, via the
                        subtype's node sets; max over the subtype's sets)
  vanilla[skill]  = true for every skill in a vanilla skill tree, so the mod can tell
                    modded skills apart
  scripted[skill] = true for skills vanilla campaign scripts hand out for free (immortality,
                    vampire lair mounts, Army of Renown from lairs, ...); the mod never removes
                    these. Skills named in GRANT_SCRIPT_EXCLUDE files are left out on purpose.
"""

import argparse
import os
import re
import sys
import urllib.request
from typing import Any

from dbtable import load_schema_fields, read_table
from packls import decompress, read_index

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SCHEMA = os.path.join(ROOT, "reference", "schema_wh3.ron")
SCHEMA_URL = "https://raw.githubusercontent.com/Frodo45127/rpfm-schemas/master/schema_wh3.ron"
OUT = os.path.join(ROOT, "src", "script", "one_click_respec", "skill_data.lua")
DEFAULT_GAME_DIR = r"H:\SteamLibrary\steamapps\common\Total War WARHAMMER III"
TABLES = [
    "character_skill_level_details_tables",
    "character_skill_nodes_tables",
    "character_skill_node_sets_tables",
    "character_skill_node_set_items_tables",
]
SCRIPT_PACKS = ["data_script.pack", "data.pack"]
GRANT_CALL = re.compile(r"(add_skill|character_details_add_skill_point|force_add_skill)\s*\(")
# Karak Eight Peaks gives its starting heroes ordinary purchasable skills; don't protect those.
GRANT_SCRIPT_EXCLUDE = {"wh_dlc06_karak_eight_peaks.lua"}


def read_db_tables(pack_path: str, schema_text: str) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {t: [] for t in TABLES}
    with open(pack_path, "rb") as f:
        for name, off, size, comp in read_index(f):
            parts = name.split("\\")
            if len(parts) != 3 or parts[0] != "db" or parts[1] not in out:
                continue
            f.seek(off)
            raw = f.read(size)
            data = decompress(raw) if comp else raw
            out[parts[1]] += read_table(data, load_schema_fields(schema_text, parts[1]))
    return out


def scripted_skills(data_dir: str, vanilla: set[str]) -> set[str]:
    """Skill keys quoted in vanilla campaign scripts that grant skills."""
    found: set[str] = set()
    for pack in SCRIPT_PACKS:
        with open(os.path.join(data_dir, pack), "rb") as f:
            for name, off, size, comp in read_index(f):
                base = name.split("\\")[-1]
                if not name.startswith("script\\campaign") or not name.endswith(".lua"):
                    continue
                if base in GRANT_SCRIPT_EXCLUDE:
                    continue
                f.seek(off)
                raw = f.read(size)
                text = (decompress(raw) if comp else raw).decode("utf-8", "replace")
                if GRANT_CALL.search(text):
                    found |= set(re.findall(r'"([a-z0-9_]+)"', text)) & vanilla
    return found


def lua_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--game-dir", default=os.environ.get("TWWH3_DIR", DEFAULT_GAME_DIR))
    args = ap.parse_args()

    if not os.path.exists(SCHEMA):
        os.makedirs(os.path.dirname(SCHEMA), exist_ok=True)
        print("downloading", SCHEMA_URL)
        urllib.request.urlretrieve(SCHEMA_URL, SCHEMA)
    with open(SCHEMA, encoding="utf-8") as f:
        schema_text = f.read()

    tables = read_db_tables(os.path.join(args.game_dir, "data", "db.pack"), schema_text)

    auto: dict[str, list[tuple[int, int, str, str, str]]] = {}
    for row in tables["character_skill_level_details_tables"]:
        if row["unlocked_at_rank"] > 0:
            auto.setdefault(row["skill_key"], []).append(
                (
                    row["level"],
                    row["unlocked_at_rank"],
                    row["faction_key"],
                    row["subculture_key"],
                    row["campaign_key"],
                )
            )
    nodes: dict[str, dict[str, Any]] = {}
    vanilla: set[str] = set()
    for row in tables["character_skill_nodes_tables"]:
        key = row["character_skill_key"]
        vanilla.add(key)
        nodes[row["key"]] = row
    set_subtype = {r["key"]: r["agent_subtype_key"] for r in tables["character_skill_node_sets_tables"]}
    creation: dict[str, dict[str, int]] = {}
    for item in tables["character_skill_node_set_items_tables"]:
        node = nodes.get(item["item"])
        subtype = set_subtype.get(item["set"])
        if not node or not subtype or node["points_on_creation"] <= 0:
            continue
        per = creation.setdefault(subtype, {})
        key = node["character_skill_key"]
        per[key] = max(per.get(key, 0), node["points_on_creation"])

    scripted = scripted_skills(os.path.join(args.game_dir, "data"), vanilla)

    lines = [
        "-- Generated by tools/gen_skill_data.py from the game's db.pack. Do not edit by hand.",
        "local auto, creation, vanilla, scripted = {}, {}, {}, {}",
    ]
    for skill in sorted(auto):
        entries = ", ".join(
            f"{{{lvl}, {rank}, {lua_str(fac)}, {lua_str(sub)}, {lua_str(camp)}}}"
            for lvl, rank, fac, sub, camp in sorted(auto[skill])
        )
        lines.append(f"auto[{lua_str(skill)}] = {{{entries}}}")
    for subtype in sorted(creation):
        entries = ", ".join(f"[{lua_str(k)}] = {v}" for k, v in sorted(creation[subtype].items()))
        lines.append(f"creation[{lua_str(subtype)}] = {{{entries}}}")
    # one long table constructor is faster to load than thousands of assignments
    lines.append("for _, k in ipairs({")
    lines += [f"  {lua_str(k)}," for k in sorted(vanilla)]
    lines.append("}) do vanilla[k] = true end")
    for skill in sorted(scripted):
        lines.append(f"scripted[{lua_str(skill)}] = true")
    lines.append(
        "return { auto = auto, creation = creation, vanilla = vanilla, scripted = scripted }"
    )

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(
        f"wrote {OUT}: {len(auto)} auto-unlock skills, {len(creation)} subtypes with creation skills, {len(vanilla)} vanilla skills"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
