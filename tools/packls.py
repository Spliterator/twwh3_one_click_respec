"""Minimal PFH5 pack reader: list files, extract by substring (decompresses zstd/lzma entries).

usage: packls.py <pack> list [filter]
       packls.py <pack> extract <filter> <outdir>
"""

import lzma
import os
import struct
import sys

import zstandard


def read_index(f):
    head = f.read(48)
    if head[:4] != b"PFH5":
        raise SystemExit(f"unsupported magic {head[:4]!r}")
    flags, _pidx_count, pidx_size, file_count, file_idx_size = struct.unpack_from("<5I", head, 4)
    pos = 28 + (20 if flags & 0x100 else 0) + pidx_size
    f.seek(pos)
    idx = f.read(file_idx_size)
    off = pos + file_idx_size
    p = 0
    entries = []
    for _ in range(file_count):
        size = struct.unpack_from("<I", idx, p)[0]
        p += 4
        if flags & 0x40:
            p += 4
        comp = idx[p]
        p += 1
        end = idx.index(b"\0", p)
        entries.append((idx[p:end].decode("utf-8", "replace"), off, size, comp))
        p = end + 1
        off += size
    return entries


def decompress(raw):
    """CA compressed entry: u32 uncompressed size, then a zstd frame, LZ4 frame or LZMA1 stream."""
    usize = struct.unpack_from("<I", raw)[0]
    body = raw[4:]
    if body[:4] == b"\x28\xb5\x2f\xfd":
        return zstandard.ZstdDecompressor().decompress(body, max_output_size=usize)
    # LZMA1 "alone": 5 props bytes, then insert the 8-byte size the format expects
    alone = body[:5] + struct.pack("<Q", usize) + body[5:]
    return lzma.decompress(alone, format=lzma.FORMAT_ALONE)


def main():
    pack, cmd = sys.argv[1], sys.argv[2]
    flt = sys.argv[3].lower() if len(sys.argv) > 3 else ""
    with open(pack, "rb") as f:
        for name, off, size, comp in read_index(f):
            if flt not in name.lower():
                continue
            if cmd == "list":
                print(f"{size:>10} {'C' if comp else ' '} {name}")
            elif cmd == "extract":
                out = os.path.join(sys.argv[4], name.replace("\\", "/"))
                os.makedirs(os.path.dirname(out), exist_ok=True)
                f.seek(off)
                data = f.read(size)
                with open(out, "wb") as o:
                    o.write(decompress(data) if comp else data)
                print("wrote", out)


if __name__ == "__main__":
    main()
