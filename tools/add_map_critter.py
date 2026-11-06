"""
Insert a new enemy (critter) into a Fallout 2 .MAP file by cloning an existing
critter object already placed on that same map.

This implements the recipe verified via controlled A/B tests against real
BIS mapper edits (EXPTNL2/EXPTNL3) -- see mcp/docs/map-format.md, section
"A/B confirmation from real mapper edits". Cloning an existing critter and
only changing ObjID/tile/x/y/orientation reproduces exactly what the mapper
itself does when placing another instance of the same proto: ai_packet,
team, flags, and hit_points all come from the existing object, not guessed.

Scope / limitations (deliberate):
  - Only clones a critter that ALREADY exists on the target map. Placing a
    proto that isn't already present isn't supported -- values like
    ai_packet/team/flags/hit_points would have to be guessed rather than
    inherited from a real object, which is exactly the failure mode this
    tool is designed to avoid.
  - Only supports elevation 0 (every EXPTNL map observed so far is
    single-elevation; the objects-section total/elev-0 count fields are
    incremented together, which is only correct for a single-elevation map).
  - Does NOT attach a script. Scripted-critter insertion is documented in
    map-format.md but intentionally not implemented here -- the Scripts
    Section extent-growth behavior was only verified for the "0 -> 1 critter
    scripts" case from a single sample, and this tool writes real game data.
  - Writes to a new output file by default. Pass --in-place to overwrite the
    input map directly (not recommended for the live game maps -- prefer
    reviewing the output file in BIS mapper first).

Usage:
    List critters on a map (to find tiles to clone from / verify placement):
        python tools/add_map_critter.py <map_path> --list

    Clone an existing critter (at --clone-tile) to a new tile:
        python tools/add_map_critter.py <map_path> --clone-tile 12502 \\
            --new-tile 19000 --out <output_map_path>

    Optional overrides: --orientation 0-5 (default: same as clone source),
    --hit-points N (default: same as clone source, i.e. full health).
"""
import argparse
import shutil
import struct
import sys
from pathlib import Path


def read_u32(data, off):
    return struct.unpack_from(">I", data, off)[0]


def read_i32(data, off):
    return struct.unpack_from(">i", data, off)[0]


def write_u32(data, off, val):
    struct.pack_into(">I", data, off, val & 0xFFFFFFFF)


def count_enabled_elevations(flags):
    return sum(1 for bit in (0x2, 0x4, 0x8) if not (flags & bit))


def find_objects_header(data):
    """
    Locate the objects-section header: a (total, elev0_count) dword pair
    with total == elev0_count (true for every single-elevation EXPTNL map
    observed) and a plausible object count. Returns the absolute offset of
    the 'total' dword.

    NOTE: the object immediately following the header is NOT required to
    look like a standard 88-byte item/scenery/critter record -- on the
    maps tested, the objects list can start with Wall-type objects, whose
    on-disk layout this tool has not reverse-engineered (walls are not
    needed for critter insertion). Validation therefore relies only on the
    total/elev0 count pair, which was confirmed correct across four
    independent A/B tests (see map-format.md).
    """
    num_global_vars = read_i32(data, 0x30)
    num_local_vars = read_i32(data, 0x20)
    flags = read_u32(data, 0x28)
    elev_count = count_enabled_elevations(flags)

    tile_data_end = 236 + num_global_vars * 4 + num_local_vars * 4 + elev_count * 10000 * 4
    scan_start = tile_data_end + 20  # Scripts Section is at least 20 bytes (5 zero counts)
    scan_limit = min(len(data) - 16, scan_start + 200000)

    for off in range(scan_start, scan_limit, 4):
        total = read_u32(data, off)
        e0 = read_u32(data, off + 4)
        if total == e0 and 0 < total < 5000:
            return off

    raise ValueError(
        "Could not locate the objects-section header (no total==elev0 "
        "count pair found in the scan window)."
    )


