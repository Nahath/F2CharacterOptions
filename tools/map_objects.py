"""map_objects.py — Fully sequential Fallout 2 .MAP objects-section walker,
plus the verified tile <-> screen-position geometry needed to answer spatial
questions ("which object is furthest left/right/top/bottom") without a
screenshot.

Everything here was derived and cross-validated during the EXPTNL2 corridor
extension (see F2Modding/CURRENT_SESSION.md and mcp/docs/map-geometry.md for
the full research writeup). Two independent sources agree on every formula
used below:
  - fodev.net's MAP File Format spec (community reverse-engineering doc)
  - fallout2-ce's decompiled/reimplemented engine source (tile.cc, map.cc)
    https://github.com/alexbatalov/fallout2-ce

Do NOT use the old heuristic dword-scan approach (scanning every 4 bytes for
a plausible-looking record) for anything beyond a quick critter check --
walk_map_objects() below is exact and self-validating (it must consume
exactly `total_objects` records and land within a few bytes of EOF).
"""

import struct
import zlib
from pathlib import Path

# ── Low-level DAT2 reading (needed to look up item/scenery proto subtypes) ──

def read_dat(dat_path, internal_path: str):
    """Extract a single file from a Fallout 2 DAT2 archive. Returns bytes or None."""
    target = internal_path.replace("/", "\\").lower()
    dat_path = Path(dat_path)
    if not dat_path.exists():
        return None
    with open(dat_path, "rb") as fh:
        fh.seek(-8, 2)
        tree_size, dat_size = struct.unpack("<II", fh.read(8))
        fh.seek(dat_size - tree_size - 8)
        tree = fh.read(tree_size)
    pos = 4
    while pos < len(tree):
        nl = struct.unpack_from("<I", tree, pos)[0]; pos += 4
        name = tree[pos:pos + nl].decode("latin-1").lower(); pos += nl
        comp = tree[pos]; pos += 1
        _unc, packed, offset = struct.unpack_from("<III", tree, pos); pos += 12
        if name.replace("/", "\\") == target:
            with open(dat_path, "rb") as fh:
                fh.seek(offset)
                raw = fh.read(packed)
            return zlib.decompress(raw) if comp else raw
    return None


def read_u32(data, off): return struct.unpack_from(">I", data, off)[0]
def read_i32(data, off): return struct.unpack_from(">i", data, off)[0]


# ── Objects-section header location ──────────────────────────────────────────

def count_enabled_elevations(flags: int) -> int:
    """Bits 0x2/0x4/0x8 in the map header flags mean 'this elevation is
    ABSENT' when set. Returns how many of the 3 elevations actually have
    tile data stored."""
    return sum(1 for bit in (0x2, 0x4, 0x8) if not (flags & bit))


def find_objects_header(data: bytes):
    """
    Locate the objects-section header's absolute offset.

    Layout: [total_object_count][elevation-0 object count][elevation-0
    objects...][elevation-1 count][elevation-1 objects...][elevation-2
    count][elevation-2 objects...] -- BUT only present elevations get a
    count+object-list at all. For the common single-elevation case (only
    elevation 0 present, which is every EXPTNL* map and most small maps),
    the header is just 2 dwords (8 bytes): (total, e0), with total==e0,
    immediately followed by the objects. This was empirically confirmed
    against EXPTNL2.MAP -- the previously-used "header + 16 bytes" offset
    (assuming 4 dwords for total/e0/e1/e2 always present) was WRONG and
    produced garbage on the first several "objects" (proto=0, tile=0,
    elev=-1). "header + 8 bytes" reads real objects starting immediately.

    This function only finds the header's absolute offset (where `total`
    lives) via the same total==e0 heuristic used previously -- it does NOT
    assume the +8 vs +16 alignment; walk_map_objects() below handles that.
    """
    num_global_vars = read_i32(data, 0x30)
    num_local_vars = read_i32(data, 0x20)
    flags = read_u32(data, 0x28)
    elev_count = count_enabled_elevations(flags)
    tile_data_end = 236 + num_global_vars * 4 + num_local_vars * 4 + elev_count * 10000 * 4
    scan_start = tile_data_end + 8
    scan_limit = min(len(data) - 16, scan_start + 400000)
    for off in range(scan_start, scan_limit, 4):
        total = read_u32(data, off)
        e0 = read_u32(data, off + 4)
        if total == e0 and 0 < total < 5000:
            return off, tile_data_end
    raise ValueError("Could not locate the objects-section header.")


