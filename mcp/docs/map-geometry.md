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

## The objects-section header is 8 bytes, not 16, for single-elevation maps

Prior tooling (`tools/add_map_critter.py`) assumed the header was 4 dwords
`(total, e0, e1, e2)` = 16 bytes, then jumped straight to `header_off + 16`
for the first object. **This is wrong** and was only getting away with it
because `add_map_critter.py`'s critter scanner does a brute-force
dword-by-dword scan (`p += 4`, checking a flags sentinel) rather than
striding by exact record size — misalignment-tolerant by construction.

For a **single-elevation map** (elevation-1 and elevation-2 both flagged
absent — true for every EXPTNL map), only `(total, e0)` exist as a pair,
with `total == e0`, and objects start at **`header_off + 8`**. Reading at
`header_off + 16` instead lands 8 bytes into the first real object, and every
subsequent record reads as garbage (`proto=0`, `tile=0`, `elev=-1`, ...).

Confirmed by: patching the assumed offset from 16 → 8 turned garbage reads
into a real wall object (`ptype=3`, plausible tile/elev/flags), and a full
sequential walk from `header_off+8` consumed **exactly** the file's declared
`total` object count and landed within single-digit bytes of EOF.

For a **multi-elevation** map the layout per fodev.net is
`total, [e0_count, e0 objects...], [e1_count, e1 objects...], [e2_count, e2
objects...]` (only present elevations get a count+list at all) — not yet
implemented in `map_objects.py`, which currently assumes single-elevation.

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
| 5 = misc | 88 or 104 | 88 for misc.lst position 1 ("Rocket") or 12 ("Scroll Blocker"); 104 (Exit Grid, +16 bytes) for every other misc proto — see `mcp/docs/exit-grids.md` for the full Exit Grid format, mapper mechanics, and a real visual-coverage trap worth reading before wiring one up |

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

**Self-validation, always check both:**
1. The walk must consume **exactly** the header's declared `total` count.
2. The final position must land within a few bytes of EOF (an 8-byte
   trailer was observed after the objects section on EXPTNL2.MAP; exact
   meaning unconfirmed, same as the already-documented Scripts Section
   8-byte extent trailer — may or may not be the same kind of thing).

Both checks passed on EXPTNL2.MAP (`total=307` before a later mapper
resave, `total=334` after) — a strong, non-coincidental correctness signal.
Do not trust a walk that fails either check; it means a type/subtype size
was guessed wrong somewhere upstream of the misalignment.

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
