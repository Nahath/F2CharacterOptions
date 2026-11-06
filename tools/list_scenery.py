"""
List all scenery protos from master.dat with their names.

Usage:
    python tools/list_scenery.py [filter]

    filter   optional case-insensitive substring; only matching rows are shown

Output columns: file_num, internal_pid, name

Also writes tools/scenery.csv for persistent reference.
"""
import re
import struct
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from install import read_file_from_dat

MASTER_DAT = Path(r"C:\git\f2Mod\F2Modding\Fallout 2\master.dat")
OUT_CSV    = Path(__file__).parent / "scenery.csv"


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


def parse_msg(raw):
    text = raw.decode("latin-1")
    return {int(m[0]): m[1] for m in re.findall(r'\{(\d+)\}\{[^}]*\}\{([^}]*)\}', text)}


def read_master(internal_path):
    return read_file_from_dat(str(MASTER_DAT), internal_path)


def extract_scenery():
    msg_raw = read_master(r"text\english\game\pro_scen.msg")
    if msg_raw is None:
        print("ERROR: pro_scen.msg not found in master.dat")
        sys.exit(1)
    scen_msg = parse_msg(msg_raw)

    scen_files = list_files_in_dat(str(MASTER_DAT), "proto\\SCENERY\\")
    rows = []
    for path in sorted(scen_files):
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
        name = scen_msg.get(text_id, f"<no name, text_id={text_id}>")
        rows.append([file_num, internal_pid, name])

    rows.sort(key=lambda r: r[0])
    return rows


def main():
    if not MASTER_DAT.exists():
        print(f"ERROR: master.dat not found at {MASTER_DAT}")
        sys.exit(1)

    rows = extract_scenery()

    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file_num", "internal_pid", "name"])
        w.writerows(rows)

    filt = sys.argv[1].lower() if len(sys.argv) > 1 else ""
    display = [r for r in rows if filt in r[2].lower()] if filt else rows

    print(f"{'file_num':>8}  {'internal_pid':>12}  name")
    print("-" * 60)
    for file_num, internal_pid, name in display:
        print(f"{file_num:>8}  {internal_pid:>12}  {name}")
    print()
    if filt:
        print(f"{len(display)} match(es) for '{filt}' (of {len(rows)} total scenery protos)")
    else:
        print(f"{len(rows)} scenery protos -> {OUT_CSV}")


if __name__ == "__main__":
    main()
