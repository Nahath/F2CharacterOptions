"""
Extract all items, critters, and static NPC placements from master.dat.

Outputs:
  tools/items.csv     — file_num, internal_pid, name, type  (all item protos)
  tools/critters.csv  — file_num, internal_pid, name        (all critter protos — use to look up NPCs by name)
  tools/npcs.csv      — file_num, internal_pid, name, map   (statically placed critters; one row per proto per map)

Note: Many named NPCs (Salvatore, Doc Andrew, etc.) are script-held (tile=0xFFFFFFFF) and do not
appear in npcs.csv.  Use critters.csv to find their file_num by name, then use the steal-only
item system targeting that file_num.
"""
import re
import struct
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from install import read_file_from_dat

MASTER_DAT    = Path(r"C:\git\f2Mod\F2Modding\Fallout 2\master.dat")
OUT_ITEMS     = Path(__file__).parent / "items.csv"
OUT_CRITTERS  = Path(__file__).parent / "critters.csv"
OUT_NPCS      = Path(__file__).parent / "npcs.csv"

ITEM_TYPES = {0: "Armor", 1: "Container", 2: "Drug", 3: "Weapon", 4: "Ammo", 5: "Misc", 6: "Key"}


def list_files_in_dat(dat_path, prefix):
    """Return all internal paths in a DAT2 archive whose names start with prefix (case-insensitive)."""
    prefix = prefix.replace("/", "\\").lower()
    result = []
    with open(dat_path, "rb") as fh:
        fh.seek(-8, 2)
        tree_size, dat_size = struct.unpack("<II", fh.read(8))
        fh.seek(dat_size - tree_size - 8)
        tree = fh.read(tree_size)
        pos = 4  # skip file_count uint32
        while pos < len(tree):
            name_len = struct.unpack_from("<I", tree, pos)[0]; pos += 4
            name = tree[pos:pos + name_len].decode("latin-1"); pos += name_len
            pos += 1 + 12  # compression byte + uncompressed_size + packed_size + offset
            if name.lower().startswith(prefix):
                result.append(name)
    return result


def parse_msg(raw):
    """Parse .msg bytes into {msg_id: text}."""
    text = raw.decode("latin-1")
    return {int(m[0]): m[1] for m in re.findall(r'\{(\d+)\}\{[^}]*\}\{([^}]*)\}', text)}


def read_master(internal_path):
    return read_file_from_dat(str(MASTER_DAT), internal_path)


# ── Items ─────────────────────────────────────────────────────────────────────

