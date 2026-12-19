# Fallout 2 MAP File Format — Object & Inventory Items

Verified empirically from RPU kladwtwn.map.  All integers are **big-endian**.

---

## MAP file layout (high level)

```
[Header]         316 bytes for kladwtwn.map: 236 fixed + 20 global_vars * 4
[Tile data]      40,000 bytes per PRESENT elevation (10,000 tiles × uint16 roof + uint16 floor);
                 header flags bits 0x2/0x4/0x8 mark elevations 0/1/2 absent
[Scripts section] variable
[Objects section] variable — see below
```

The header contains no byte-offset fields pointing into later sections.
Everything is parsed sequentially.

**Header details (kladwtwn.map):**
- Offset 0x00: version = 20
- Offset 0x04: filename = "KLADWTWN.MAP" (16 bytes)
- Offset 0x14: default_player_pos (NOT num_local_vars — install.py reads this at 0x14 for the
  ObjID scan upper bound, which is a coincidental mis-use that still works)
- Offset 0x20: num_local_vars = 0 (map has no local vars at end of file)
- Offset 0x30: num_global_vars = 20
- Fixed header ends at 0xEC = 236; global_vars follow (20×4 = 80 bytes); total = 316

**Objects section location:** computable exactly — after the tile data comes
the scripts section (see "Scripts Section format" below), and the objects
section starts right after it. `tools/map_objects.py` `find_objects_header()`
does this; it is verified on all 155 master.dat maps.

---

## Objects section layout (corrected 2026-12-01)

```
uint32   objects_total     ← sum of the three elevation counts (top-level only)
uint32   elev0_count
[elevation 0 top-level objects, each followed by its inventory]
uint32   elev1_count       ← always present, even if the elevation is absent
[elevation 1 top-level objects]
uint32   elev2_count
[elevation 2 top-level objects]
```