# ── Record sizes by object type / subtype (verified via fodev.net + the ────
# BIS mapper's own properts.cpp field tables; cross-checked with real bytes)

TYPE_NAMES = {0: "item", 1: "critter", 2: "scenery", 3: "wall", 4: "tile", 5: "misc"}

# Item subtype (proto offset 0x20) -> extra bytes beyond the 88-byte common
# header. 0=Armor,1=Container,2=Drug,3=Weapon,4=Ammo,5=Misc,6=Key
ITEM_EXTRA = {0: 0, 1: 0, 2: 0, 3: 8, 4: 4, 5: 4, 6: 4}
# Scenery subtype (proto offset 0x20) -> extra bytes.
# 0=Door,1=Stairs,2=Elevator,3=LadderUp,4=LadderDown,5=Generic
#
# ALL scenery subtypes are 0 extra bytes (88 total) on disk, NOT the
# per-subtype extras fodev.net's page claims (Door +4, Stairs/Elevator/
# Ladder* +8). Empirically disproven twice while walking ARTEMPLE.MAP: a
# real Door (proto 1359, subtype 0) and a real LadderDown (proto 141,
# subtype 4) both only parse correctly -- i.e. the walk continues cleanly
# into a recognizable, tile-ascending object immediately after -- when
# treated as plain 88-byte records; fodev's sizes read garbage at the next
# position and desync the whole walk. Whatever destination/lock-state data
# these subtypes need apparently lives elsewhere (the object's attached
# script, or the shared instance-flags field at offset 0x54/part of the
# common 88-byte header) rather than in dedicated per-instance MAP-file
# extra fields. Given 2/2 subtypes tested disagree with fodev in the same
# direction, treat ALL non-Generic scenery subtypes the same way unless a
# future map instance disproves it -- don't revert to fodev's table without
# a fresh empirical check the way these two were checked (see git history /
# mcp/docs/map-geometry.md for the trial-size method used).
SCEN_EXTRA = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0, 5: 0}

_proto_subtype_cache = {}

# Proto file numbers not found in any available DAT (f2mod.dat/master.dat,
# no rpu.dat present in this install), so their subtype can't be looked up
# -- but the size was still determined empirically via the trial-size method
# (see SCEN_EXTRA comment above) by checking which size lets the walk
# continue into a recognizable next object. file_num -> total record size.
ITEM_SIZE_OVERRIDE = {
    534: 92,  # ARTEMPLE.MAP object -- proto missing from f2mod.dat/master.dat,
              # empirically 88+4=92 (Ammo/Misc/Key-shaped, subtype unknown)
}


_lst_cache = {}


def resolve_lst_filename(kind: str, position: int, dat_paths):
    """Resolve a MAP object's proto_pid to the actual .pro filename via the
    proto\\<kind>\\<kind>.lst file's 1-based LIST POSITION -- NOT the number
    embedded in the filename. This is the same convention already verified
    for critters.lst (Mutant Overlord had to be registered at list position
    484 for the mapper to resolve it correctly) and it applies to items.lst
    too: e.g. proto_pid 14 on a MAP object resolves to whatever filename
    sits at items.lst line 14 (00000008.pro, "Explosive Rocket"), NOT to
    00000014.pro. For most items position == filename number (masking the
    distinction), but it provably differs for at least the low range --
    confirmed by a real "assertion failed: pid != 0" mapper crash that only
    cleared once Rocket Launcher/Explosive Rocket were written using their
    items.lst position (13/14) instead of their filename number (7/8).
    Always resolve through the list rather than assuming direct
    correspondence -- it's correct in both cases and avoids this class of
    bug for any other low-numbered proto encountered later.
    """
    key = (kind, tuple(str(p) for p in dat_paths))
    if key not in _lst_cache:
        raw = None
        for dp in dat_paths:
            raw = read_dat(dp, f"proto\\{kind}\\{kind}.lst")
            if raw is not None:
                break
        lines = []
        if raw is not None:
            lines = raw.decode("latin-1").replace("\r\n", "\n").split("\n")
            if lines and lines[-1] == "":
                lines = lines[:-1]
        _lst_cache[key] = lines
    lines = _lst_cache[key]
    if position < 1 or position > len(lines):
        return None
    return lines[position - 1].strip()


