"""
Insert a new enemy (critter) into a Fallout 2 .MAP file by cloning an existing
critter object already placed on that same map.

This implements the recipe verified via controlled A/B tests against real
BIS mapper edits (EXPTNL2/EXPTNL3) -- see mcp/docs/map-format.md, section
"A/B confirmation from real mapper edits". Cloning an existing critter and
only changing ObjID/tile/x/y/orientation reproduces exactly what the mapper
itself does when placing another instance of the same proto: ai_packet,
team, flags, and hit_points all come from the existing object, not guessed.

The map is parsed exactly with tools/map_objects.py (engine read order:
scripts section, then per-elevation object lists with nested inventories),
and the output is re-walked and must parse to exactly EOF before it is
written. (Rewritten 2026-12-01: the previous version located the objects
section by scanning for a total==elevation-0 count pair, found critters by
dword-scanning, only supported elevation 0, and inserted the clone straight
after the source's 128-byte record -- i.e. INSIDE the source's inventory
when it carried items -- while copying the source's inv_count.)

Scope / limitations (deliberate):
  - Only clones a critter that ALREADY exists on the target map. Placing a
    proto that isn't already present isn't supported -- values like
    ai_packet/team/flags/hit_points would have to be guessed rather than
    inherited from a real object, which is exactly the failure mode this
    tool is designed to avoid.
  - The clone goes on the same elevation as its source (any of 0-2).
  - Does NOT attach a script, and refuses to clone a scripted critter
    (that would duplicate a Scripts Section reference).
  - Inventory: by default the clone is created EMPTY (inv_count 0). Pass
    --copy-inventory to give it a byte-for-byte copy of the source's
    inventory (item ObjIDs are then duplicated; the engine and the BIS
    mapper don't enforce unique ObjIDs -- see map-format.md).
  - Writes to a new output file by default. Pass --in-place to overwrite the
    input map directly (not recommended for the live game maps -- prefer
    reviewing the output file in BIS mapper first).

Usage:
    List critters on a map (to find tiles to clone from / verify placement):
        python tools/add_map_critter.py <map_path> --list

    Clone an existing critter (at --clone-tile) to a new tile:
        python tools/add_map_critter.py <map_path> --clone-tile 12502 \\
            --new-tile 19000 --out <output_map_path>

    Optional: --elevation N (which elevation's critter at --clone-tile, if
    several), --orientation 0-5, --hit-points N, --copy-inventory,
    --game-root <Fallout 2 folder> (for proto lookups; default: guessed from
    <map_path> = <game>/data/maps/X.MAP).
"""
import argparse
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import map_objects as mo  # noqa: E402


def read_u32(data, off):
    return struct.unpack_from(">I", data, off)[0]


def read_i32(data, off):
    return struct.unpack_from(">i", data, off)[0]


def write_u32(data, off, val):
    struct.pack_into(">I", data, off, val & 0xFFFFFFFF)


def extent_end(obj):
    """Absolute offset just past an object's record AND its whole inventory."""
    end = obj["abs"] + obj["size"]
    for item in obj["inventory"]:
        end = extent_end(item)
    return end


def all_object_ids(data, objs):
    ids = set()
    def visit(o):
        ids.add(read_u32(data, o["abs"]))
        for i in o["inventory"]:
            visit(i)
    for o in objs:
        visit(o)
    return ids


def elevation_count_offsets(data, objs):
    """Absolute offsets of the total and of each elevation's count dword."""
    header_off, _ = mo.find_objects_header(data)
    offs = {"total": header_off}
    p = header_off + 4
    by_elev = {0: [], 1: [], 2: []}
    for o in objs:
        by_elev[o["elev"]].append(o)
    for elev in range(3):
        offs[elev] = p
        p += 4
        if by_elev[elev]:
            p = extent_end(by_elev[elev][-1])
    return offs


