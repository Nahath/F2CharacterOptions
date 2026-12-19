[map-geometry]
# Fallout 2 MAP Geometry — Tile Numbering, Screen Position, and a Full
# Objects-Section Walker

Derived and verified while extending EXPTNL2.MAP's top-left corridor
(see F2Modding/CURRENT_SESSION.md for the full narrative). Two independent
authoritative sources agree on every formula here:
  - fodev.net's MAP File Format spec (community reverse-engineering doc,
    https://fodev.net/files/fo2/map.html)
  - fallout2-ce's decompiled/reimplemented engine source
    (https://github.com/alexbatalov/fallout2-ce, src/tile.cc + src/map.cc)

**Use `tools/map_objects.py` instead of re-deriving any of this.** It's a
tested module implementing everything below. The MCP tool `list_map_objects`
wraps it for direct spatial queries ("which critter is furthest left").

---

## Objects-section layout and location (corrected 2026-12-01)

Engine read order (fallout2-ce `objectLoadAllInternal`), for **every** map —
all three elevations always get a count, even absent ones:

```
int total
int e0_count, then e0_count objects (each followed by its inventory)
int e1_count, then e1_count objects
int e2_count, then e2_count objects
```

So a single-elevation map has `(total, e0)` before the first object and two
zero dwords (`e1_count`, `e2_count`) at the very end of the file — that is
the "8-byte trailer" earlier notes couldn't explain. The old walker read
`total` then only elevation 0 and found the header by scanning for
`total == e0`, which breaks on any map with objects on elevations 1–2
(e.g. vanilla KLADWTWN: the first elevation-1 object read 4 bytes off).

The header is now located **exactly**, not by scanning: header (236) +
global/local vars + 40000 bytes of tile data per present elevation +
the scripts section (5 lists; each `int count`, then `ceil(count/16)`
extents of 16 records + 8 bytes; record size from the record's own sid
type: Spatial 72, Timed 68, others 64). `map_objects.find_objects_header()`.

---

## Full objects-section walk (not a heuristic scan) — verified recipe

`walk_map_objects()` in `tools/map_objects.py` strides through the objects
list by each record's **true** size (not a fixed guess), determined by
object type and — for item/scenery — the proto's own subtype field:

| PID type (byte 24-31 of the +44 field) | Size | Notes |
|---|---|---|
| 0 = item | 88 + extra | extra depends on proto subtype, see below |
| 1 = critter | 128 | fixed |
| 2 = scenery | 88 + extra | extra depends on proto subtype, see below |
| 3 = wall | 88 | fixed, **no extra fields** (confirmed: fodev.net says "Wall: None", and a clean 307/307-object walk of EXPTNL2.MAP used exactly this) |
| 4 = tile | 88 | |
| 5 = misc | 88 or 104 | 104 (Exit Grid: map, tile, elevation, rotation) for pid positions 0x10–0x17 (fallout2-ce `isExitGridPid`); 88 for every other misc proto — see `mcp/docs/exit-grids.md` for the full Exit Grid format, mapper mechanics, and a real visual-coverage trap worth reading before wiring one up |

Item subtype (proto offset `0x20`, confirmed against `inspect_proto`'s own
`ItemType` field): 0=Armor(+0), 1=Container(+0), 2=Drug(+0), 3=Weapon(+8),
4=Ammo(+4), 5=Misc(+4), 6=Key(+4).

Scenery subtype (same proto offset `0x20`, cross-checked against real named
protos — "Wooden Door" file 2 reads subtype 0, "Wooden Table" file 3 reads
subtype 5): 0=Door(+4), 1=Stairs(+8), 2=Elevator(+8), 3=LadderUp(+8),
4=LadderDown(+8), 5=Generic(+0).

**Inventory objects** (per fodev.net): if `inv_count` (offset +72) is
nonzero, that many `(4-byte quantity, full nested object record)` pairs
immediately follow the parent object, recursively sized the same way. A
walker that doesn't account for this will misalign on the first item/
container that's actually carrying/holding something.

**Self-validation:** the per-elevation counts must add up to `total`, and
the walk must end **exactly** at EOF. Verified 2026-12-01: all 155
master.dat maps, the EXPTNL maps, ARTEMPLE, and the installer-patched
KLADWTWN/MBASE34 all end at exactly 0 bytes from EOF. The scenery extras
above are the ones that achieve this; an interim version of `map_objects.py`
had set every scenery subtype to +0 based on trial-and-error made while the
walk was already misaligned — that was wrong.

---

## Tile numbering: plain row-major, NOT a staggered hex address

`tile = row * 200 + col`, i.e. **`row = tile // 200`, `col = tile % 200`**
(both 0-199). Confirmed directly from fallout2-ce's `tileToScreenXY` /
`tileFromScreenXY` (`src/tile.cc`): `v3 = 199 - tile % 200` (distance from
the grid's right edge), `v4 = tile / 200` (row) — the hex *appearance* comes
entirely from the screen-space projection below, not from any offset/
staggered addressing in the tile number itself.

---

## Screen-space projection — for answering "leftmost/rightmost/top/bottom"

`tile_to_screen_xy(tile)` in `map_objects.py` reimplements
`tileToScreenXY` exactly (viewport pan pinned to 0, so only relative
comparisons between tiles on the *same* map are meaningful — absolute
numbers have no standalone meaning).

**Orientation** (derived by tracing the formula, then cross-validated
against a real hint from the user — turret critters (proto 477) known to
sit closer to the bottom-right of a room than a corridor known to be the
topmost, leftish part of the same map; the projection placed them exactly
that way):

- Increasing **row** moves screen position **right AND down**.
- Increasing **col** moves screen position **left AND down**.
- The rendered map is a diamond: **top** corner = `(row=0, col=0)`,
  **right** corner = `(row=max, col=0)`, **bottom** corner =
  `(row=max, col=max)`, **left** corner = `(row=0, col=max)`.

So: "furthest left" = minimum `screen_x`. "Furthest right" = maximum
`screen_x`. "Topmost" = minimum `screen_y`. "Bottommost" = maximum
`screen_y`. Use `list_map_objects(..., sort_by=...)` (MCP tool) rather than
eyeballing row/col directly — the row/col mixing means neither axis alone
tells you screen direction.

---

## Floor/roof tile grid — a SEPARATE 100x100 grid, bridged only via screen space

Per fodev.net: "The tile grid is 100 by 100 square cells, not the 200 by 200
hex grid used by objects. Readers should not use object tile coordinates to
index this array directly." Confirmed in fallout2-ce: there is **no direct
hex→square index function** anywhere in the engine — `tile.cc`'s rendering
code converts a screen rectangle to square-grid bounds
(`squareTileScreenToCoord`) completely independently of how it converts hex
object tiles to screen position (`tileToScreenXY`). The two grids only
agree because both get projected into the same screen-pixel space.

`hex_tile_to_square_index(tile)` in `map_objects.py` replicates this
bridge exactly: hex tile → screen X/Y (via `tile_to_screen_xy`) → square
grid coordinate (via a reimplementation of `squareTileScreenToCoord`, using
the fixed relationship `_square_offx = _tile_offx - 16`,
`_square_offy = _tile_offy - 2` from `src/map.cc`, with the hex viewport
reference pinned to 0 to match). **This is not a simple `row/2, col/2`** —
empirically, `square_col = col // 2` holds cleanly, but `square_row`
depends on BOTH row and col in a row-parity-dependent way (verified via a
6x6 grid of test points against the exact replicated formula, not derived
by hand-simplification — trust the code, not a shortcut formula).

Multiple hex tiles map to the same square index (~4 hex cells per square
cell) — this is expected, not a bug.

Tile data entry format (per fodev.net, `field_0[square_index]`):
`roof_id = (entry >> 16) & 0x0FFF`, `floor_id = entry & 0x0FFF`. Id `1` =
default/no-tile. High 4 bits of each halfword are flags, preserved as-is by
`read_floor_roof()` (which only returns the low-12-bit art ids).

**Recipe for extending/matching a floor pattern** (used successfully to
extend EXPTNL2's corridor by 15 rows): for each hex row in a known-good
template range and its corresponding target row, compute both rows'
`hex_tile_to_square_index()` for the same columns, read the template's raw
32-bit tile-data entry, and write it verbatim to the target's square index.
Because of the 4:1 ratio, many (row, col) pairs will resolve to and
correctly overwrite the same square cell — this is fine, not a conflict.

---

## Practical use: answering spatial questions like "the alien furthest left"

Use the MCP tool `list_map_objects(map_name, type_filter="critter",
proto_id=<optional>, sort_by="left")` — it walks the file, converts every
matching object to row/col and screen X/Y, sorts, and returns the list.
No screenshot or manual coordinate-reading needed. See its docstring for
the full parameter list.
