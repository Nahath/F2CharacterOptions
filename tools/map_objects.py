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
walk_map_objects() below is exact and self-validating: it locates the objects
section by parsing the scripts section, reads all three elevations, and must
end exactly at EOF. Verified 2026-12-01 against all 155 master.dat maps.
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


# Script record size by script type (sid >> 24): fallout2-ce scriptRead reads
# sid, next, [Spatial: built_tile, radius | Timed: time], then 14 more ints.
SCRIPT_RECORD_SIZE = {1: 72, 2: 68}   # every other type: 64
SCRIPT_TYPE_COUNT = 5                 # System, Spatial, Timed, Item, Critter


def tile_data_bounds_all(data: bytes):
    """Absolute offset just past the header, global/local vars and tile data."""
    num_global_vars = read_i32(data, 0x30)
    num_local_vars = read_i32(data, 0x20)
    flags = read_u32(data, 0x28)
    return 236 + (num_global_vars + num_local_vars) * 4 + count_enabled_elevations(flags) * 10000 * 4


def find_objects_header(data: bytes):
    """
    Return (objects_header_offset, tile_data_end). Computed EXACTLY, in the
    engine's own read order (fallout2-ce mapLoad -> scriptLoadAll ->
    objectLoadAll), no scanning:

      header (236 bytes) + global vars + local vars + tile data
      (10000 x 4 bytes per present elevation; flags bits 0x2/0x4/0x8 = absent)
      scripts section: for each of 5 script types: int count; if count > 0,
        ceil(count/16) extents, each = 16 script records + 8 bytes
        (length, next). Record size comes from each record's own sid type:
        Spatial 72, Timed 68, others 64.
      objects section starts here (see walk_map_objects).

    Verified 2026-12-01: walks all 155 master.dat maps plus the custom EXPTNL
    maps, ARTEMPLE and the installer-patched KLADWTWN/MBASE34 to exactly EOF.
    (The previous version scanned for a (total == elevation-0 count) pair,
    which is wrong for any map with objects on elevations 1-2.)
    """
    tile_data_end = tile_data_bounds_all(data)
    p = tile_data_end
    for _ in range(SCRIPT_TYPE_COUNT):
        count = read_i32(data, p)
        p += 4
        if count < 0 or count > 100000:
            raise ValueError(f"Implausible script count {count} at offset {p - 4}.")
        if count:
            extents = count // 16 + (1 if count % 16 else 0)
            for _ in range(extents):
                for _ in range(16):
                    sid_type = (read_u32(data, p) >> 24) & 0xFF
                    p += SCRIPT_RECORD_SIZE.get(sid_type, 64)
                p += 8
    return p, tile_data_end


# ── Record sizes by object type / subtype ───────────────────────────────────
# fallout2-ce objectRead: 18 ints (72 bytes) common header, then
# objectDataRead: inventory length/capacity/pointer (+72/+76/+80), then
# critters 11 ints (128 total), everything else 1 int flags (88 total) plus
# the subtype extras below. Verified against every master.dat map.

TYPE_NAMES = {0: "item", 1: "critter", 2: "scenery", 3: "wall", 4: "tile", 5: "misc"}

# Item subtype (proto offset 0x20) -> extra bytes beyond 88.
# 0=Armor,1=Container,2=Drug,3=Weapon(ammo qty, ammo pid),4=Ammo(qty),5=Misc(charges),6=Key(code)
ITEM_EXTRA = {0: 0, 1: 0, 2: 0, 3: 8, 4: 4, 5: 4, 6: 4}
# Scenery subtype (proto offset 0x20) -> extra bytes beyond 88.
# 0=Door(open flags),1=Stairs(tile+map),2=Elevator(type+level),3=LadderUp,4=LadderDown(map+tile),5=Generic
# (An earlier version had all of these as 0 from two trial-and-error checks
# on ARTEMPLE; those were made while the walk was already misaligned. The
# values here are the ones that parse all 155 vanilla maps exactly.)
SCEN_EXTRA = {0: 4, 1: 8, 2: 8, 3: 8, 4: 8, 5: 0}
# Misc: exit grids (pid 0x05000010-0x05000017, fallout2-ce isExitGridPid) carry
# map, tile, elevation, rotation (+16); every other misc object is 88.
EXIT_GRID_FIRST, EXIT_GRID_LAST = 0x10, 0x17

_proto_subtype_cache = {}
_lst_cache = {}


def _read_source(src, internal_path: str):
    """Read from a DAT file, or from a loose directory (e.g. <game>/data)."""
    src = Path(src)
    if src.is_dir():
        f = src / internal_path.replace("\\", "/")
        if f.exists():
            return f.read_bytes()
        # case-insensitive fallback (Windows is, but be explicit)
        return None
    return read_dat(src, internal_path)


def default_sources(game_root):
    """Same priority as the game: loose data\\ first, then f2mod.dat,
    patch000.dat, master.dat."""
    game_root = Path(game_root)
    return [game_root / "data", game_root / "mods" / "f2mod.dat",
            game_root / "patch000.dat", game_root / "master.dat"]


def resolve_lst_filename(kind: str, position: int, dat_paths):
    """Resolve a MAP object's proto_pid to the actual .pro filename via the
    proto\\<kind>\\<kind>.lst file's 1-based LIST POSITION -- NOT the number
    embedded in the filename. The pid IS the list position (and the
    internal PID at offset 0 of the .pro). For items the filename differs
    from the pid only for lines 1-14 (e.g. pid 14 -> 00000008.pro,
    "Explosive Rocket"; pid 3 -> 00000014.pro, Power Armor), checked against
    all 531 master.dat item protos. Always resolve through the list.
    dat_paths may include loose directories (see default_sources)."""
    key = (kind, tuple(str(p) for p in dat_paths))
    if key not in _lst_cache:
        raw = None
        for dp in dat_paths:
            raw = _read_source(dp, f"proto\\{kind}\\{kind}.lst")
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
    entry = lines[position - 1].strip()
    return entry.split()[0] if entry else None