def critters(data, objs):
    out = []
    for o in objs:
        if o["ptype"] != 1:
            continue
        p = o["abs"]
        out.append(dict(obj=o, abs=p, oid=read_u32(data, p), tile=o["tile"], elev=o["elev"],
                        proto=o["proto"], sid=read_u32(data, p + 64),
                        hp=read_i32(data, p + 116), ai_packet=read_i32(data, p + 104),
                        team=read_i32(data, p + 108), inv=o["inv_count"]))
    return out


def clone_and_insert(data, objs, src, new_tile, obj_id, orientation=None, hit_points=None,
                     x=0, y=0, copy_inventory=False):
    """
    Return a new bytearray with a clone of critter `src` (a dict from
    critters()) inserted right after the source's full extent (record +
    inventory), on the same elevation. Updates the objects total and that
    elevation's count (both located before the insertion point).
    """
    o = src["obj"]
    record = bytearray(data[o["abs"]:o["abs"] + 128])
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

    end = extent_end(o)
    if copy_inventory:
        payload = record + data[o["abs"] + 128:end]
    else:
        struct.pack_into(">I", record, 72, 0)     # inv_count: the clone carries nothing
        payload = record

    offs = elevation_count_offsets(data, objs)
    assert offs["total"] < end and offs[src["elev"]] < end
    new_data = bytearray(data[:end]) + payload + bytearray(data[end:])
    write_u32(new_data, offs["total"], read_u32(new_data, offs["total"]) + 1)
    write_u32(new_data, offs[src["elev"]], read_u32(new_data, offs[src["elev"]]) + 1)
    return new_data


def load(args):
    path = Path(args.map_path)
    data = bytearray(path.read_bytes())
    game_root = Path(args.game_root) if args.game_root else path.resolve().parent.parent.parent
    sources = mo.default_sources(game_root)
    objs = mo.walk_map_objects(dat_paths=sources, data=bytes(data))
    return path, data, sources, objs


def cmd_list(args):
    _path, data, _sources, objs = load(args)
    header_off, _ = mo.find_objects_header(data)
    print(f"Objects-section header at absolute offset {header_off}; {len(objs)} top-level objects")
    cs = critters(data, objs)
    print(f"{len(cs)} critters:\n")
    print(f"{'abs':>7}  {'ObjID':>5}  {'tile':>6}  elev  {'proto':>5}  {'hp':>4}  "
          f"{'ai_pkt':>6}  team  inv  sid")
    for c in sorted(cs, key=lambda h: (h['elev'], h['tile'])):
        print(f"{c['abs']:>7}  {c['oid']:>5}  {c['tile']:>6}  {c['elev']:>4}  "
              f"{c['proto']:>5}  {c['hp']:>4}  {c['ai_packet']:>6}  {c['team']:>4}  "
              f"{c['inv']:>3}  {c['sid']:#010x}")


