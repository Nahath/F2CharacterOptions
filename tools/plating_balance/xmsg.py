import sys, struct, zlib

DATS = [r"C:\git\f2Mod\F2Modding\Fallout 2\patch000.dat",
        r"C:\git\f2Mod\F2Modding\Fallout 2\master.dat"]


def read(dat_path, internal_path):
    target = internal_path.lower().replace('/', '\\')
    with open(dat_path, 'rb') as f:
        f.seek(-8, 2)
        tree_size, dat_size = struct.unpack('<II', f.read(8))
        f.seek(dat_size - tree_size - 8)
        tree = f.read(tree_size)
        pos = 4
        while pos < len(tree):
            n = struct.unpack_from('<I', tree, pos)[0]; pos += 4
            name = tree[pos:pos + n].decode('latin-1'); pos += n
            comp = tree[pos]; pos += 1
            usz, psz, off = struct.unpack_from('<III', tree, pos); pos += 12
            if name.lower() == target:
                f.seek(off)
                raw = f.read(psz)
                return zlib.decompress(raw) if comp else raw
    return None


for p in (sys.argv[1:] if __name__ == "__main__" else []):
    for dat in DATS:
        d = read(dat, p)
        if d:
            print("=====", p, "from", dat)
            print(d.decode("cp1252", "replace"))
            break
    else:
        print("=====", p, "NOT FOUND")
