[exit-grids]
# Fallout 2 Exit Grids — Format, Mapper Mechanics, and a Real Visual Trap

Everything below was derived while wiring up a real EXPTNL2<->ARTEMPLE exit
grid pair (see F2Modding/CURRENT_SESSION.md for the narrative). Cross-check
`mcp/docs/map-geometry.md` for the underlying tile/screen-position formulas
this builds on, and `tools/map_objects.py` for the working code.

## What an Exit Grid is on disk

An Exit Grid is a plain **Misc-type object** (`PID_TYPE == 5`). Any
misc.lst proto except position 1 ("Rocket") and position 12 ("Scroll
Blocker") is an Exit Grid — confirmed both from the actual BIS Mapper
source (`objset.cpp`: `(nObjID == 1 || nObjID == 12) ? OGenericMisc :
OExitGrid`) and from `pro_misc.msg`, where nearly every other entry is
literally named "Exit Grid". It doesn't matter which specific Exit Grid
proto you use — they're functionally interchangeable.

Beyond the common 88-byte object header, it carries 4 extra 32-bit fields
(total record size 104 bytes), confirmed identically from both fodev.net's
spec AND the mapper's own `properts.cpp` field labels:

| Offset | Field (mapper's own label) | Meaning |
|---|---|---|
| `0x58` (+88) | "Map ID" | destination map index (into `data\maps.txt`) |
| `0x5C` (+92) | "Player position" | destination tile number |
| `0x60` (+96) | "Map elevation" | destination elevation |
| `0x64` (+100) | "Player direction" | destination facing, 0-5 |

A freshly-placed Exit Grid (via `AppendObject`/`CreateObject` in
`objset.cpp`) has Map ID and Player position at **-1** (not 0, and not
garbage — verified directly from real placed objects), elevation and
rotation at 0. It stays that way until someone opens Properties and sets
all 4 fields by hand — there is no default and no batch-edit (the
Properties dialog only populates `if (pObjSet->nSelected == 1)`, i.e. one
object at a time, confirmed from `properts.cpp`).

## Mapper mechanics that don't follow modern UI conventions

- Click the **MISC** tab (6th of 7: ITEMS, CRITTERS, SCENERY, WALLS, TILES,
  MISC, INVENTORY — confirmed from `main.dfm`'s tab strings) to place one.
- Clicking on the map only **selects** an object when the mapper is in
  "Select Object" mode (`SelectMode == SELECT_OBJ`); right after placing
  something from the palette you're in "Place Object" mode instead, where
  clicking places another copy. Right-clicking while in a Place/Draw mode
  silently switches you to Select mode (confirmed from `main.cpp`'s
  `imgMapMouseDown`) — **no context menu appears when this happens**, that
  is expected behavior, not a bug.
- Selection is a **pixel-perfect hit test** against the object's actual
  sprite (`SelectObjXY` in `main.cpp` calls `GetPixel` on the FRM art), and
  the Misc layer's visibility toggle must be on, or objects in it can't be
  selected at all.
- **Alt+Enter opens Properties** unconditionally once something is
  selected (confirmed from `main.cpp`'s `FormKeyDown`) — more reliable than
  hunting for the right-click menu.
- Values are typed as plain **decimal** integers into an edit box (BCB's
  `AnsiString::ToInt()`), even though the field list displays everything in
  hex.

## The actual trigger mechanism — exact single-hex match, nothing else

Fetched fallout2-ce's `object.cc` (the reimplemented engine source) to find
the real runtime check, rather than guess. Two relevant spots:

- `isExitGridAt(tile, elevation)` / the transition-trigger code (in the
  player-movement handler, around `object.cc` line ~1414): when the player
  finishes a move, the engine looks up `gObjectListHeadByTile[tile]` —
  objects indexed **by their exact tile number** — and checks each one at
  the player's current elevation for `isExitGridPid`. If found, it fires a
  `MapTransition` using that object's own map/tile/elevation/rotation
  fields.
- This means the trigger is **purely per-hex and exact**. There is no
  radius, no "close enough," no interaction between neighboring Exit Grid
  objects. Whether two Exit Grid objects are hex-adjacent to each other is
  completely irrelevant to whether either one fires.

## The real gotcha: the mapper's sprite is much bigger than the trigger hex

**This is the important one to remember.** Exit Grid objects render in BIS
Mapper as visibly large rectangles, noticeably longer in one direction than
the other — but the functional trigger area, per the mechanism above, is
exactly **one hex**, the object's own tile. The sprite's on-screen footprint
overlaps neighboring hexes it has no functional effect on, so it is very
easy to look at a row of placed Exit Grid objects in the mapper, see what
looks like solid, continuous coverage with no gaps, and be wrong — most of
the hexes underneath that visual coverage have no object on them at all.

Symptom this produces in practice: a player can walk into what looks like
a complete "exit grid wall" and have to wander around inside it for a
while before a transition fires, because most of the footsteps they take
land on hexes with nothing on them. Confirmed directly: a placed set of 27
Exit Grid objects that visually looked like one continuous section
(user-confirmed, spanning the full corridor width with objects touching
each other) turned out to cover only 27 of the 100 walkable hexes in that
4-row-by-25-column area once counted programmatically.

**Consequence for wiring up a real exit grid**: don't trust the mapper's
visual appearance to judge coverage. If you need a guaranteed, gap-free
trigger area (a corridor cross-section, a doorway, a map edge), the safe
approach is to **enumerate every walkable hex in the intended area and
verify — or just fill — every single one programmatically**, rather than
eyeballing it in the editor. This is very likely to come up again any time
someone wires up an exit grid "wall" or "edge" rather than a single
one-tile trigger point.

## Recipe: auditing / filling Exit Grid coverage for an area

```python
from map_objects import walk_map_objects, tile_to_row_col

objs = walk_map_objects(map_path)
exit_tiles = set(o["tile"] for o in objs if o["ptype"] == 5 and o["proto"] not in (1, 12))

# For a rectangular walkable region (rows a..b, cols c..d, excluding any
# wall/blocked columns), find every hex NOT covered:
missing = [
    row * 200 + col
    for row in range(a, b + 1)
    for col in range(c, d + 1)
    if row * 200 + col not in exit_tiles
]
```

Then clone an already-correctly-configured Exit Grid object's full 104-byte
record (same proto, same Map ID/Player position/Map elevation/Player
direction) for each missing tile, patch only ObjID and tile, insert into
the objects list (tile-ascending, same splice pattern used for walls in
`mcp/docs/map-geometry.md`), and bump the header's `total`/`e0` counts by
the number inserted. This is exactly how the EXPTNL2 corridor's 27-tile
partial grid was completed to full 102-tile coverage.

**Do not use hex-adjacency between Exit Grid tiles as a coverage check** —
it's not what the engine checks, and two placed objects being hex-neighbors
of each other says nothing about whether the hexes between/around them are
covered.
