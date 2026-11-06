"""Find the first valid objects in REDDOWN.MAP after tile data to locate objects section start."""
import struct, sys, re
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from install import read_file_from_dat

def u32(data, off): return struct.unpack_from(">I", data, off)[0]

MASTER = r"F2Modding\Fallout 2\master.dat"
data = read_file_from_dat(MASTER, r"maps\reddown.map")

def list_files(dat_path, prefix):
    prefix = prefix.replace("/", "\\").lower()
    result = []
    with open(dat_path, "rb") as fh:
        fh.seek(-8, 2)
        tree_size, dat_size = struct.unpack("<II", fh.read(8))
        fh.seek(dat_size - tree_size - 8)
        tree = fh.read(tree_size)
        pos = 4
        while pos < len(tree):
            name_len = struct.unpack_from("<I", tree, pos)[0]; pos += 4
            name = tree[pos:pos + name_len].decode("latin-1"); pos += name_len
            pos += 1 + 12
            if name.lower().startswith(prefix):
                result.append(name)
    return result

valid_fnums = set()
for prefix in [r"proto\items", r"proto\critters"]:
    for path in list_files(MASTER, prefix):
        fname = path.split("\\")[-1]
        if not fname.lower().endswith(".pro"): continue
        try: valid_fnums.add(int(fname[:-4]))
        except: pass

print(f"Valid proto file_nums: {len(valid_fnums)} entries")

tile_end = 60256
ELEV_OK = {0, 1, 2}

# Find first valid object after tile_end
found = []
for off in range(tile_end, 90000, 4):
    if off + 92 > len(data): break
    obj_id = u32(data, off + 0)
    tile   = u32(data, off + 4)
    elev   = u32(data, off + 40)
    fnum   = u32(data, off + 44)

    if obj_id == 0 or obj_id == 0xFFFFFFFF:
        continue
    if elev not in ELEV_OK:
        continue
    if tile != 0xFFFFFFFF and tile >= 40000:
        continue
    if fnum not in valid_fnums:
        continue

    found.append((off, obj_id, tile, elev, fnum))

print(f"First valid objects found (showing first 10):")
for obj in found[:10]:
    print(f"  off={obj[0]}: obj_id={obj[1]:#010x} tile={obj[2]:#010x} elev={obj[3]} fnum={obj[4]}")

# Look at what's 16 bytes before the first one (potential objects section header)
if found:
    first_off = found[0][0]
    header_off = first_off - 16
    print(f"\nPotential objects section header at {header_off}:")
    for i in range(4):
        print(f"  +{i*4}: {u32(data, header_off + i*4)}")