def scan_critters(data, header_off):
    """Return every genuine critter object (flags bit 0x20000000 set)."""
    hits = []
    p = header_off + 16
    end = len(data)
    while p + 128 <= end:
        pid = read_u32(data, p + 44)
        ptype = (pid >> 24) & 0xFF
        proto = pid & 0xFFFFFF
        flags = read_u32(data, p + 36)
        tile = read_u32(data, p + 4)
        elev = read_u32(data, p + 40)
        if ptype == 1 and 1 <= proto <= 2000 and (flags & 0x20000000) and tile < 40000 and elev in (0, 1, 2):
            oid = read_u32(data, p + 0)
            sid = read_u32(data, p + 64)
            hp = read_i32(data, p + 116)
            ai_packet = read_i32(data, p + 104)
            team = read_i32(data, p + 108)
            hits.append(dict(abs=p, oid=oid, tile=tile, elev=elev, proto=proto,
                              sid=sid, hp=hp, ai_packet=ai_packet, team=team))
        p += 4
    return hits


def scan_all_object_ids(data, header_off):
    """
    Broad scan across all object types (items/critters/scenery/walls/misc)
    to find every existing ObjID, so a genuinely-unused one can be picked
    for the new object. (ObjID uniqueness was empirically found to NOT be
    strictly enforced by the engine -- see map-format.md -- but there's no
    cost to keeping new IDs unique anyway.)
    """
    ids = set()
    p = header_off + 16
    end = len(data)
    while p + 88 <= end:
        pid = read_u32(data, p + 44)
        ptype = (pid >> 24) & 0xFF
        proto = pid & 0xFFFFFF
        tile = read_u32(data, p + 4)
        elev = read_u32(data, p + 40)
        if ptype in (0, 1, 2, 3, 5) and 1 <= proto <= 3000 and tile < 40000 and elev in (0, 1, 2):
            oid = read_u32(data, p + 0)
            if oid < 100000:  # discard scan artifacts (garbage ObjID values)
                ids.add(oid)
        p += 4
    return ids


def clone_and_insert(data, header_off, clone_abs, new_tile, obj_id,
                      orientation=None, hit_points=None, x=0, y=0):
    """
    Splice a clone of the critter at clone_abs (128 bytes) into the object
    stream immediately after that source object's own record, patched with
    a new ObjID/tile/x/y and (optionally) orientation/hit_points. Returns
    the new bytearray.
    """
    record = bytearray(data[clone_abs:clone_abs + 128])

    struct.pack_into(">I", record, 0, obj_id & 0xFFFFFFFF)  # ObjID
    struct.pack_into(">I", record, 4, new_tile)   # tile
    struct.pack_into(">I", record, 8, x)          # x
    struct.pack_into(">I", record, 12, y)         # y
    struct.pack_into(">I", record, 16, 0)         # sx (screen sub-offset; let engine recompute)
    struct.pack_into(">I", record, 20, 0)         # sy
    struct.pack_into(">I", record, 24, 0)         # frame
    if orientation is not None:
        struct.pack_into(">I", record, 28, orientation)
    if hit_points is not None:
        struct.pack_into(">i", record, 116, hit_points)

    insert_at = clone_abs + 128
    new_data = bytearray(data[:insert_at]) + record + bytearray(data[insert_at:])

    # Update objects-section header: total (header_off) and elevation-0
    # mirror (header_off+4). Both live *before* insert_at, so their absolute
    # offsets are unaffected by the splice.
    total = read_u32(new_data, header_off)
    write_u32(new_data, header_off, total + 1)
    e0 = read_u32(new_data, header_off + 4)
    write_u32(new_data, header_off + 4, e0 + 1)

    return new_data


def cmd_list(args):
    data = Path(args.map_path).read_bytes()
    header_off = find_objects_header(data)
    print(f"Objects-section header at absolute offset {header_off}")
    critters = scan_critters(data, header_off)
    print(f"{len(critters)} genuine critters found:\n")
    print(f"{'abs':>7}  {'ObjID':>5}  {'tile':>6}  elev  {'proto':>5}  {'hp':>4}  "
          f"{'ai_pkt':>6}  team  sid")
    for c in sorted(critters, key=lambda h: h['tile']):
        print(f"{c['abs']:>7}  {c['oid']:>5}  {c['tile']:>6}  {c['elev']:>4}  "
              f"{c['proto']:>5}  {c['hp']:>4}  {c['ai_packet']:>6}  {c['team']:>4}  "
              f"{c['sid']:#010x}")