def cmd_add(args):
    src_path, data, sources, objs = load(args)
    cs = critters(data, objs)

    matches = [c for c in cs if c['tile'] == args.clone_tile
               and (args.elevation is None or c['elev'] == args.elevation)]
    if not matches:
        sys.exit(f"ERROR: no critter found at tile {args.clone_tile}"
                 f"{'' if args.elevation is None else f' on elevation {args.elevation}'}. "
                 f"Use --list to see options.")
    if len(matches) > 1:
        sys.exit(f"ERROR: {len(matches)} critters at tile {args.clone_tile} "
                 f"(elevations {sorted(c['elev'] for c in matches)}); pass --elevation.")
    match = matches[0]
    if match['sid'] != 0xFFFFFFFF:
        sys.exit(f"ERROR: clone source at tile {args.clone_tile} is a SCRIPTED critter "
                 f"(sid={match['sid']:#010x}). Cloning it would duplicate a Scripts Section "
                 f"reference, which is not part of the verified recipe -- this tool only "
                 f"supports cloning unscripted critters. Pick a different --clone-tile.")
    if not 0 <= args.new_tile < 40000:
        sys.exit(f"ERROR: tile {args.new_tile} is outside 0-39999.")

    same_elev_tiles = {c['tile'] for c in cs if c['elev'] == match['elev']}
    if args.new_tile in same_elev_tiles:
        print(f"WARNING: tile {args.new_tile} already has a critter on it "
              f"(placement will overlap).", file=sys.stderr)

    existing_ids = all_object_ids(data, objs)
    new_obj_id = args.obj_id if args.obj_id is not None else max(
        (i for i in existing_ids if i < 18000), default=0) + 1
    if new_obj_id in existing_ids:
        print(f"WARNING: requested ObjID {new_obj_id} is already in use elsewhere on "
              f"this map (not required-unique by the engine, but unusual).", file=sys.stderr)
    if match['inv'] and not args.copy_inventory:
        print(f"NOTE: the source carries {match['inv']} inventory stack(s); the clone is "
              f"created empty. Pass --copy-inventory to copy them.", file=sys.stderr)

    new_data = clone_and_insert(
        data, objs, match, args.new_tile, new_obj_id,
        orientation=args.orientation, hit_points=args.hit_points,
        x=args.x, y=args.y, copy_inventory=args.copy_inventory,
    )

    # Self-check: the result must parse exactly, with one more critter.
    new_objs = mo.walk_map_objects(dat_paths=sources, data=bytes(new_data))
    assert len(new_objs) == len(objs) + 1, "object count did not grow by one"
    placed = [o for o in new_objs if o["ptype"] == 1 and o["tile"] == args.new_tile
              and o["elev"] == match["elev"] and read_u32(new_data, o["abs"]) == new_obj_id]
    assert len(placed) == 1, "new critter not found after re-walk"

    out_path = src_path if args.in_place else Path(args.out)
    if args.in_place:
        print(f"Overwriting {out_path} in place.")
    out_path.write_bytes(new_data)

    print(f"Cloned critter (proto {match['proto']}, from tile {match['tile']}, elevation "
          f"{match['elev']}) -> new tile {args.new_tile}, ObjID {new_obj_id}, inherited "
          f"hp={match['hp']} ai_packet={match['ai_packet']} team={match['team']}, "
          f"inventory {'copied' if args.copy_inventory else 'empty'}"
          + (f", hit_points override={args.hit_points}" if args.hit_points is not None else "")
          + (f", orientation override={args.orientation}" if args.orientation is not None else ""))
    print(f"Wrote {len(new_data)} bytes to {out_path} "
          f"(was {len(data)}, delta {len(new_data) - len(data):+d}); re-walk OK")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("map_path", help="Path to the .MAP file")
    ap.add_argument("--list", action="store_true", help="List all critters on the map and exit")
    ap.add_argument("--clone-tile", type=int, help="Tile of the existing critter to clone")
    ap.add_argument("--elevation", type=int, default=None, choices=range(3),
                    help="Elevation of the critter at --clone-tile (only needed if ambiguous)")
    ap.add_argument("--new-tile", type=int, help="Tile to place the new critter at")
    ap.add_argument("--out", help="Output map path (required unless --in-place)")
    ap.add_argument("--in-place", action="store_true", help="Overwrite the input map directly")
    ap.add_argument("--obj-id", type=int, default=None, help="Override the new object's ObjID (default: max existing + 1)")
    ap.add_argument("--orientation", type=int, default=None, choices=range(6), help="Override orientation (0-5)")
    ap.add_argument("--hit-points", type=int, default=None, help="Override starting hit points")
    ap.add_argument("--x", type=int, default=0, help="Pixel x offset within tile (default 0)")
    ap.add_argument("--y", type=int, default=0, help="Pixel y offset within tile (default 0)")
    ap.add_argument("--copy-inventory", action="store_true", help="Give the clone a copy of the source's inventory")
    ap.add_argument("--game-root", default=None, help="Fallout 2 folder for proto lookups")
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