def get_proto_subtype(kind: str, file_num: int, dat_paths):
    """kind: 'items' or 'scenery'. dat_paths: list of DAT files to try in order
    (e.g. [f2mod.dat, master.dat]). file_num here is the MAP object's
    proto_pid value, i.e. the .lst list position (see resolve_lst_filename)."""
    key = (kind, file_num)
    if key in _proto_subtype_cache:
        return _proto_subtype_cache[key]
    filename = resolve_lst_filename(kind, file_num, dat_paths)
    raw = None
    if filename:
        for dp in dat_paths:
            raw = read_dat(dp, f"proto\\{kind}\\{filename}")
            if raw is not None:
                break
    st = struct.unpack_from(">I", raw, 32)[0] if raw and len(raw) >= 36 else None
    _proto_subtype_cache[key] = st
    return st


_OBJ_TYPE_PREFIX = {"items": 0, "critters": 1, "scenery": 2, "walls": 3, "misc": 5}


def set_object_proto(data: bytearray, abs_off: int, kind: str, position: int, dat_paths):
    """Safely repoints an EXISTING object record (walls/scenery/items/
    critters) to a different proto, keeping proto_pid (+44) AND frm_pid
    (+32) in sync.

    THIS IS THE ONLY SAFE WAY TO CHANGE AN EXISTING OBJECT'S PROTO/VARIANT.
    A real, shipped bug came from patching proto_pid (+44) alone: frm_pid
    (+32) is a SEPARATE field that actually determines what art gets
    rendered (proto_pid only drives logical identity -- blocking, name,
    script defaults). The mismatch is invisible to any check that only
    reads back `proto` from walk_map_objects (which reads proto_pid), so a
    "confirmed via data" claim can be dead wrong while looking right. See
    the callout in map-format.md and the "frm_pid desync" entry in
    debugging-facts.md for the full incident writeup.

    kind: one of 'items', 'critters', 'scenery', 'walls', 'misc'.
    position: the target proto's .lst LIST POSITION (see
    resolve_lst_filename) -- not the filename-embedded number.

    Returns (pid, frm, flags) read from the resolved proto. Does NOT touch
    +36 flags itself -- flags conventions are kind-specific (walls copy the
    proto's raw flags verbatim; items/critters must NOT, see
    inventory-editing.md) so the caller applies whichever rule is correct
    for the kind being touched, using the returned `flags` value if needed.
    """
    filename = resolve_lst_filename(kind, position, dat_paths)
    if filename is None:
        raise ValueError(f"{kind} position {position} has no entry in {kind}.lst")
    raw = None
    for dp in dat_paths:
        raw = read_dat(dp, f"proto\\{kind}\\{filename}")
        if raw is not None:
            break
    if raw is None:
        raise FileNotFoundError(f"{kind} proto not found: {filename} (position {position})")
    pid, _textid, frm = struct.unpack_from(">III", raw, 0)
    flags = struct.unpack_from(">I", raw, 20)[0]
    type_prefix = _OBJ_TYPE_PREFIX[kind]
    struct.pack_into(">I", data, abs_off + 32, frm)
    struct.pack_into(">I", data, abs_off + 44, (type_prefix << 24) | position)
    return pid, frm, flags


def record_size(data: bytes, abs_off: int, dat_paths):
    """Return (size_in_bytes, ptype, proto_file_num) for the object record at
    abs_off. size is None if the type/subtype can't be resolved (signals a
    misaligned walk -- treat as fatal, don't guess)."""
    pidfield = read_u32(data, abs_off + 44)
    ptype = (pidfield >> 24) & 0xFF
    proto = pidfield & 0xFFFFFF
    if ptype == 1:   # critter -- fixed size, no proto lookup needed
        return 128, ptype, proto
    if ptype == 3:   # wall -- fixed size, NO extra fields (verified: fodev
                      # says "Wall: None" and this was confirmed by a clean
                      # 307/307-object walk of EXPTNL2.MAP using size 88)
        return 88, ptype, proto
    if ptype == 0:   # item
        if proto in ITEM_SIZE_OVERRIDE:
            return ITEM_SIZE_OVERRIDE[proto], ptype, proto
        st = get_proto_subtype("items", proto, dat_paths)
        return 88 + ITEM_EXTRA.get(st, 0), ptype, proto
    if ptype == 2:   # scenery
        st = get_proto_subtype("scenery", proto, dat_paths)
        return 88 + SCEN_EXTRA.get(st, 0), ptype, proto
    if ptype == 5:   # misc -- everything except misc.lst positions 1 and 12
                      # is an Exit Grid (104 bytes: +16 for map/tile/elev/rot);
                      # verified against objset.cpp's own mapper logic AND
                      # pro_misc.msg naming ("Rocket"=1, "Scroll Blocker"=12,
                      # everything else literally named "Exit Grid").
        return (88 if proto in (1, 12) else 104), ptype, proto
    return None, ptype, proto