def cmd_add(args):
    src_path = Path(args.map_path)
    data = bytearray(src_path.read_bytes())
    header_off = find_objects_header(data)
    critters = scan_critters(data, header_off)

    match = next((c for c in critters if c['tile'] == args.clone_tile), None)
    if match is None:
        print(f"ERROR: no critter found at tile {args.clone_tile}. Use --list to see options.",
              file=sys.stderr)
        sys.exit(1)
    if match['elev'] != 0:
        print(f"ERROR: clone source is on elevation {match['elev']}, only elevation 0 "
              f"is supported by this tool.", file=sys.stderr)
        sys.exit(1)
    if match['sid'] != 0xFFFFFFFF:
        print(f"ERROR: clone source at tile {args.clone_tile} is a SCRIPTED critter "
              f"(sid={match['sid']:#010x}). Cloning it would duplicate a Scripts Section "
              f"reference, which is not part of the verified recipe -- this tool only "
              f"supports cloning unscripted critters. Pick a different --clone-tile.",
              file=sys.stderr)
        sys.exit(1)

    existing_tiles = {c['tile'] for c in critters}
    if args.new_tile in existing_tiles:
        print(f"WARNING: tile {args.new_tile} already has a critter on it "
              f"(placement will overlap).", file=sys.stderr)

    existing_ids = scan_all_object_ids(data, header_off)
    new_obj_id = args.obj_id if args.obj_id is not None else max(existing_ids, default=0) + 1
    if new_obj_id in existing_ids:
        print(f"WARNING: requested ObjID {new_obj_id} is already in use elsewhere on "
              f"this map (not required-unique by the engine, but unusual).", file=sys.stderr)

    new_data = clone_and_insert(
        data, header_off, match['abs'], args.new_tile, new_obj_id,
        orientation=args.orientation, hit_points=args.hit_points,
        x=args.x, y=args.y,
    )

    out_path = src_path if args.in_place else Path(args.out)
    if args.in_place:
        print(f"Overwriting {out_path} in place.")
    out_path.write_bytes(new_data)

    print(f"Cloned critter (proto {match['proto']}, from tile {match['tile']}) "
          f"-> new tile {args.new_tile}, ObjID {new_obj_id}, inherited hp={match['hp']} "
          f"ai_packet={match['ai_packet']} team={match['team']}"
          + (f", hit_points override={args.hit_points}" if args.hit_points is not None else "")
          + (f", orientation override={args.orientation}" if args.orientation is not None else ""))
    print(f"Wrote {len(new_data)} bytes to {out_path} "
          f"(was {len(data)}, delta {len(new_data) - len(data):+d})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("map_path", help="Path to the .MAP file")
    ap.add_argument("--list", action="store_true", help="List all critters on the map and exit")
    ap.add_argument("--clone-tile", type=int, help="Tile of the existing critter to clone")
    ap.add_argument("--new-tile", type=int, help="Tile to place the new critter at")
    ap.add_argument("--out", help="Output map path (required unless --in-place)")
    ap.add_argument("--in-place", action="store_true", help="Overwrite the input map directly")
    ap.add_argument("--obj-id", type=int, default=None, help="Override the new object's ObjID (default: max existing + 1)")
    ap.add_argument("--orientation", type=int, default=None, choices=range(6), help="Override orientation (0-5)")
    ap.add_argument("--hit-points", type=int, default=None, help="Override starting hit points")
    ap.add_argument("--x", type=int, default=0, help="Pixel x offset within tile (default 0)")
    ap.add_argument("--y", type=int, default=0, help="Pixel y offset within tile (default 0)")
    args = ap.parse_args()

    if args.list:
        cmd_list(args)
        return

    if args.clone_tile is None or args.new_tile is None:
        ap.error("--clone-tile and --new-tile are required unless --list is given")
    if not args.in_place and not args.out:
        ap.error("--out is required unless --in-place is given")

    cmd_add(args)


if __name__ == "__main__":
    main()
