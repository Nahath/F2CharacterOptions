# Editing NPC and Container Inventory in Fallout 2

---

## Two mechanisms

Every item in a container or NPC's barter stock reaches the player through one
or both of these mechanisms:

| Mechanism | What it controls | How to edit |
|-----------|-----------------|-------------|
| **MAP static inventory** | Items present on day-1 of a fresh game | Patch the `.map` file in Python (`install.py`) |
| **Restock script** | Items replenished after being sold/taken | Edit the `.ssl` source, compile, bundle `.int` |

**Restock takes priority over static inventory.**  If an item is in the MAP
but not in the restock script, it disappears after being bought and never
returns.  The canonical approach is: use MAP static inventory for day-1
presence of an item, and include the same item in the restock script so it
returns after being sold.

---

## Restock scripts

### Finding the right script

An NPC's restock script is typically a container object (a "stock box") whose
script runs `check_restock_item(pid, min, max, chance)` on map enter.  The
NPC's talk script then calls `move_obj_inven_to_obj(box_obj, self_obj)` to
transfer all box items to the NPC for barter.

To find the script for a given NPC:
1. Open their talk script source (e.g. `kcsajag.ssl`), look for
   `move_obj_inven_to_obj` — the first argument is the box object.
2. The box object's script is registered in `scripts.lst`. Vanilla sources are
   in `F2Modding/scripts/<area>/` (RPU 2.3.3 sources are under
   `F2Modding/BIS mapper patched (+complementary ressources)/Updated source codes/`).
3. **Check the map actually attaches that script to the box** (`sid`/`script_index`
   at +64/+68 ≠ -1). In vanilla KLADWTWN.MAP Sajag's Kisbox is unscripted, so
   its contents never reach him (see the Sajag example at the end).

### The check_restock_item macro

```ssl
check_restock_item(PID_CONSTANT, min_qty, max_qty, chance_pct)
```

- **PID_CONSTANT** — SSL define from `data/headers/itempid.h`.  These are
  **internal PIDs** (offset 0 of the `.pro` file), not file numbers.  Use
  `inspect_proto` to confirm.  See `proto-format.md` for items where the two
  differ.
- **min_qty / max_qty** — a random target quantity is chosen each cycle.
- **chance_pct** — 1–100; 100 = always restock.

### Editing the restock list

1. Open the script's `.ssl` source in `data/scripts/`.
2. Add, remove, or edit `check_restock_item(...)` calls in `map_enter_p_proc`.
3. Compile:  `compile_ssl("data\scripts\<name>.ssl")`
4. The installer reads the compiled `.int` from `data/scripts/` and bundles it.
   No changes to `install.py` are needed for restock-only edits.

### Header dependencies

Restock scripts compiled from RPU source require a full header chain.
All needed headers are already present in this project:

- `data/headers/` — RPU headers (define.h, command.h, itempid.h, scripts.h, etc.)
- `data/sfall/` — sfall headers (sfall.h, lib.math.h)

Do not delete these.  Compiling any RPU-sourced `.ssl` depends on them.

---

## MAP static inventory

Items are placed directly in a container **or critter's** inventory in the
`.map` file. They appear on day-1 (or, for a critter, are simply carried)
without waiting for a restock cycle. Everything below was re-confirmed (and
one rule newly discovered) while giving Fallout 2 critters (EXPTNL3.MAP)
weapons/ammo/stimpaks directly via binary patching — see
`F2Modding/CURRENT_SESSION.md` for the full debugging narrative, including
how each rule was actually diagnosed (real vanilla-data comparison, a PE/
disassembly crash-address lookup, and a bisection bug hunt), not just the
conclusions below.

**Rules:**

- The proto's `ScriptID` must be `-1`.  A scripted proto in a container's
  static MAP inventory causes a black screen on fresh map load.
- Weapon items (subtype 3) require correct ammo-state in their 8 extra bytes.
  No-ammo weapons (melee, thrown): `ammo_type=0, ammo_count=0xFFFFFFFF`.
  Setting `ammo_count=0` causes a crash on container open.
  See `debugging-facts.md` §"Weapon-type items in container static inventory".
