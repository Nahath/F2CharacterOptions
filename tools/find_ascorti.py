"""
Scan REDDOWN.MAP for critter objects and print their script fields.
Goal: identify which critter file_num has SID matching RCAscort.int (scripts.lst index 809).
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from install import read_file_from_dat

MASTER_DAT = Path(r"C:\git\f2Mod\F2Modding\Fallout 2\master.dat")

def list_files_in_dat(dat_path, prefix):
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

import re

def parse_msg(raw):
    text = raw.decode("latin-1")
    return {int(m[0]): m[1] for m in re.findall(r'\{(\d+)\}\{[^}]*\}\{([^}]*)\}', text)}

# Load critter names
msg_raw = read_file_from_dat(str(MASTER_DAT), r"text\english\game\pro_crit.msg")
crit_msg = parse_msg(msg_raw)

crit_files = list_files_in_dat(str(MASTER_DAT), "proto\\critters\\")
valid = {}  # file_num -> (internal_pid, name)
for path in crit_files:
    fname = path.split("\\")[-1]
    if not fname.lower().endswith(".pro"):
        continue
    try:
        file_num = int(fname[:-4])
    except ValueError:
        continue
    raw = read_file_from_dat(str(MASTER_DAT), path)
    if raw is None or len(raw) < 8:
        continue
    internal_pid = struct.unpack_from(">I", raw, 0)[0]
    text_id      = struct.unpack_from(">I", raw, 4)[0]
    name = crit_msg.get(text_id, f"<textid={text_id}>")
    valid[file_num] = (internal_pid, name)

# Load REDDOWN.MAP
data = read_file_from_dat(str(MASTER_DAT), r"maps\reddown.map")
if data is None:
    print("REDDOWN.MAP not found")
    sys.exit(1)

print(f"REDDOWN.MAP: {len(data)} bytes\n")
print(f"{'file_num':>10}  {'name':30}  {'tile':>8}  {'elev':>4}  {'script_pid':>12}  {'script_id':>12}  {'obj_id':>10}")
print("-" * 100)

n = len(data)
seen = set()
for i in range(44, n - 68, 4):
    fnum = struct.unpack_from(">I", data, i)[0]
    if fnum not in valid:
        continue

    obj_start = i - 44
    if obj_start + 92 > n:
        continue

    obj_id      = struct.unpack_from(">I", data, obj_start +  0)[0]
    tile        = struct.unpack_from(">I", data, obj_start +  4)[0]
    elevation   = struct.unpack_from(">I", data, obj_start + 40)[0]
    critter_idx = struct.unpack_from(">I", data, obj_start + 48)[0]
    script_pid  = struct.unpack_from(">I", data, obj_start + 64)[0]
    script_id   = struct.unpack_from(">I", data, obj_start + 68)[0]

    if obj_id == 0 or obj_id == 0xFFFFFFFF:
        continue
    if elevation not in (0, 1, 2):
        continue
    if critter_idx == 0xFFFFFFFF:
        continue

    key = (obj_id, fnum)
    if key in seen:
        continue
    seen.add(key)

    internal_pid, name = valid[fnum]
    tile_str = f"0x{tile:08X}" if tile == 0xFFFFFFFF else str(tile)
    spid_str = f"0x{script_pid:08X}" if script_pid == 0xFFFFFFFF else str(script_pid)
    sid_str  = f"0x{script_id:08X}" if script_id == 0xFFFFFFFF else str(script_id)

    # Highlight anything with script_pid or script_id == 809
    flag = " <<<<" if (script_pid == 809 or script_id == 809) else ""
    print(f"{fnum:>10}  {name:30}  {tile_str:>8}  {elevation:>4}  {spid_str:>12}  {sid_str:>12}  {obj_id:>10}{flag}")