def get_proto_subtype(kind: str, file_num: int, dat_paths):
    """kind: 'items' or 'scenery'. file_num here is the MAP object's
    proto_pid value, i.e. the .lst list position (see resolve_lst_filename)."""
    key = (kind, file_num, tuple(str(p) for p in dat_paths))
    if key in _proto_subtype_cache:
        return _proto_subtype_cache[key]
    filename = resolve_lst_filename(kind, file_num, dat_paths)
    raw = None
    if filename:
        for dp in dat_paths:
            raw = _read_source(dp, f"proto\\{kind}\\{filename}")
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
    script defaults). See the callout in map-format.md and the "frm_pid
    desync" entry in debugging-facts.md for the full incident writeup.

    NOTE: changing to a proto of a different subtype changes the record's
    size (see ITEM_EXTRA/SCEN_EXTRA) -- this function does not resize.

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
        raw = _read_source(dp, f"proto\\{kind}\\{filename}")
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
    """Return (size_in_bytes, ptype, proto_pos) for the object record at
    abs_off (not counting its inventory). size is None if the type/subtype
    can't be resolved (signals a misaligned walk or a missing proto -- treat
    as fatal, don't guess)."""
    pidfield = read_u32(data, abs_off + 44)
    ptype = (pidfield >> 24) & 0xFF
    proto = pidfield & 0xFFFFFF
    if ptype == 1:
        return 128, ptype, proto
    if ptype in (3, 4):
        return 88, ptype, proto
    if ptype == 0:
        st = get_proto_subtype("items", proto, dat_paths)
        return (None if st not in ITEM_EXTRA else 88 + ITEM_EXTRA[st]), ptype, proto
    if ptype == 2:
        st = get_proto_subtype("scenery", proto, dat_paths)
        return (None if st not in SCEN_EXTRA else 88 + SCEN_EXTRA[st]), ptype, proto
    if ptype == 5:
        return (104 if EXIT_GRID_FIRST <= proto <= EXIT_GRID_LAST else 88), ptype, proto
    return None, ptype, proto


def walk_map_objects(map_path=None, dat_paths=None, data=None):
    """
    Exact, self-validating walk of a .MAP file's objects section, in the
    engine's read order (fallout2-ce objectLoadAllInternal):

      int total; then for each of the 3 elevations: int count, then `count`
      top-level objects; each object is followed by its inventory:
      inv_count x (int quantity, object record [+ its own inventory]).

    Returns the TOP-LEVEL objects as dicts {abs, idx, ptype, proto, tile,
    elev, inv_count, size, inventory}; `inventory` is a list of dicts
    {abs, qty, ptype, proto, inv_count, size, inventory}. `elev` is the
    elevation list the object is stored in (what the engine uses).
    Raises AssertionError unless the per-elevation counts add up to the
    declared total and the walk ends exactly at EOF.

    map_path: a .MAP file; or pass `data` (bytes) directly.
    dat_paths: proto sources in priority order; directories (loose data\\)
    and DAT files both work. Default: default_sources(<game root guessed
    from map_path: .../data/maps/X.MAP>).
    """
    if data is None:
        map_path = Path(map_path)
        data = map_path.read_bytes()
    if dat_paths is None:
        if map_path is None:
            raise ValueError("dat_paths is required when only data is given")
        dat_paths = default_sources(Path(map_path).parent.parent.parent)

    header_off, _tile_data_end = find_objects_header(data)
    total = read_u32(data, header_off)
    p = header_off + 4

    def read_object(p, depth):
        if p + 88 > len(data):
            raise AssertionError(f"Ran off end of file at abs={p}")
        sz, ptype, proto = record_size(data, p, dat_paths)
        if sz is None:
            raise AssertionError(f"Unresolvable object (type {ptype}, proto {proto}) at abs={p}"
                                 f"{' inside an inventory' if depth else ''}")
        rec = dict(abs=p, ptype=ptype, proto=proto, tile=read_u32(data, p + 4),
                   inv_count=read_u32(data, p + 72), size=sz, inventory=[])
        p += sz
        if rec["inv_count"] > 100000:
            raise AssertionError(f"Implausible inventory count {rec['inv_count']} at abs={rec['abs']}")
        for _ in range(rec["inv_count"]):
            if p + 4 > len(data):
                raise AssertionError(f"Ran off end reading inventory of object at abs={rec['abs']}")
            qty = read_u32(data, p)
            p, sub = read_object(p + 4, depth + 1)
            sub["qty"] = qty
            rec["inventory"].append(sub)
        return p, rec

    objs = []
    for elev in range(3):
        count = read_u32(data, p)
        p += 4
        if count > total:
            raise AssertionError(f"Elevation {elev} count {count} exceeds total {total} (abs={p - 4})")
        for _ in range(count):
            p, rec = read_object(p, 0)
            rec["idx"] = len(objs)
            rec["elev"] = elev
            objs.append(rec)

    if len(objs) != total:
        raise AssertionError(f"Elevation counts add up to {len(objs)} but header declares total={total}")
    if p != len(data):
        raise AssertionError(f"Walk ended {len(data) - p} bytes from EOF -- expected exactly 0")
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
