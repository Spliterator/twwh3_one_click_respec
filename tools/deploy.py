"""Build the mod pack and copy it into the game's data folder.

usage: deploy.py [--build-only] [--game-dir DIR]

Builds dist/one_click_respec.pack from src/ (uncompressed PFH5 mod pack, version stamped from
pyproject.toml), then copies it (and assets/one_click_respec.png, the launcher thumbnail) to <game>/data.
The game dir defaults to $TWWH3_DIR or the Steam library path below.
Enable the mod in the game launcher afterwards; this script doesn't touch launcher settings.
"""

import argparse
import os
import shutil
import struct
import sys
import time
import tomllib

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SRC = os.path.join(ROOT, "src")
DIST = os.path.join(ROOT, "dist")
PACK_NAME = "one_click_respec.pack"
DEFAULT_GAME_DIR = r"H:\SteamLibrary\steamapps\common\Total War WARHAMMER III"


def read_version() -> str:
    with open(os.path.join(ROOT, "pyproject.toml"), "rb") as f:
        return tomllib.load(f)["project"]["version"]


def build_pack(src: str, out: str, version: str) -> list[str]:
    files: list[tuple[str, str]] = []
    for dp, _, fs in os.walk(src):
        for fn in fs:
            full = os.path.join(dp, fn)
            files.append((os.path.relpath(full, src).replace("/", "\\"), full))
    files.sort(key=lambda x: x[0].lower())

    index = bytearray()
    blobs = []
    for rel, full in files:
        with open(full, "rb") as f:
            data = f.read()
        if rel.endswith(".lua"):
            data = data.replace(b"@VERSION@", version.encode())
        index += struct.pack("<I", len(data)) + b"\x00" + rel.encode("utf-8") + b"\x00"
        blobs.append(data)

    # PFH5, type 3 (mod), no pack-file index, no per-file timestamps
    header = b"PFH5" + struct.pack("<6I", 3, 0, 0, len(files), len(index), int(time.time()))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "wb") as f:
        f.write(header + index + b"".join(blobs))
    return [rel for rel, _ in files]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build-only", action="store_true")
    ap.add_argument("--game-dir", default=os.environ.get("TWWH3_DIR", DEFAULT_GAME_DIR))
    args = ap.parse_args()

    version = read_version()
    pack = os.path.join(DIST, PACK_NAME)
    for rel in build_pack(SRC, pack, version):
        print("  ", rel)
    print(f"built {pack} (v{version})")
    if args.build_only:
        return 0

    data_dir = os.path.join(args.game_dir, "data")
    if not os.path.isdir(data_dir):
        print(f"game data folder not found: {data_dir} (use --game-dir or TWWH3_DIR)")
        return 1
    to_copy = [pack]
    thumb = os.path.join(ROOT, "assets", PACK_NAME.replace(".pack", ".png"))
    if os.path.exists(thumb):
        to_copy.append(thumb)
    for path in to_copy:
        dest = os.path.join(data_dir, os.path.basename(path))
        try:
            shutil.copy2(path, dest)
        except PermissionError:
            print(
                f"can't write {dest}: the game probably has the pack open. Quit the game and rerun."
            )
            return 1
        print(f"copied -> {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