def walk_map_objects(map_path, dat_paths=None):
    """
    Fully sequential, self-validating walk of a .MAP file's objects section.
    Returns a list of dicts: {abs, idx, ptype, proto, tile, elev, inv_count,
    size}. Raises AssertionError if the walk doesn't consume exactly the
    file's own declared total_object_count, or doesn't land within a small
    trailer of EOF (both are strong correctness signals -- don't trust a
    walk that fails either check).

    dat_paths: DAT files to search for item/scenery proto subtypes, in
    priority order. Defaults to [<mapdir>/../../mods/f2mod.dat,
    <mapdir>/../../master.dat] guessed from map_path's location; pass
    explicitly for anything outside the standard F2Modding layout.
    """
    map_path = Path(map_path)
    with open(map_path, "rb") as fh:
        data = fh.read()

    if dat_paths is None:
        # F2Modding/Fallout 2/data/maps/X.MAP -> F2Modding/Fallout 2/
        game_root = map_path.parent.parent.parent
        dat_paths = [game_root / "mods" / "f2mod.dat", game_root / "master.dat"]

    header_off, _tile_data_end = find_objects_header(data)
    total = read_u32(data, header_off)
    p = header_off + 8  # see find_objects_header docstring -- NOT +16

    objs = []
    n = 0
    while n < total:
        if p + 88 > len(data):
            raise AssertionError(f"Ran off end of file at object {n} (abs={p})")
        sz, ptype, proto = record_size(data, p, dat_paths)
        if sz is None:
            raise AssertionError(f"Unresolvable object type {ptype} at object {n} (abs={p})")
        tile = read_u32(data, p + 4)
        elev = read_u32(data, p + 40)
        inv_count = read_u32(data, p + 72)
        objs.append(dict(abs=p, idx=n, ptype=ptype, proto=proto, tile=tile,
                          elev=elev, inv_count=inv_count, size=sz))
        p += sz
        for _ in range(inv_count):
            if p + 4 > len(data):
                raise AssertionError(f"Ran off end reading inventory of object {n}")
            p += 4  # quantity
            sub_sz, sub_ptype, _sub_proto = record_size(data, p, dat_paths)
            if sub_sz is None:
                raise AssertionError(f"Unresolvable inventory item type {sub_ptype} "
                                      f"inside object {n} (abs={p})")
            sub_inv = read_u32(data, p + 72)
            p += sub_sz
            for _ in range(sub_inv):  # nested inventory (rare, but per spec possible)
                if p + 4 > len(data):
                    raise AssertionError("Ran off end in nested inventory")
                p += 4
                sz2, pt2, _pr2 = record_size(data, p, dat_paths)
                if sz2 is None:
                    raise AssertionError(f"Unresolvable nested type {pt2} (abs={p})")
                p += sz2
        n += 1

    if n != total:
        raise AssertionError(f"Walked {n} objects but header declares total={total}")
    if not (0 <= len(data) - p <= 16):
        raise AssertionError(f"Walk ended {len(data)-p} bytes from EOF -- expected <=16 (trailer)")

    return objs


# ── Hex object grid <-> row/col, and screen-space projection ───────────────
# Verified against fallout2-ce's tileToScreenXY / tileFromScreenXY (src/tile.cc).

HEX_GRID_WIDTH = 200


def tile_to_row_col(tile: int):
    """MAP object tile numbers (0-39999) are a plain row-major 200x200 grid:
    row = tile // 200, col = tile % 200. (Confirmed directly from
    fallout2-ce's tileToScreenXY/tileFromScreenXY source -- NOT a staggered/
    offset hex addressing scheme; the hex *appearance* comes entirely from
    the screen projection below, not from the tile numbering itself.)"""
    return tile // HEX_GRID_WIDTH, tile % HEX_GRID_WIDTH


def _c_floordiv_towardzero(n, d):
    q = abs(n) // d
    return q if (n >= 0) == (d >= 0) else -q


