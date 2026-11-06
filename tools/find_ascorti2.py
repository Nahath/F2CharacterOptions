import struct, sys, re
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from install import read_file_from_dat

MASTER = r"F2Modding\Fallout 2\master.dat"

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
target = struct.pack(">I", 809)
offsets = []
pos = 0
while True:
    idx = data.find(target, pos)
    if idx == -1: break
    offsets.append(idx)
    pos = idx + 1

print(f"REDDOWN.MAP: {len(data)} bytes, {len(offsets)} occurrences of 809")

for hit in offsets:
    print(f"\n=== 809 at file offset {hit} (0x{hit:06X}) ===")
    # Raw bytes around the hit
    ctx_start = max(0, hit - 80)
    print(f"  Raw bytes [{hit-80}..{hit+12}]:")
    chunk = data[ctx_start:hit+12]
    hex_str = " ".join(f"{b:02X}" for b in chunk)
    print(f"  {hex_str}")

    # Try interpreting as obj+64 (script_pid) or obj+68 (script_id)
    for sid_offset in (64, 68):
        obj_start = hit - sid_offset
        if obj_start < 0 or obj_start + 92 > len(data):
            continue
        obj_id  = struct.unpack_from(">I", data, obj_start +  0)[0]
        tile    = struct.unpack_from(">I", data, obj_start +  4)[0]
        elev    = struct.unpack_from(">I", data, obj_start + 40)[0]
        fnum    = struct.unpack_from(">I", data, obj_start + 44)[0]
        crit_i  = struct.unpack_from(">I", data, obj_start + 48)[0]
        spid    = struct.unpack_from(">I", data, obj_start + 64)[0]
        sid     = struct.unpack_from(">I", data, obj_start + 68)[0]
        crit_name = valid.get(fnum, (None, None))[1]
        is_critter = fnum in valid
        tile_s = f"0x{tile:08X}" if tile >= 40000 else str(tile)
        print(f"  [obj+{sid_offset}=809] obj_id={obj_id:#010x} tile={tile_s} elev={elev} "
              f"fnum={fnum}{'('+crit_name+')' if is_critter else '(NOT critter)'} "
              f"critter_idx={crit_i:#010x} script_pid={spid} script_id={sid}")
