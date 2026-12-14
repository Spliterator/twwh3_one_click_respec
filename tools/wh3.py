"""Find the tools my Warhammer III mods share, and run them on this mod.

usage: wh3.py deploy [--build-only] [--src DIR] [--game-dir DIR]
       wh3.py list <pack> [text]
       wh3.py extract <pack> <text> <out dir>

They live in their own repo, twwh3_tools, next to this one. Other scripts here import them from this file.
Every mod has the same copy of this file.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

for folder in ROOT.parents:  # not just the first, so that it also works from a git worktree
    if (folder / "twwh3_tools" / "twwh3_tools" / "cli.py").is_file():
        sys.path.insert(0, str(folder / "twwh3_tools"))
        break
else:
    raise SystemExit(
        f"The shared mod tools are missing: there is no twwh3_tools folder next to {ROOT}.\n"
        "They are their own git repo: https://github.com/KevinDieu/twwh3_tools"
    )

# found through the line above, so ty can't see it
from twwh3_tools import (  # noqa: E402  # ty: ignore[import-not-found]
    cli,
    dbtable,
    deploy,
    pack,
    testing,
    thumbnail,
)

__all__ = ["ROOT", "cli", "dbtable", "deploy", "pack", "testing", "thumbnail"]

if __name__ == "__main__":
    cli.main(root=str(ROOT))