def tile_to_screen_xy(tile: int):
    """
    Reimplementation of fallout2-ce's tileToScreenXY (src/tile.cc), with the
    viewport pan/offset terms fixed at 0. This gives screen X/Y in a
    consistent RELATIVE coordinate space usable for comparing two tiles on
    the SAME map ("is A further left/right/up/down than B?") -- the absolute
    numbers have no meaning on their own (they depend on an arbitrary
    viewport reference), only differences between tiles computed this same
    way are meaningful.

    Orientation, confirmed by hand-tracing the formula:
      - Increasing ROW moves screen position right AND down.
      - Increasing COL moves screen position left AND down.
      - So the map renders as a diamond: the "top" corner is (row=0,col=0),
        "right" corner is (row=max,col=0), "bottom" corner is
        (row=max,col=max), "left" corner is (row=0,col=max).
      - To find "furthest left": minimize screenX. "Furthest right":
        maximize screenX. "Topmost": minimize screenY. "Bottommost":
        maximize screenY.
    """
    v3 = HEX_GRID_WIDTH - 1 - tile % HEX_GRID_WIDTH
    v4 = tile // HEX_GRID_WIDTH
    screen_x = 0
    screen_y = 0
    half = _c_floordiv_towardzero(v3, 2)
    screen_x += 48 * half
    screen_y += 12 * (-half)
    if v3 & 1:
        if v3 <= 0:
            screen_x -= 16
            screen_y += 12
        else:
            screen_x += 32
    screen_x += 16 * v4
    screen_y += 12 * v4
    return screen_x, screen_y


SQUARE_GRID_WIDTH = 100


def _square_screen_to_coord(screen_x, screen_y):
    """Reimplementation of fallout2-ce's squareTileScreenToCoord, with the
    fixed constant relationship square_offx=-16, square_offy=-2 (from
    src/map.cc: _square_offx = _tile_offx - 16; _square_offy = _tile_offy - 2,
    with the hex viewport reference pinned to 0 to match tile_to_screen_xy
    above)."""
    v4 = screen_x - (-16)
    v5 = screen_y - (-2) - 12
    v6 = 3 * v4 - 4 * v5
    coord_x = _c_floordiv_towardzero(v6, 192) if v6 >= 0 else ((v6 + 1) // 192 - 1)
    v8 = 4 * v5 + v4
    coord_y = _c_floordiv_towardzero(v8, 128) if v8 >= 0 else ((v8 + 1) // 128 - 1)
    coord_x = SQUARE_GRID_WIDTH - 1 - coord_x
    return coord_x, coord_y


def hex_tile_to_square_index(tile: int) -> int:
    """
    Converts an object-grid hex tile number (0-39999) to the index into the
    SEPARATE 100x100 floor/roof tile grid (0-9999) used by the map's Tile
    Data section. These are NOT related by a simple /2 on row/col -- the
    engine only connects them via shared screen-pixel coordinates (there is
    no direct hex->square index function in the engine source; rendering
    code converts BOTH grids to screen space independently). This function
    replicates that bridge exactly.

    Multiple hex tiles map to the same square index (4 hex cells per square
    cell, roughly) -- this is expected; a floor "tile" visually spans a
    2x2-ish block of the finer object grid.

    index = square_row * 100 + square_col, where field_0[index] packs
    roof (bits 31-16) and floor (bits 15-0) tile art ids (each further
    packed as low-12-bits=art id, high-4-bits=flags per fodev.net).
    """
    sx, sy = tile_to_screen_xy(tile)
    cx, cy = _square_screen_to_coord(sx, sy)
    return cy * SQUARE_GRID_WIDTH + cx


def tile_data_bounds(data: bytes, elevation: int = 0):
    """Returns (start_offset, end_offset) of the given elevation's 10000
    32-bit tile-data entries within the raw map file bytes. Only correct for
    elevation 0 of a single-elevation map as currently implemented -- extend
    if multi-elevation floor access is needed."""
    num_global_vars = read_i32(data, 0x30)
    num_local_vars = read_i32(data, 0x20)
    flags = read_u32(data, 0x28)
    elev_count = count_enabled_elevations(flags)
    if elevation != 0 or elev_count != 1:
        raise NotImplementedError("tile_data_bounds only handles elevation 0 of a "
                                   "single-elevation map so far.")
    tile_data_end = 236 + num_global_vars * 4 + num_local_vars * 4 + elev_count * 10000 * 4
    return tile_data_end - 10000 * 4, tile_data_end


def read_floor_roof(data: bytes, tile: int, elevation: int = 0):
    """Returns (floor_art_id, roof_art_id) for the given hex object tile,
    via hex_tile_to_square_index(). floor/roof id 1 = default/no-tile."""
    start, _end = tile_data_bounds(data, elevation)
    idx = hex_tile_to_square_index(tile)
    entry = read_u32(data, start + idx * 4)
    return entry & 0x0FFF, (entry >> 16) & 0x0FFF