(Earlier versions of this doc put all three counts up front; the engine,
fallout2-ce `objectLoadAllInternal`, reads each count right before its
elevation's objects.)

**Inventory items are NOT counted in any elevation count.** Each object's
`inv_count` (+72) items follow it inline as (uint32 quantity, object record
[+ that item's own inventory]) pairs.

---

## Object header (88 bytes, big-endian uint32 each)

| Offset | Field        | Notes |
|--------|-------------|-------|
| +0     | ObjID        | Unique per-map ID.  Non-zero. |
| +4     | tile         | Map tile index.  0xFFFFFFFF = in inventory. |
| +8     | x            | Pixel x offset within tile. |
| +12    | y            | Pixel y offset. |
| +16    | sx           | Sub-tile screen x. |
| +20    | sy           | Sub-tile screen y. |
| +24    | frame        | Current animation frame. |
| +28    | orientation  | Facing (0–5). |
| +32    | frm_pid      | Ground-art FID.  For items read from proto at offset 8.  **This is what actually gets rendered** — see the callout below. |
| +36    | flags        | Object flags. For items: the proto's Flags (proto offset 20) verbatim, e.g. 0x00000008 (FLAG_FLAT) or 0xA0000008 (FLAT+LIGHTTHRU+SHOOTTHRU). See inventory-editing.md. |
| +40    | elevation    | 0, 1, or 2. |
| +44    | proto_pid    | Proto ID = **internal PID** = 1-based line in items.lst (type byte in bits 24–31). The .pro filename is whatever that line names, which differs for items 1–14 (e.g. 3 → `00000014.pro`). See proto-format.md. |
| +48    | critter_idx  | 0xFFFFFFFF for non-critters. |
| +52    | light_rad    | |
| +56    | light_int    | |
| +60    | outline      | |
| +64    | sid          | Script instance id: `(type << 24) \| map_script_slot` (type 4 = critter, 3 = item, …). 0xFFFFFFFF = unscripted. Map load never attaches the proto's script when this is -1 (verified 2026-11-12). |
| +68    | script_index | scripts.lst 0-based index of the attached script. 0xFFFFFFFF = none. |
| +72    | inv_count    | Number of items stored inside this object. |
| +76    | max_slots    | Container capacity (from proto or MAP). |
| +80    | unk10        | |
| +84    | unk11        | |

> ## ⚠️ `frm_pid` (+32) and `proto_pid` (+44) must ALWAYS be changed together
>
> **This is what actually got rendered wrong in a real, shipped bug** (see
> `debugging-facts.md` "frm_pid desync"). The two fields serve different
> purposes and the engine/mapper does not cross-check them:
> - `proto_pid` (+44) is the object's **logical identity** — which .pro
>   file governs its name, blocking, stats, script defaults, etc.
> - `frm_pid` (+32) is the **actual art frame drawn on screen**, read
>   independently from the proto at proto-file offset 8.
>
> If you repoint an EXISTING object to a different proto/variant (e.g.
> swapping which wall or scenery piece sits at a tile) by only overwriting
> `proto_pid`, the object will silently keep rendering its OLD art forever
> — nothing errors, nothing crashes, `walk_map_objects` will even report
> the "correct" new `proto` field, because that field only reads
> `proto_pid`. The only way to catch this from data alone is to also
> separately dump and check `frm_pid` at +32 (see `map_objects.py`'s
> `set_object_proto()` in `tools/map_objects.py`, which was added for this
> exact reason — use it, or replicate both writes, for ANY patch that
> changes an existing object's proto). A screenshot will look wrong; a
> naive "did the proto field update?" data check will look right and be
> wrong.
>
> `flags` (+36) conventions are kind-specific and are a SEPARATE concern
> from this bug — walls copy the proto's raw flags verbatim (established
> convention, confirmed safe); items also copy the proto's flags when the
> value is sane, but never a garbage value (see `inventory-editing.md`).

After the 88-byte header: **type-specific extra bytes** (determined by the
item's subtype from its proto):

| Item subtype | Extra bytes | Notes |
|---|---|---|
| 0 Armor     | 0  | |
| 1 Container | 0  | |
| 2 Drug      | 4  | |
| 3 Weapon    | 8  | ammo_type (4 bytes) + ammo_count (4 bytes). For no-ammo weapons: ammo_type=0, ammo_count=0xFFFFFFFF. For loaded ranged weapons: ammo proto PID + round count. ScriptID=-1 required in proto or black screen on load. |
| 4 Ammo      | 4  | |
| 5 Misc      | 4  | |
| 6 Key       | 4  | |

Critter objects have 40 extra bytes (total critter object = 128 bytes).

---

## Critter object extra bytes (offsets +88 to +127, verified against EXPTNL.MAP)

Cross-checked against fodev.net's MAP File Format spec, then verified empirically
by decoding all 11 real critter placements in `EXPTNL.MAP` and confirming
`hit_points` exactly matches each proto's effective MaxHP from `critter-proto-format.md`
(Sentry Bot Mark II fn=78 → 120 HP, Enclave Guard fn=291/292 → 200 HP, Enclave Patrol
fn=251 → 150 HP — all matched exactly).

| Offset | Field            | Notes |
|--------|------------------|-------|
| +88    | damage_last_turn | 0 for undamaged critters |
| +92    | maneuver         | 0 observed on all placements |
| +96    | ap               | current action points (roughly proto MaxAP) |
| +100   | results          | 0 observed on all placements |
| +104   | ai_packet        | AI package number from AI.TXT; **overrides proto's AI_packet** |
| +108   | team             | 1 = hostile enemy team on all observed placements |
| +112   | who_hit_me_cid   | -1 (0xFFFFFFFF) = no current target |
| +116   | hit_points       | current HP; set equal to effective MaxHP for a fresh, undamaged critter |
| +120   | radiation        | 0 |
| +124   | poison           | 0 |

**Recipe — adding an unscripted hostile critter (reuse an existing proto):**
1. Pick an existing critter object of the desired proto already on the map (or a similar one) and copy its full 128 bytes verbatim as a template — this guarantees valid `ai_packet`/`team`/`flags`/`fid` without guessing.
2. Change only: `ObjID` (unique — scan existing max and +1), `tile` (target placement), `x`/`y`/`sx`/`sy` (0 unless a pixel nudge is wanted), `orientation`.
3. Leave `sid`/`script_index` at `0xFFFFFFFF` (unscripted — uses proto's default AI/combat behavior only).
4. Set `hit_points` (+116) to the proto's effective MaxHP if not copying a full-health template.
5. Insert the 128-byte block within the correct elevation's contiguous object run (append at the true end of that elevation's objects is safest), then increment `total` and the matching `e{elevation}` count by 1 in the objects-section header.

**Scripted critter placements** (e.g. named NPCs) additionally set `sid` to
`(4 << 24) | map_local_script_index` (type 4 = critter script) and `script_index`
to the **global scripts.lst index** of the attached `.int`. Confirmed example:
`EXPTNL.MAP` object at tile 17889 (proto 292, Enclave Guard) has
`sid=0x04000001`, `script_index=1305` — this is the Sargeant NPC
(`npcSargt.int`, scripts.lst index 1305) from the key-card-door session.

## Scripts Section format — CONFIRMED (via A/B test adding one scripted critter)

Verified by diffing `EXPTNL3_prescript.map` (0 scripts of any type) against
`EXPTNL3.map` after the user placed one new critter and attached an existing
script (`FCLoGrd.int`, scripts.lst index 1150, "Lo Pan Guard") to it via the
mapper's instance-edit dialog.

**Section header** — immediately follows tile data, 20 bytes, 5 `uint32`
counts in this order: `System(0), Spatial(1), Timed(2), Item(3), Critter(4)`.
When all five are 0, the objects-section header begins immediately after
(no records, no extents, no padding at all). Confirmed for EXPTNL3 at
absolute offset 40236 (right after 1 elevation × 10000 tiles × 4 bytes of
tile data, with 0 global/local vars): `(0,0,0,0,0)` before → `(0,0,0,0,1)`
after (Critter count 0→1).

**Record size confirmed: 64 bytes (0x40) for Critter type**, matching
fodev.net. Layout (offsets relative to record start):

| Offset | Field | Confirmed value / meaning |
|--------|-------|----------------------------|
| +0  | sid | `(4<<24) \| local_index` — matches the object's own `sid` exactly |
| +4  | next | `0xFFFFFFFF` (end of list) when this is the only/last record |
| +8  | flags | `0` observed (critter type has no type-specific fields between `next` and the generic tail — spatial/timed do, critter doesn't) |
| +12 | **script_index** | **matches the object's own `script_index` field exactly, and matches the target script's scripts.lst line number exactly** (1150 in both places) |
| +16 | program | `0` on disk (resolved to a runtime pointer at load time) |
| +20 | **owner_id** | **matches the critter object's own `ObjID` exactly** (18 in both places) |
| +24 | local_vars_offset | `0xFFFFFFFF` (-1) on disk, not yet allocated |
| +28 | **local_vars_count** | **matches the script's declared `local_vars=N` in scripts.lst exactly** (9 for FCLoGrd.int, confirmed against the scripts.lst comment) |
| +32 | return_value | `0` |
| +36 | action | `0` |
| +40 | fixed_param | `0` |
| +44 | action_being_used | `0xFFFFFFFF` (-1) |
| +48 | script_overrides | `0` |
| +52 | field_48 | `0` |
| +56 | how_much | `0` |
| +60 | field_50 | `0` |

Three fields were **exactly cross-validated** against independent sources
(the object's own header fields, and the scripts.lst comment for the
attached script), which is strong confirmation this layout is correct, not
coincidental.

**Critter-script local index starts at 1, not 0**, on both maps observed
(EXPTNL.MAP's Sargeant and EXPTNL3's new test critter both got
`sid=0x04000001`). Index 0 appears to be a reserved/unused sentinel.

**Extent allocation:** going from 0 → 1 Critter-script records did **not**
allocate exactly one 64-byte record. It allocated a full **16-slot extent
(1024 bytes)**, wrote the real record into slot 0, and appended an **8-byte
trailer** (`0x00000001, 0x00000000` observed) before the objects-section
header — total Scripts Section growth = 1032 bytes, matching the file's
total +1160 byte delta exactly once the critter object's own +128 bytes are
subtracted. **The 15 unused slots in the extent were NOT zeroed** — they
contained non-zero leftover/uninitialized bytes, so slot content cannot be
used to detect "how many records are valid"; only the section-header count
(and presumably the engine reading exactly `count` records sequentially
from extent start) determines that. The 8-byte trailer's exact meaning is
unconfirmed (candidates: extent count, next-extent pointer) but its value
should simply be replicated as observed for a first-extent allocation.

**Still open / lower priority:** what happens when a *second* scripted
critter is added on the same map (does it reuse slot 1 of the existing
extent, or trigger new allocation logic?) — not yet tested. The 8-byte
extent trailer is the extent's `length` and `next` (fallout2-ce scriptListExtentRead). Neither blocks adding
one new scripted critter to a map that currently has zero critter scripts,
which is now a fully specified, replicable operation.

**Gap closed — see `mcp/docs/map-geometry.md`.** `tools/map_objects.py`
walks the whole file exactly in the engine's read order (header, tile data,
scripts section, per-elevation object lists with nested inventories) and is
verified on all 155 master.dat maps (2026-12-01). `tools/add_map_critter.py`
is built on it: clones an unscripted critter on any elevation, inserts the
clone after the source's whole extent (record + inventory), updates the total
and that elevation's count, creates the clone empty unless `--copy-inventory`,
and re-walks the result before writing. See map-geometry.md for the full
writeup, verified against a 307/307-object clean walk of EXPTNL2.MAP.
`tools/list_map_protos.py`'s PID-frequency scan can also **false-positive**:
it reported 4× "Average Peasant" (proto 66) and 7× "Weak Gun Guard" (proto 71)
on EXPTNL.MAP that do not correspond to real critter objects (verified by a
strict structural scan requiring `flags==0x20000000`, the critter sentinel —
only 11 genuine critters exist: 4× Sentry Bot Mark II, 1× Enclave Guard (291),
5× Enclave Guard variant (292), 1× Enclave Patrol). Coincidental 4-byte PID
matches inside unrelated item/scenery data are the likely cause. Treat
frequency-scan tools as a rough guide, not ground truth, until cross-checked.

---

## A/B confirmation from real mapper edits (EXPTNL2, EXPTNL3)

The user placed one new critter in BIS mapper on two maps and kept pre-edit
backups (`EXPTNL2_before.map`, `EXPTNL3_before.map`), giving a controlled
before/after diff. This **fully confirms** the critter recipe above:

- **File size delta was exactly +128 bytes** in both cases — a single critter
  insertion touches nothing else of variable size (no scripts-section growth,
  since both new critters are unscripted).
- **New object fields exactly matched the proto defaults**, with no guessing
  required: EXPTNL2's new critter (proto 249) got `flags=0x20000800`,
  `ai_packet=10`, `team=1`, `hit_points=175`, `ap=10` — identical to the 6
  pre-existing proto-249 instances on that map. EXPTNL3's new critter (proto
  119, Super Mutant) got `flags=0x20000000`, `ai_packet=47`, `team=1`,
  `hit_points=100`, `ap=9` — the vanilla default critter flags, since it was
  the first critter ever placed on that map (no sibling to inherit from).
  Confirms: **flags/ai_packet/team/hit_points come from the proto, not from
  any encoding decision made at placement time** — cloning or letting the
  mapper place a fresh instance of a proto already gets this right.
- **`sid`/`script_index` were `0xFFFFFFFF`/`0xFFFFFFFF`** on both new critters —
  confirms unscripted placement needs no Scripts Section changes at all.
- **Insertion position is tile-sorted, not appended at the end.** EXPTNL2's 6
  proto-249 critters are stored in ascending-tile order (12502, 12518, 13512,
  13700, **15303 [new]**, 15318, 15911) — the mapper spliced the new object
  into sorted position within its object run, not at the tail. Recommend
  preserving tile-ascending order within an elevation when hand-inserting, to
  match the format's evident convention (not confirmed as a hard engine
  requirement, but cheap to respect).
- **`ObjID` is NOT globally unique on a map.** EXPTNL2's new critter got
  `ObjID=14`, which is *already in use* by a different, unrelated critter
  (proto 243, tile 16519) elsewhere on the same map. The earlier assumption
  in this doc ("ObjID: Unique per-map ID") is **wrong** — or at least not
  enforced by the mapper. `cid` (offset +48, combat id) stayed `0xFFFFFFFF`
  on the new object either way, so per-map ObjID collisions did not visibly
  break anything in this test. Treat ObjID uniqueness as unconfirmed-necessary
  rather than required, but there's no cost to keeping new IDs unique anyway.
- **Objects-section total-count field: CONFIRMED at absolute offset 40256.**
  A third A/B test (adding one scenery object, a Wooden Table, to a map that
  already had a critter) settled this. The dword at 40256 incremented by
  exactly +1 in **all three** independent single-object-add tests so far,
  regardless of object type:
  | Test | Object added | Field @40256 |
  |---|---|---|
  | EXPTNL2 | critter (proto 249) | 276 → 277 |
  | EXPTNL3 | critter (proto 119) | 306 → 307 |
  | EXPTNL3 | scenery (Wooden Table, proto 4) | 307 → 308 |

  The dword immediately after it (offset 40260) exactly mirrors the total in
  every sample observed so far (e.g. 307/307, 308/308) — consistent with it
  being the elevation-0 object count on maps where every object lives on
  elevation 0 (all EXPTNL maps observed so far are single-elevation). The two
  dwords after that (offsets 40264, 40268 — e.g. 426 and 10886) are simply the
  first object's ObjID and tile (EXPTNL3's first object is a wall at tile
  10886); the e1/e2 counts come after all elevation-0 objects (2026-12-01). **Practical rule for hand-inserting an object:**
  increment the dwords at both 40256 (total) and 40260 (elevation-0 count,
  for maps where the object is added to elevation 0) by 1; leave 40264/40268
  untouched.

  **Methodological note that caused a false alarm along the way:** the first
  attempt at this test appeared to show a confusing +2/+128-byte discrepancy.
  The cause was a mismatched baseline, not a format issue — `EXPTNL3_before2.map`
  had been saved from the mapper session that still had the previously-added
  critter loaded (i.e. derived from `EXPTNL3.map`), not from the older,
  critter-less `EXPTNL3_before.map` that was assumed to be its parent. Diffing
  against the correct parent (`EXPTNL3.map`) resolved cleanly to a single
  88-byte insertion with no surprises. **Always verify which saved file is the
  true "before" for a given "after" before trusting a diff** — file timestamps
  and a quick object-set comparison (added/removed) will reveal a
  baseline mismatch immediately, as it did here.

---

## Inventory item slot (qty prefix)

Items stored inside a container have a **4-byte quantity prefix** before the
88-byte header:

```
uint32   qty       ← stack count
[88-byte object header]
[type-specific extra bytes]
[nested inventory items if inv_count > 0]
```

Top-level map objects do NOT have a qty prefix.

---

## Sajag's barter inventory — Kisbox mechanism

> **RPU only — not how this install behaves.** RPU (rpu.dat) is not installed
> in this project. In vanilla `master.dat` KLADWTWN.MAP the Kisbox (ObjID 318,
> tile 15121, abs offset 113948, inventory: 56 Money + 1 Booze) is
> **unscripted** (`sid`/`script_index` = -1). So kisbox.int never runs,
> `klam_sajag_box_obj` stays 0, and KCSajag's `move_obj_inven_to_obj(klam_sajag_box_obj, …)`
> moves nothing: in vanilla, Sajag's barter stock is only **his own inventory**
> (critter 56 "Bad Merchant", PID 0x01000038, script index 80, ObjID 80, tile
> 17917, abs offset 169348; vanilla inventory = 1 ammo + his weapon).
> The mod stocks Dynamite MKII there: `install.py` `build_map_kladwtwn()` →
> `_add_to_critter_inventory()` (3 × proto 532).
> The rest of this section and the next three describe the RPU setup used
> before commit b9ee78b.

**How it works** (confirmed from BGForge RPU source, kcsajag.ssl):

1. `klam_sajag_box_obj` is an exported variable in `kladwtwn.ssl`.
   The engine populates it from the MAP editor object linkage (MAP global-var
   table), not from any runtime SSL code.
2. At `talk_p_proc` start: `move_obj_inven_to_obj(klam_sajag_box_obj, self_obj)`
   moves ALL Kisbox items to Sajag for barter.
3. At `talk_p_proc` end: moves everything back to the Kisbox.

**Adding items to Sajag's barter inventory:**

- **Armor/non-weapon items:** Use BOTH a static MAP item (day-1 stock) AND a
  kisbox.int restock patch (restocks after being sold).
- **Weapon-type items:** Use ONLY a kisbox.int restock patch.  Adding weapons
  as static MAP items causes a black screen on fresh map load (engine requires
  specific ammo-state values in their 8 extra bytes; see debugging-facts.md).

**PIDs (corrected 2026-12-01):** MAP `proto_pid` and `check_restock_item(pid, ...)`
use the same number — the internal PID = items.lst line. Power Armor is PID 3
(file `00000014.pro`); PID 14 is Explosive Rocket (file `00000008.pro`) in both
places. This section used to claim the map uses file numbers; see
proto-format.md §"Internal PID vs File Number".

---

## Kisbox object — verified values in RPU kladwtwn.map

| Field       | Value |
|-------------|-------|
| abs offset  | 158892 |
| tile        | 15121 |
| ObjID       | 318 |
| proto_pid   | 0x0000003F (proto 63, Container) |
| **elevation** | **0** (NOT elevation 1 — earlier doc was wrong) |
| inv_count   | 2  (Money + Booze in vanilla RPU) |
| inv_count field abs | 158964 |
| max_slots   | 10 |
| flags       | 0x20001000 |
| frm_pid     | 10 |
| Items start | 158980 |

## Golden Gecko bookcase — verified values in RPU kladwtwn.map

This is the bookcase closest to the Kisbox in the Golden Gecko bar, confirmed by
direct proto-scan.  Power Fist is inserted into this container.

| Field       | Value |
|-------------|-------|
| abs offset  | 156292 |
| tile        | 15069 |
| ObjID       | 1048 |
| proto_pid   | 70 (Container, bookcase) |
| elevation   | 0 |
| inv_count   | 1 (vanilla: one Misc item) |
| max_slots   | 10 |
| flags       | 0xa0009000 |
| script_pid  | 0xFFFFFFFF (no script) |

**Existing items** (both 96 bytes each: 4 qty + 88 header + 4 Misc/Drug extra):

| i | abs    | proto | subtype | qty | frm_pid | flags      | extra |
|---|--------|-------|---------|-----|---------|------------|-------|
| 0 | 158980 | 41    | Misc    | 56  | 0x03    | 0x00000008 | 0x00  |
| 1 | 159076 | 125   | Drug    | 1   | 0x74    | 0xA0000008 | 0xB8  |

Items end at abs 159172 (insert point for new items).

---

## kisbox.int — restock inventory

(RPU only.) RPU's Kisbox script calls `check_restock_item(pid, min, max, chance)`
on every map enter (subject to a 2-game-day timer) to maintain stock levels;
items bought by the player are restocked by this script. Vanilla KISBOX.SSL
(`F2Modding/scripts/KLAMATH/KISBOX.SSL`) is only a locked/trapped-container
script with no restock, and the vanilla map doesn't attach it anyway (see above).
The project's former restock source `data/scripts/kisbox.ssl` was removed in
commit b9ee78b.

---

## MAP static inventory patching recipe

This was for adding day-1 items to the (RPU) Kisbox MAP object. The working,
self-checking implementation for adding a stack to a critter's inventory is
`install.py` `_add_to_critter_inventory()` (used for Melchior's catalyst in
MBASE34.MAP and Sajag's Dynamite MKII in KLADWTWN.MAP); the record layout
below is the same.

```python
# 1. Read kladwtwn.map (vanilla: master.dat; patch000.dat has no copy)
# 2. Locate Kisbox: scan for PID bytes 0x0000003F at offset +44 of each object,
#    confirm tile==15121
# 3. Walk existing inv_count items to find insertion point (after last item)
# 4. Build item records:
#      rec = bytearray(96)
#      struct.pack_into(">I", rec,  0,      qty)              # qty
#      struct.pack_into(">I", rec,  4+0,    obj_id)           # unique ObjID
#      struct.pack_into(">I", rec,  4+4,    0xFFFFFFFF)       # tile = in-inventory
#      struct.pack_into(">I", rec,  4+32,   frm_pid)          # from proto at offset 8
#      struct.pack_into(">I", rec,  4+36,   proto_flags)      # flags = proto offset 20 (see inventory-editing.md)
#      struct.pack_into(">I", rec,  4+44,   proto_pid)        # internal PID = items.lst line
#      struct.pack_into(">I", rec,  4+48,   0xFFFFFFFF)       # critter_idx
#      struct.pack_into(">I", rec,  4+64,   0xFFFFFFFF)       # sid (unscripted)
#      struct.pack_into(">I", rec,  4+68,   0xFFFFFFFF)       # script_index
#      # bytes 4+80..4+87: unk10/unk11 stay 0
#      # bytes 4+88..95: extra bytes (4 for Misc), leave as 0
# 5. Splice records at insertion point
# 6. Update inv_count at kisbox_abs+72
# 7. Bundle patched map in f2mod.dat as maps\kladwtwn.map
```

---

## Known issue: black screen on fresh Klamath load

**Symptom:** After MAP patching, entering Klamath on a fresh game shows only
the player character and cursor on a black background.  Existing saves (where
the map was already cached from before the patch) load fine.

**Confirmed:** Disabling the MAP patch (not including kladwtwn.map in f2mod.dat)
restores normal rendering.

**Known causes:**

1. **ScriptID ≠ -1** — items whose proto has a non-(-1) ScriptID cause a black screen.
   Fix: only add items with ScriptID=-1 (confirmed working: Power Armor, file 14).

2. **Weapon-type items with wrong ammo state** — a Weapon item whose 8 extra bytes
   contain `ammo_count=0` will crash when the player opens the container.
   **Correct values:** `ammo_type=0x00000000, ammo_count=0xFFFFFFFF` for all no-ammo
   weapons (melee, thrown); for loaded ranged weapons use the ammo proto PID and round
   count.  Confirmed by scanning all weapon items in kladwtwn.map: throwing knives,
   knives, spears, and Power Fist all use `ammo_count=0xFFFFFFFF`.

**Safe item types for MAP patching (confirmed working):**
- Armor (0 extra bytes): ScriptID=-1 required (e.g. Power Armor in Kisbox)
- Misc, Drug: simple 4-byte extra (0 is valid); exist in vanilla Kisbox
- Weapon (no-ammo): 8 extra bytes; set ammo_type=0, ammo_count=0xFFFFFFFF; ScriptID=-1 required.
  Confirmed by vanilla kladwtwn.map (Blades building bookshelf stores throwing knives as
  container static inventory) and f2Mod Buckner House bookcase patch.
