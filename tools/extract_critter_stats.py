"""
Extract critter combat stats from master.dat critter protos.

Critter proto layout (big-endian), empirically verified:
  Common header (44 bytes = 11 fields):
    0:  PID          4:  TextID      8:  FrmID
   12:  LightDist   16:  LightInt   20:  Flags
   24:  ExtFlags    28:  ScriptID   32:  (script ext)
   36:  AI_packet   40:  TeamID
  Critter-specific:
   44:  critter_flags
   48:  base_stats[0..34] — STAT_COUNT=35, 4 bytes each
         0=ST  1=PE  2=EN  3=CH  4=IN  5=AG  6=LK
         7=MaxHP  8=MaxAP  9=AC  10=UnarmedDmg  11=MeleeDmg  12=CarryWt
         13=Sequence  14=HealRate  15=CritChance  16=CritHitMod
         17..23=DT(norm,laser,fire,plasma,elec,emp,explo)
         24..30=DR(norm,laser,fire,plasma,elec,emp,explo)
         31=Radiation  32=Poison  33=Age  34=Gender
  188:  bonus_stats[35] (same layout as base_stats)
  328:  skills[18] (4 bytes each)
  400:  body_type   404: experience   408: kill_type   412: gender
  Total: 416 bytes
  Verified: Sequence == 2×PE, MaxAP == 5+AG//2 across Radscorpion/Deathclaw/Super Mutant
"""
import struct
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from install import read_file_from_dat

MASTER_DAT = Path(r"C:\git\f2Mod\F2Modding\Fallout 2\master.dat")
OUT_CSV    = Path(__file__).parent / "critter_stats.csv"

STAT_NAMES = [
    "ST","PE","EN","CH","IN","AG","LK",
    "MaxHP","MaxAP","AC",
    "UnarmedDmg","MeleeDmg","CarryWt",
    "Sequence","HealRate","CritChance","CritHitMod",
    "DT_norm","DT_laser","DT_fire","DT_plasma","DT_elec","DT_emp","DT_explo",
    "DR_norm","DR_laser","DR_fire","DR_plasma","DR_elec","DR_emp","DR_explo",
    "Radiation","Poison","Age","Gender",
]
STAT_COUNT = len(STAT_NAMES)  # 35
BASE_STAT_OFFSET = 48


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
    import re
    text = raw.decode("latin-1")
    return {int(m[0]): m[1] for m in re.findall(r'\{(\d+)\}\{[^}]*\}\{([^}]*)\}', text)}


def read_master(path):
    return read_file_from_dat(str(MASTER_DAT), path)


def main():
    msg_raw = read_master(r"text\english\game\pro_crit.msg")
    crit_msg = parse_msg(msg_raw)

    crit_files = list_files_in_dat(str(MASTER_DAT), "proto\\critters\\")
    rows = []
    for path in sorted(crit_files):
        fname = path.split("\\")[-1]
        if not fname.lower().endswith(".pro"):
            continue
        try:
            file_num = int(fname[:-4])
        except ValueError:
            continue

        raw = read_master(path)
        if raw is None:
            continue

        pid_val  = struct.unpack_from(">I", raw, 0)[0]
        text_id  = struct.unpack_from(">I", raw, 4)[0]
        name     = crit_msg.get(text_id, f"proto_{file_num}")

        # Parse base_stats[35] at offset 36
        min_needed = BASE_STAT_OFFSET + STAT_COUNT * 4
        if len(raw) < min_needed:
            continue

        stats = {}
        for i, sname in enumerate(STAT_NAMES):
            val = struct.unpack_from(">i", raw, BASE_STAT_OFFSET + i * 4)[0]
            stats[sname] = val

        row = {"file_num": file_num, "pid": pid_val, "name": name, "proto_size": len(raw)}
        row.update(stats)
        rows.append(row)

    rows.sort(key=lambda r: r["file_num"])

    fieldnames = ["file_num", "pid", "name", "proto_size"] + STAT_NAMES
    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    print(f"Wrote {len(rows)} critters to {OUT_CSV}")

    # Print a few known critters for format verification
    known = {5: "Radscorpion", 7: "Deathclaw", 119: "Super Mutant", 120: "Powerful Mutant"}
    print("\n--- Spot check (verify offsets are correct) ---")
    for r in rows:
        if r["file_num"] in known:
            print(f"\n{r['file_num']:3d} {r['name']} (size={r['proto_size']})")
            for s in ["ST","PE","EN","CH","IN","AG","LK","MaxHP","AC","MeleeDmg","DT_norm","DR_norm"]:
                print(f"  {s:12s} = {r[s]}")


if __name__ == "__main__":
    main()