def extract_items():
    print("Extracting items...")

    msg_raw = read_master(r"text\english\game\pro_item.msg")
    if msg_raw is None:
        print("  ERROR: pro_item.msg not found in master.dat")
        return
    item_msg = parse_msg(msg_raw)

    item_files = list_files_in_dat(str(MASTER_DAT), "proto\\items\\")
    rows = []
    for path in sorted(item_files):
        fname = path.split("\\")[-1]
        if not fname.lower().endswith(".pro"):
            continue
        try:
            file_num = int(fname[:-4])
        except ValueError:
            continue

        raw = read_master(path)
        if raw is None or len(raw) < 36:
            continue

        internal_pid = struct.unpack_from(">I", raw, 0)[0]
        text_id      = struct.unpack_from(">I", raw, 4)[0]
        item_type    = struct.unpack_from(">I", raw, 32)[0]

        name      = item_msg.get(text_id, "")
        type_name = ITEM_TYPES.get(item_type, str(item_type))
        rows.append([file_num, internal_pid, name, type_name])

    rows.sort(key=lambda r: r[0])
    with open(OUT_ITEMS, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file_num", "internal_pid", "name", "type"])
        w.writerows(rows)
    print(f"  {len(rows)} items -> {OUT_ITEMS}")


# ── NPCs ──────────────────────────────────────────────────────────────────────

def extract_npcs():
    print("Extracting NPCs...")

    msg_raw = read_master(r"text\english\game\pro_crit.msg")
    if msg_raw is None:
        print("  ERROR: pro_crit.msg not found in master.dat")
        return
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
        raw = read_master(path)
        if raw is None or len(raw) < 8:
            continue
        internal_pid = struct.unpack_from(">I", raw, 0)[0]
        text_id      = struct.unpack_from(">I", raw, 4)[0]
        name = crit_msg.get(text_id, "")
        valid[file_num] = (internal_pid, name)

    print(f"  {len(valid)} critter protos")

    map_files = list_files_in_dat(str(MASTER_DAT), "maps\\")
    print(f"  {len(map_files)} map files")

    seen = set()   # (file_num, map_name) — one row per proto per map
    rows = []

    for map_path in sorted(map_files):
        if not map_path.lower().endswith(".map"):
            continue
        map_name = map_path.split("\\")[-1].upper()
        data = read_master(map_path)
        if data is None:
            continue

        n = len(data)
        # Scan every 4-byte aligned position for a valid critter proto_pid.
        # proto_pid lives at object_header_start + 44, so object header would
        # start at i - 44.  Validate tile (+4), elevation (+40), critter_idx (+48).
        for i in range(44, n - 44, 4):
            fnum = struct.unpack_from(">I", data, i)[0]
            if fnum not in valid:
                continue

            obj_start = i - 44
            if obj_start + 88 > n:
                continue

            obj_id      = struct.unpack_from(">I", data, obj_start +  0)[0]
            tile        = struct.unpack_from(">I", data, obj_start +  4)[0]
            elevation   = struct.unpack_from(">I", data, obj_start + 40)[0]
            critter_idx = struct.unpack_from(">I", data, obj_start + 48)[0]

            # Validate: real ObjID, on-map tile, valid elevation, critter marker present
            if obj_id == 0 or obj_id == 0xFFFFFFFF:
                continue
            if tile >= 40000:          # 0xFFFFFFFF (in-inventory) also caught here
                continue
            if elevation not in (0, 1, 2):
                continue
            if critter_idx == 0xFFFFFFFF:  # non-critter objects have this marker
                continue

            key = (fnum, map_name)
            if key in seen:
                continue
            seen.add(key)
            internal_pid, name = valid[fnum]
            rows.append([fnum, internal_pid, name, map_name])

    rows.sort(key=lambda r: (r[3], r[0]))
    with open(OUT_NPCS, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file_num", "internal_pid", "name", "map"])
        w.writerows(rows)
    print(f"  {len(rows)} NPC placements -> {OUT_NPCS}")


# ── Critters (all protos, no map scan) ───────────────────────────────────────

def extract_critters():
    """Output every critter proto with its name — use to look up any NPC by name."""
    print("Extracting critters...")

    msg_raw = read_master(r"text\english\game\pro_crit.msg")
    if msg_raw is None:
        print("  ERROR: pro_crit.msg not found in master.dat")
        return
    crit_msg = parse_msg(msg_raw)

    crit_files = list_files_in_dat(str(MASTER_DAT), "proto/critters")
    rows = []
    for path in sorted(crit_files):
        fname = path.replace("\\", "/").split("/")[-1]
        if not fname.lower().endswith(".pro"):
            continue
        try:
            file_num = int(fname[:-4])
        except ValueError:
            continue
        raw = read_master(path)
        if raw is None or len(raw) < 8:
            continue
        internal_pid = struct.unpack_from(">I", raw, 0)[0]
        text_id      = struct.unpack_from(">I", raw, 4)[0]
        name = crit_msg.get(text_id, "")
        rows.append([file_num, internal_pid, name])

    rows.sort(key=lambda r: r[0])
    with open(OUT_CRITTERS, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file_num", "internal_pid", "name"])
        w.writerows(rows)
    print(f"  {len(rows)} critter protos -> {OUT_CRITTERS}")


# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    if not MASTER_DAT.exists():
        print(f"ERROR: master.dat not found at {MASTER_DAT}")
        sys.exit(1)
    extract_items()
    extract_critters()
    extract_npcs()
    print("Done.")
