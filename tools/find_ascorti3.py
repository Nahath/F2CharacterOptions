"""
Parse REDDOWN.MAP to find which critter object uses script index 809 (RCAscort.int).

MAP file layout (all big-endian):
  Header: version, filename[16], player_pos, player_elev, player_dir,
          num_local_vars, script_id, elev_flags, unk[4], num_global_vars, unk2,
          global_vars[num_global_vars], local_vars[num_local_vars]
  Tile data: 60000 bytes
  Scripts section (per-elevation)
  Objects section (per-elevation)
"""
import struct, sys, re
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from install import read_file_from_dat

MASTER = r"F2Modding\Fallout 2\master.dat"

def u32(data, off): return struct.unpack_from(">I", data, off)[0]
def i32(data, off): return struct.unpack_from(">i", data, off)[0]

def parse_msg(raw):
    text = raw.decode("latin-1")
    return {int(m[0]): m[1] for m in re.findall(r'\{(\d+)\}\{[^}]*\}\{([^}]*)\}', text)}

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

# Load critter names
msg_raw = read_file_from_dat(MASTER, r"text\english\game\pro_crit.msg")
crit_msg = parse_msg(msg_raw)
crit_files = list_files(MASTER, r"proto\critters")
valid = {}
for path in crit_files:
    fname = path.split("\\")[-1]
    if not fname.lower().endswith(".pro"): continue
    try: file_num = int(fname[:-4])
    except: continue
    raw = read_file_from_dat(MASTER, path)
    if raw is None or len(raw) < 8: continue
    internal_pid = struct.unpack_from(">I", raw, 0)[0]
    text_id = struct.unpack_from(">I", raw, 4)[0]
    name = crit_msg.get(text_id, f"<tid={text_id}>")
    valid[file_num] = (internal_pid, name)

data = read_file_from_dat(MASTER, r"maps\reddown.map")
print(f"REDDOWN.MAP: {len(data)} bytes")

# Parse header
version = u32(data, 0)
filename = data[4:20].rstrip(b"\x00").decode("latin-1")
print(f"Version: {version}, Filename: {filename}")

num_local_vars  = u32(data, 32)
num_global_vars = u32(data, 72)
print(f"num_local_vars={num_local_vars}, num_global_vars={num_global_vars}")

# Header size = 236 fixed bytes + global_vars + local_vars
# (The fixed 236 = offsets up to and including unk2 field after num_global_vars)
# Actually: fixed part ends at offset 236 in kladwtwn (which had 20 gvars).
# 236 - (20*4) - 4(unk2?) let me compute differently.
# From kladwtwn: 316 = 236 fixed + 20*4 gvars => fixed=236
# Actually 236 = 316 - 80 = 316 - 20*4, so fixed header = 236
# General: header_size = 236 + num_global_vars*4 + num_local_vars*4
# But wait, from docs: "236 fixed + 20 global_vars * 4" => 316 total, and local_vars?
# Let me check: if local_vars are ALSO in header, we need them too.
# For now, let's try: fixed=236, then gvars, then lvars
header_size = 236 + num_global_vars * 4 + num_local_vars * 4
tile_end    = header_size + 60000
print(f"header_size={header_size}, tile_data_end={tile_end}")
print(f"Scripts section starts at: {tile_end}")

# ----- Scripts section -----
# For each elevation (0..2), if it exists:
#   uint32 count
#   for each script entry (count entries):
#     script data (32 bytes: PID=4, next=4, union[8], local_var_count=4, local_var_offset=4, type=4, extra=4)
#   Then local var data: sum(local_var_count) * 4 bytes

SCRIPT_ENTRY_SIZE = 16 + 16  # 32 bytes per script entry (as per F2 source)
# Each script entry: pid(4) + next(4) + union_a(4) + union_b(4) + lvar_count(4) + lvar_offset(4) + type(4) + id_or_timer(4) = 32

TARGET_SCRIPT_IDX = 809

pos = tile_end
found_sids = []  # (SID, elev)

for elev in range(3):
    if pos + 4 > len(data): break
    count = u32(data, pos); pos += 4
    print(f"\nElevation {elev}: {count} scripts at offset {pos-4}")
    if count == 0: continue
    if count > 10000:
        print(f"  Sanity check failed (count={count}), stopping script parse")
        break

    elev_script_start = pos
    total_lvar_count = 0

    for i in range(count):
        entry_off = elev_script_start + i * 32
        if entry_off + 32 > len(data): break

        pid         = i32(data, entry_off + 0)
        next_sid    = i32(data, entry_off + 4)
        union_a     = u32(data, entry_off + 8)
        union_b     = u32(data, entry_off + 12)
        lvar_count  = u32(data, entry_off + 16)
        lvar_offset = u32(data, entry_off + 20)
        script_type = u32(data, entry_off + 24)
        script_id   = i32(data, entry_off + 28)

        # script_num = lower 24 bits of pid? or lower 16? Let's try both
        # In F2, script SID encodes the scripts.lst index differently
        # PID for scripts: high byte = type, lower 3 bytes = index? No...
        # Actually in the scripts section, pid = script_lst_index directly for critters?
        # Let's just check if pid matches our target or lower bits do
        pid_lower = pid & 0xFFFF
        pid_lower2 = pid & 0xFFFFFF

        if pid == TARGET_SCRIPT_IDX or pid_lower == TARGET_SCRIPT_IDX or pid_lower2 == TARGET_SCRIPT_IDX:
            print(f"  *** Script idx match at entry {i}: pid={pid} ({pid:#010x}) next={next_sid} "
                  f"lvar_count={lvar_count} type={script_type} script_id={script_id}")
            found_sids.append((script_id, elev))

        total_lvar_count += lvar_count

    pos = elev_script_start + count * 32 + total_lvar_count * 4
    print(f"  Scripts end at: {pos} (lvar data: {total_lvar_count} vars)")

print(f"\nFound script SIDs for RCAscort: {found_sids}")

# Now search objects section for objects with those SIDs
if not found_sids:
    print("No script entries matched index 809 — trying direct byte scan for SID in objects")
    # Just brute-force: dump all file_num 455/456 object contexts
    for target_fnum in (455, 456):
        target_bytes = struct.pack(">I", target_fnum)
        pos2 = tile_end
        while True:
            idx = data.find(target_bytes, pos2)
            if idx == -1: break
            obj_start = idx - 44
            if obj_start >= tile_end and obj_start + 92 <= len(data):
                obj_id  = u32(data, obj_start + 0)
                tile    = u32(data, obj_start + 4)
                elev    = u32(data, obj_start + 40)
                fnum    = u32(data, obj_start + 44)
                crit_i  = u32(data, obj_start + 48)
                val64   = u32(data, obj_start + 64)
                val68   = u32(data, obj_start + 68)
                if obj_id != 0 and obj_id != 0xFFFFFFFF and elev in (0,1,2) and crit_i != 0xFFFFFFFF:
                    name = valid.get(fnum, (None, f"<{fnum}>"))[1]
                    print(f"  fnum={fnum}({name}) tile={tile:#010x} elev={elev} obj_id={obj_id} "
                          f"val@+64={val64} val@+68={val68}")
            pos2 = idx + 1
