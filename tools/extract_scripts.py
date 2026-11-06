"""Extract specific .int and .msg files from master.dat."""
import struct, zlib, sys
from pathlib import Path

DAT = Path(r"C:\git\f2Mod\F2Modding\Fallout 2\master.dat")
OUT = Path(r"C:\git\f2Mod\tools\extracted")
OUT.mkdir(exist_ok=True)

TARGETS = {
    "rcdrjohn",   # Doc Johnson (Redding)
    "fcdrfung",   # Dr. Fung (San Francisco)
    "vcandy",     # Dr. Andrew (Vault City) — for comparison
    "vcdrtroy",   # Dr. Troy (Vault City)
}

def read_tree(fh):
    fh.seek(-8, 2)
    tree_size, dat_size = struct.unpack("<II", fh.read(8))
    fh.seek(dat_size - tree_size - 8)
    return fh.read(tree_size)

def parse_tree(tree):
    pos = 4
    files = []
    while pos < len(tree):
        nl = struct.unpack_from("<I", tree, pos)[0]; pos += 4
        name = tree[pos:pos+nl].decode("latin-1"); pos += nl
        comp = tree[pos]; pos += 1
        unc, packed, offset = struct.unpack_from("<III", tree, pos); pos += 12
        files.append((name, comp, unc, packed, offset))
    return files

def extract_file(fh, comp, unc, packed, offset):
    fh.seek(offset)
    data = fh.read(packed)
    if comp:
        data = zlib.decompress(data)
    return data

with open(DAT, "rb") as fh:
    tree = read_tree(fh)
    files = parse_tree(tree)

    matched = [(n, c, u, p, o) for (n, c, u, p, o) in files
               if any(t in n.lower() for t in TARGETS)]

    print(f"Found {len(matched)} matching files:")
    for name, comp, unc, packed, offset in matched:
        print(f"  {name}")
        data = extract_file(fh, comp, unc, packed, offset)
        stem = Path(name).name
        outpath = OUT / stem
        outpath.write_bytes(data)
        print(f"    -> {outpath} ({len(data)} bytes)")
