"""
List unique proto IDs placed in a Fallout 2 map, grouped by type.

Usage:
    python tools/list_map_protos.py <MAP_NAME_OR_PATH> [type_filter]

    MAP_NAME_OR_PATH   map name (e.g. VAULT13) or path to a .MAP file
    type_filter        optional: scenery, items, critters, walls (default: all)

Searches master.dat first, then data/maps/ (so it prefers vanilla protos).

Examples:
    python tools/list_map_protos.py VAULT13 scenery
    python tools/list_map_protos.py NCR
    python tools/list_map_protos.py "C:/path/to/MYMAP.MAP"
"""
import struct, zlib, re, csv, sys
from pathlib import Path
from collections import defaultdict, Counter

GAME       = Path(r"C:\git\f2Mod\F2Modding\Fallout 2")
DATA_MAPS  = GAME / "data" / "maps"
MASTER_DAT = GAME / "master.dat"
TOOLS_DIR  = Path(__file__).parent

TYPE_NAMES  = {0: "items", 1: "critters", 2: "scenery", 3: "walls", 5: "misc"}
CSV_FILES   = {
    0: TOOLS_DIR / "items.csv",
    1: TOOLS_DIR / "critters.csv",
    2: TOOLS_DIR / "scenery.csv",
}


def read_dat_file(dat_path, internal_path):
    target = internal_path.replace("/", "\\").lower()
    with open(dat_path, "rb") as fh:
        fh.seek(-8, 2)
        tree_size, dat_size = struct.unpack("<II", fh.read(8))
        fh.seek(dat_size - tree_size - 8)
        tree = fh.read(tree_size)
    pos = 4
    while pos < len(tree):
        nl = struct.unpack_from("<I", tree, pos)[0]; pos += 4
        name = tree[pos:pos+nl].decode("latin-1"); pos += nl
        comp = tree[pos]; pos += 1
        unc, packed, offset = struct.unpack_from("<III", tree, pos); pos += 12
        if name.replace("/", "\\").lower() == target:
            with open(dat_path, "rb") as fh:
                fh.seek(offset)
                raw = fh.read(packed)
            return zlib.decompress(raw) if comp else raw
    return None


def load_map_data(name_or_path):
    p = Path(name_or_path)
    if p.exists():
        return p.read_bytes(), str(p)
    stem = p.stem.upper()
    # Try master.dat first (canonical vanilla source)
    if MASTER_DAT.exists():
        data = read_dat_file(MASTER_DAT, f"maps\\{stem}.MAP")
        if data:
            return data, f"master.dat:maps\\{stem}.MAP"
    # Fall back to data/maps/
    for candidate in [DATA_MAPS / f"{stem}.MAP", DATA_MAPS / f"{stem}.map"]:
        if candidate.exists():
            return candidate.read_bytes(), str(candidate)
    return None, None


def load_name_lookup():
    """Build {internal_pid: name} from CSV files."""
    lookup = {}
    for obj_type, csv_path in CSV_FILES.items():
        if not csv_path.exists():
            continue
        with open(csv_path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                pid  = int(row["internal_pid"])
                name = row["name"]
                lookup[pid] = name
    return lookup


def count_enabled_elevations(flags):
    return sum(1 for bit in [0x2, 0x4, 0x8] if not (flags & bit))


def find_objects_section(data):
    """Find the start of the objects section by scanning for its header."""
    num_global_vars = struct.unpack_from(">i", data, 0x30)[0]
    num_local_vars  = struct.unpack_from(">i", data, 0x20)[0]
    flags           = struct.unpack_from(">I", data, 0x28)[0]
    elev_count      = count_enabled_elevations(flags)
    # Skip header + vars + tile data (4 bytes per tile: floor+roof packed)
    scan_start = 236 + num_global_vars * 4 + num_local_vars * 4 + elev_count * 10000 * 4

    # Scan for [total, e0, e1, e2] header where total==0 or total==sum,
    # and sum is a plausible object count (> 10), all values fit.
    # Then validate by checking first 3 objects have known-valid PIDs.
    known = load_name_lookup()

    for pos in range(scan_start, len(data) - 16, 4):
        t  = struct.unpack_from(">I", data, pos)[0]
        e0 = struct.unpack_from(">I", data, pos + 4)[0]
        e1 = struct.unpack_from(">I", data, pos + 8)[0]
        e2 = struct.unpack_from(">I", data, pos + 12)[0]
        obj_sum = e0 + e1 + e2
        if not (t < 5000 and e0 < 3000 and e1 < 3000 and e2 < 3000
                and obj_sum > 10 and (t == 0 or t == obj_sum)):
            continue
        # Validate: scan first 200 dwords after header for at least 2 known PIDs
        start = pos + 16
        hits = 0
        for k in range(200):
            off = start + k * 4
            if off + 4 > len(data):
                break
            val = struct.unpack_from(">I", data, off)[0]
            if val in known:
                hits += 1
        if hits >= 2:
            return pos

    raise ValueError("Could not locate objects section in map data")


def collect_pids(data, obj_start, known):
    """
    Scan objects section for all known PIDs.
    Cross-referencing with the CSV lookup eliminates false positives
    without requiring exact object-size arithmetic.
    """
    counts = Counter()
    end = len(data) - 4
    pos = obj_start + 16  # skip the 4-dword header
    while pos <= end:
        val = struct.unpack_from(">I", data, pos)[0]
        if val in known:
            counts[val] += 1
        pos += 4
    return counts


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    type_filter = sys.argv[2].lower() if len(sys.argv) > 2 else ""

    data, source = load_map_data(sys.argv[1])
    if data is None:
        print(f"ERROR: map not found: {sys.argv[1]}")
        sys.exit(1)
    print(f"Map: {source}")

    names = load_name_lookup()

    try:
        obj_start = find_objects_section(data)
    except ValueError as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    counts = collect_pids(data, obj_start, names)

    by_type = defaultdict(list)
    for pid, count in counts.items():
        obj_type = (pid >> 24) & 0xFF
        by_type[obj_type].append((pid, count))

    printed_any = False
    for obj_type in [2, 0, 1, 3, 5]:
        type_label = TYPE_NAMES.get(obj_type, str(obj_type))
        if type_filter and not type_label.startswith(type_filter):
            continue
        entries = by_type.get(obj_type, [])
        if not entries:
            continue
        printed_any = True
        print(f"\n{type_label.upper()}  ({len(entries)} unique)")
        print(f"  {'proto_id':>8}  {'count':>5}  name")
        print(f"  {'-'*8}  {'-'*5}  {'-'*34}")
        for pid, count in sorted(entries, key=lambda x: x[0] & 0xFFFFFF):
            proto_id = pid & 0xFFFFFF
            name     = names.get(pid, "<unknown>")
            print(f"  {proto_id:>8}  {count:>5}  {name}")

    if not printed_any:
        print("No known objects found (or type filter matched nothing).")


if __name__ == "__main__":
    main()