- **The container/critter's own `max_slots` field (offset +76) must be ≥ its
  `inv_count` AND ≥ the highest loaded weapon `ammo_count` inside it, or it
  crashes.** This was already known for the live game (container-open
  crash), but it turns out to apply to **BIS Mapper itself** too — giving a
  critter `inv_count > 0` while leaving its `max_slots` at the default `0`
  (true for every ordinary, previously-unarmed critter) crashes the mapper
  on map load, not just the game on container-open. Fix: always raise
  `max_slots` (e.g. to 200) on any critter/container you're adding
  inventory to, not just ones holding weapons.
- **`proto_pid` (on the item's own object record, offset +44) must be the
  relevant `.lst` file's 1-based LIST POSITION, not the number embedded in
  the filename** — exactly the same rule already known for critters.lst
  (Mutant Overlord had to be registered at list position 484). This was
  masked for most items because position happens to equal the filename
  number, but it provably differs in the low range: `00000008.pro`
  ("Explosive Rocket") sits at items.lst position **14**, not 8;
  `00000007.pro` ("Rocket Launcher") sits at position **13**, not 7 — the
  same low-range file-number-vs-internal-PID exceptions already documented
  in `proto-format.md`/`debugging-facts.md`, just newly confirmed to also
  govern the MAP object's own `proto_pid` field, not only SSL-side internal
  PID uses. Getting this wrong does not silently create the wrong item the
  way a *script-side* PID/file-number mix-up does — it corrupts mapper
  state and crashes on load with `assertion failed: pid != 0, file
  ..\game\Proto.c, line 2579` (BIS Mapper links real game engine proto-
  handling code, complete with its debug assertions). **Always resolve
  through the `.lst` file's position rather than assuming direct
  correspondence** — `tools/map_objects.py`'s `resolve_lst_filename()` does
  this correctly now; reuse it rather than reading a proto by its filename
  number directly.
- **Object `Flags` (+36 on the item's own record) = the proto's `Flags`
  (proto file offset 20), when that value is sane** — that is what vanilla
  maps store. Confirmed on Melchior's inventory in vanilla `MBASE34.MAP`:
  weapon proto 118 and misc proto 462 both have proto Flags `0xA0000008`
  and their map objects carry `0xA0000008`; ammo proto 39 has `0x00000008`
  and its object carries `0x00000008`. (`0x8` is `FLAG_FLAT`, not an
  "in inventory" bit.) An actively wielded weapon additionally gets an
  equip-hand bit (`0x01000000` left / `0x02000000` right).
  **Exception — never copy a garbage proto value:** a real armed raider
  critter (`Raiders2.map`, ObjID 344) had an ammo proto with a bizarre raw
  Flags value (`0xffffefff`); copying that verbatim crashed the mapper on
  load. If a proto's Flags isn't a plausible combination of the `FLAG_*`
  bits in `proto-format.md`, use `0x00000008` instead.
- Misc items' 4 extra bytes are the current charges. Vanilla stores the
  proto's charges value (proto file offset 65) verbatim, even when it is
  junk (proto 462: `0x06060606`). The engine only uses charges when the
  proto has a power type (offset 57 ≠ -1), so `0` is equally safe for an
  item without one.
- Safe subtypes: Armor (0 extra bytes), Drug (4 bytes, 0 valid),
  Misc (4 bytes, 0 valid), Ammo (4 bytes, 0 valid).
- **Whenever you repoint an EXISTING object to a different proto (not
  building a new one from scratch), you MUST update `frm_pid` (offset +32)
  in the same edit, not just `proto_pid` (offset +44).** `frm_pid` is what
  actually gets rendered; `proto_pid` alone drives logical identity and is
  also the only field `walk_map_objects`'s `proto` reads back — so a data
  check that only compares `proto` values can report success while the
  screen shows stale art. This is a real, shipped bug — see
  `debugging-facts.md` §"frm_pid desync" for the full incident. Use
  `tools/map_objects.py`'s `set_object_proto()` for any such patch; it
  writes both fields together from one proto lookup.

The MAP patch is implemented in `install.py`; see the patching recipe in
`map-format.md` for the byte layout. For building NEW inventory items from
scratch (not patching an existing container), use `tools/inventory_items.py`
directly — `build_weapon()`/`build_ammo()`/`build_drug()` already encode
every rule above correctly (flags, `.lst` position resolution, item
structure). `tools/map_objects.py` supplies the underlying `.lst` position
resolution and a self-validating objects-section walker for locating where
to splice the result.

### BIS Mapper crashes on load, not just the live game

The rules above were all originally documented as *game engine*
container-open crashes. They turn out to independently apply to **BIS
Mapper's own map-loading code** too, sometimes with a different (or no)
error message than the game gives:

- `max_slots` too low, or a raw-Flags-copied item: silent crash, no
  message, Windows Error Reporting shows exception `0xc0000005` (access
  violation) somewhere inside generic Borland/C++Builder array-finalization
  runtime code — not diagnostic on its own.
- A `proto_pid` that doesn't resolve to a real `.lst` position: BIS Mapper
  actually surfaces a real message for this one —
  `assertion failed: pid != 0, file ..\game\Proto.c, line 2579`. Treat this
  exact message as a strong signal to check every non-vanilla or
  low-file-number proto reference's `.lst` position first.
- **A `.MAP` filename longer than old 8.3-style short names (e.g.
  `EXPTNL3_before_armaments.map`) causes BIS Mapper to crash on open even
  for byte-identical content that loads fine under a short name** (e.g.
  `EXNL3BAK.MAP`). Confirmed directly: copying a working map file and
  renaming the copy to something longer reproduces the crash with no
  content changes at all. No source-code mechanism for this was found on
  inspection (no MAPS.txt lookup, no filename-based buffer write found) —
  treat it as an established empirical fact rather than a diagnosed root
  cause. **Always use short (≤8 characters + extension) names for any
  test/backup `.map` file you intend to actually open in the mapper.**

---

---

## Stealable-but-not-barterable NPC items

To give an NPC a personal item that can be stolen but never appears in their
barter screen, use the **temp-container pattern** in the NPC's talk script:

```ssl
variable temp_box;

procedure talk_p_proc begin
    // Park personal items before barter
    temp_box := create_object(63, 0, 0);     // proto 63 = generic Container
    move_obj_inven_to_obj(self_obj, temp_box);

    // Load barter items from the barter box into self
    move_obj_inven_to_obj(klam_sajag_box_obj, self_obj);

    // ... dialogue and barter_with(self_obj) ...

    // Return barter items to box, restore personal items
    move_obj_inven_to_obj(self_obj, klam_sajag_box_obj);
    move_obj_inven_to_obj(temp_box, self_obj);
    destroy_object(temp_box);
end
```

The personal items are never in `self_obj` at the moment barter runs, so they
don't appear in the barter screen.  They are restored immediately after.

To give the NPC the item in the first place, use `map_enter_p_proc` with a
local-var guard so it only runs once:

```ssl
#define LVAR_Item_Given (12)   // next free slot after the NPC's existing LVARs

if (local_var(LVAR_Item_Given) == 0) then begin
    set_local_var(LVAR_Item_Given, 1);
    variable item;
    item := create_object(PID_ITEM, 0, 0);
    add_obj_to_inven(self_obj, item);
end
```

**Example (historical, removed in commit b9ee78b):** Sajag (kcsajag.ssl) once had
Advanced Power Armor (PID 348) placed in `map_enter_p_proc` with an `LVAR_APA_Given`
(slot 12) guard and the temp-container pattern in `talk_p_proc`. The project no
longer ships a kcsajag.ssl; Sajag runs vanilla KCSajag.int.

This mirrors the Smitty (The Den) design in vanilla/RPU.

---

## Worked example: Sajag (Klamath) — current state

**Vanilla (this install, no RPU):** the Kisbox container (proto 63, tile 15121 in
KLADWTWN.MAP) is **unscripted** in master.dat's map, so `klam_sajag_box_obj` is
never set and KCSajag's `move_obj_inven_to_obj(klam_sajag_box_obj, self_obj)`
moves nothing. Sajag's barter stock is his **own map inventory**, with no restock
script. See map-format.md §"Sajag's barter inventory".

**Mod:** install.py `build_map_kladwtwn()` adds 3 × Dynamite MKII (PID 532,
unscripted) to Sajag's own inventory in KLADWTWN.MAP (bundled in f2mod.dat).
Bought stock does not come back. A save that has already visited Klamath keeps
its cached copy of the map (data\MAPS\*.SAV / the save slot) and won't see it.

**Historical (RPU era, before b9ee78b):** RPU attaches a restock script to the
Kisbox. The project's former `data/scripts/kisbox.ssl` (now deleted) restocked:
caps 125–250, Power Armor 1, knives, throwing knives, 10mm JHP, stimpaks, super
stimpaks, jerky, beer, booze, leather armor (50%), 10mm pistol, spears, M72
Gauss Rifle 0–2, RadAway — test stock, not vanilla.
