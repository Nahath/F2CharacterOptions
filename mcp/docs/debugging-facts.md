# Verified Debugging Facts — f2Mod Session

Hard-won facts from the f2Mod development session.  These are the things that
caused crashes or wasted hours when wrong.

## frm_pid desync — patching proto_pid alone leaves stale art on screen, no error, no crash

**What happened**: while hand-editing a custom map's wall pieces (patching
an existing wall object's proto to a different variant, e.g. swapping wall
style 198 for style 192), a quick patch script only overwrote `proto_pid`
(map object header +44). The map loaded fine, `walk_map_objects` reported
the correct new `proto` value for every patched tile, and a written-up
"100% certain, verified against the file bytes" claim was made on that
basis — and was **wrong**. The user visually confirmed the wall still
looked like one repeated piece.

**Root cause**: `frm_pid` (+32) and `proto_pid` (+44) are two SEPARATE
fields. `frm_pid` is what the renderer actually draws; `proto_pid` only
drives logical identity (blocking, name, script defaults, and — critically
— what `walk_map_objects`'s `proto` field reads). Patching `proto_pid`
alone changes what the object logically *is* without changing what gets
*drawn*. Confirmed directly: dumped both fields for the broken wall and
found `frm_pid` frozen at the SAME value for all 38 patched tiles (the old
piece's art frame) while `proto_pid` correctly varied underneath it.

**Why the "100% certain" data claim was wrong anyway**: the check that was
run (`walk_map_objects` + printing `proto`) is a legitimate, reproducible
query — but it was checking the wrong field for the question being asked
("what does this look like"). A data-level claim is only as good as
whether the field you're reading actually determines the thing you're
claiming. This is a good example of a confidently-wrong data claim that
looked exactly like a validated one until an independent check (the
user's own eyes) caught it.

**Fix / how to avoid this class of bug forever**: never write `proto_pid`
to an existing object without also writing `frm_pid` in the same edit. Use
`tools/map_objects.py`'s `set_object_proto()` for any future proto-swap
patch — it writes both fields atomically from the same proto lookup. See
the callout in `map-format.md`'s object-header table for the field-level
detail.

## Critter Proto Format (empirically verified)

See full layout in `mcp/docs/critter-proto-format.md`.

Key facts:
- Common header is **44 bytes** (11 fields), NOT 32 or 36 bytes.
- `base_stats[35]` start at **offset 48**, not 36. STAT order: ST,PE,EN,CH,IN,AG,LK,MaxHP,MaxAP,AC,UnarmedDmg,MeleeDmg,CarryWt,Sequence,HealRate,CritChance,CritHitMod,DT×7,DR×7,Radiation,Poison,Age,Gender.
- `bonus_stats[35]` at offset 188. **Effective stat = base + bonus.** High-tier critters store most of their real values in bonus_stats (e.g. Pres. Bodyguard base HP=45, bonus HP=954, effective HP=999).
- `skills[18]` at offset 328. Order: SmGuns,BigGuns,EnergyWpn,Unarmed,Melee,Throwing,FirstAid,Doctor,Sneak,Lockpick,Steal,Traps,Science,Repair,Pilot,Barter,Gambling,Outdoorsman.
- `experience` at offset 404, `kill_type` at 408.
- Verified: Sequence == 2×PE and MaxAP == 5 + AG//2 across multiple critters.
- **inspect_proto tool does NOT work for critters** (it reads item protos only).
- DR_EMP = 500 = engine "immune to EMP" sentinel, not a literal percentage.
- Extraction script: `tools/extract_critter_stats.py`. Output: `tools/critter_stats.csv`.
- Top 16 most dangerous generic critters: `F2Modding/dangerous-enemies-top16.md`.

## Crashes

### `#` comment in pro_item.msg → crash on map load
Appending a line starting with `#` to `pro_item.msg` causes a crash when the
game loads any map that displays an item with that message ID.
**Never write comment lines to pro_item.msg.**

### Incomplete scripts.lst → "Couldn't open scripts\<X>.int" + crash
(Recorded while RPU was installed; rpu.dat is no longer in this install.)
The engine used the loose `data\scripts\scripts.lst` instead of rpu.dat's more
complete version, and the loose file shipped with RPU lacked entries rpu.dat
added, so any object whose script was only in rpu.dat's list triggered this error.

**Load order (corrected 2026-12-01):** loose `data\` files are searched
**before** every mod DAT (ddraw.ini: master_patches > critter_patches >
mods_order.txt; fallout2.cfg master_patches=data). A loose scripts.lst therefore
overrides f2mod.dat's copy — bundling one inside f2mod.dat does not help while a
loose one exists (`verify_f2mod` lists loose files that shadow f2mod.dat).
Current state (2026-12-01): install.py builds the list from patch000.dat's
scripts.lst (master.dat's differs in the `local_vars=` value of 32 vanilla
scripts, and the engine uses that value) + `CUSTOM_SCRIPTS_LST_LINES`, bundles
it in f2mod.dat AND writes the identical list loose (without the trailing
newline, for the mapper). Don't hand-edit the loose list; change install.py.

### Missing spatial script → crash on Arroyo worldmap ("A swarm of mantis infesting some spore plants.int")
**Root cause (pre-existing, not introduced by our changes):**
When the player first enters the Arroyo worldmap region after completing the
Temple of Trials, the engine may trigger a worldmap encounter whose description
in `worldmap.msg` is entry `{4013}{}{ A swarm of mantis infesting some spore
plants.}`.  The engine strips the trailing period and appends `.int`, then
tries to open `scripts\A swarm of mantis infesting some spore plants.int`.
That file was never shipped in master.dat, critter.dat, or rpu.dat — it is
simply absent from the entire installation.

The crash is probabilistic (dependent on encounter RNG), so a player who never
triggered that specific encounter wouldn't notice it.  Our script changes did
not alter any existing scripts.lst index — we only append entries at the end
(1303+) — so we could not have caused or prevented this crash.

Fixed by writing a no-op stub `.int` as a **loose file** to `<game>/data/scripts/`.
Bundling the stub inside f2mod.dat is NOT sufficient — the engine opens this script
via direct file I/O (bypassing DAT lookup) so a loose copy is required.
**Source: `data/scripts/a swarm of mantis infesting some spore plants.ssl` → written loose via LOOSE_SCRIPTS in install.py.**

### DontDeleteProtos=0 → loose proto files deleted at startup
The default sfall setting (`DontDeleteProtos=0`) causes the engine to delete any
loose `.pro` file that does not have the ReadOnly filesystem attribute.

Two fixes:
1. **Package all protos inside f2mod.dat** (preferred for distribution).
2. **Set `DontDeleteProtos=1` in ddraw.ini** — protects all loose protos regardless
   of ReadOnly attribute. Required when developing/patching protos as loose files.

**Critical interaction:** If you remove the ReadOnly attribute from a loose proto
(e.g. to patch it) and `DontDeleteProtos=0`, the engine will delete the file on the
next launch, causing a "Can't fopen proto!" crash on map load.

### `x != 0 and f(x)` → engine crash: SSL `and`/`or` do NOT short-circuit
**Verified 2026-12-10 (real crash).** The player's first unarmed attack crashed
the game (fallout2.exe access violation at offset 0x59781 = 0x459781, inside
the engine's `op_metarule_` 0x4594A0–0x4598BB per sfall
`FunctionOffsets_def.h`; debug.log ended at "computing attack..."). Cause, in
hs_itemdamage.ssl:
```
if (weapon != 0 and weapon_dmg_type(weapon) == DMG_fire) then   // WRONG
```
We compile with `compile.exe -q -p` (no `-s`, no `#pragma sce`), so `and` /
`or` evaluate **both** sides. With no weapon, `weapon_dmg_type(0)` =
`metarule(METARULE_W_DAMAGE_TYPE, 0)` still ran and the engine dereferenced
the null object. The `weapon != 0` check protected nothing.

How bad a null object is depends on the opcode:
- `metarule(METARULE_W_DAMAGE_TYPE, 0)` → **crash** (above).
- `obj_pid(0)` → no crash; debug.log gets `op_obj_pid: obj is NULL` and the
  script continues (seen from gl_powerarmor.ssl before its fix).
- Any other opcode: unknown. Don't rely on it either way.

**Rule:** never guard an object and use it in the same `and`/`or` expression.
Use a separate `if`:
```
if (weapon != 0) then begin
   if (weapon_dmg_type(weapon) == DMG_fire) then ...
end
```
or compute a flag first when there's an `else`:
```
is_pa := 0;
if (worn != 0) then is_pa := is_pa_pid(obj_pid(worn));
if (is_pa) then ... else ...
```
The compiler also has `andAlso` / `orElse` (short-circuit, sfall sslc), but
the project uses separate ifs; don't mix styles without asking. Don't add `-s`
globally: it changes the meaning of existing `and`/`or` expressions (sslc
docs warn it can break old scripts).

Fixed so far (2026-12-10): hs_itemdamage.ssl (crash), gl_powerarmor.ssl
(`obj_pid(worn)` when nothing worn), hs_combatdamage.ssl (`obj_type(target)`).
**Scanner:** `python tools/check_null_guard.py` (single- and multi-line
if/while conditions in data/scripts/*.ssl and data/headers/*.h). Run it
before shipping a new or changed script. It's a heuristic: it can't see an
enclosing `if` that already guards the object. Known hits on 2026-12-10 that
are guarded or harmless: vcandy.ssl `Is_Injured(X_Ptr)` lines (inside
`if (X_In_Party)`), vcmainwk.ssl / fsempter.ssl / party.h (the `!= 0` side
isn't passed to a call), command.h:164 (tile number). Not fixed, pending a
decision: hs_stdprocedure.ssl:51/71 (`obj` comes from tile_get_objs) and
vanilla den.h:801-805 (Den macros; none of our scripts use them).

### set_global_script_repeat(0) does NOT disable the script
`set_global_script_repeat(0)` means fire every frame.  Use `300` for ~5 s.

## Compiler

### -p flag is required
`compile.exe -O script.ssl` fails with "Undefined symbol REPEAT_FRAMES" because
the optimiser flag does not enable the preprocessor.
**Always use: `compile.exe -q -p script.ssl -o script.int`**

## sfall opcodes

### set_pc_stat_max, get_sfall_arg, set_sfall_return are direct opcodes
These are NOT macros in SFALL.H — they are native sfall VM opcodes.  Do not
add parentheses around their arguments as if calling a macro.

### SSL and/or are bitwise, not short-circuit
Both sides of `and`/`or` are always evaluated.  For short-circuit behaviour:
```ssl
if (condition_a) then begin
    if (condition_b) then begin
        ...
    end
end
```

## Dynamite MKII (protos 532 inert / 535 armed)

(Was proto 600 with an item script — that never worked: PID 600 was past the
end of items.lst, and the script approach can't reach the explosive code.)

- 532 = proto 51 (inactive dynamite) copy; 535 = proto 206 (armed dynamite) copy.
  (Numbers since 2026-12-01; before that 536/539, after four removed "Super Dynamite" test protos.)
  Both Misc, **ScriptID -1**, cost 1000, darkened art (inven DYNMK2.FRM /
  DYNMK2ON.FRM, ground DYNMK2.FRM). Built by install.py.
- **Armed-dynamite "animation" is palette color cycling, not FRM frames**
  (verified 2026-12-15). Vanilla dynon.frm is 1 frame; it differs from
  dynamit.frm in exactly 18 fuse pixels, all palette indices 238-242
  (fire_slow cycle). The engine animates palette indices 229-254 (fallout2-ce
  cycle.cc: slime 229-232, monitors 233-237, fire_slow 238-242, fire_fast
  243-247, shoreline 248-253, bobber 254). Recoloring art must keep source
  pixels in 229-254 unchanged (install.py `CYCLING_PAL_IDX`) and must never
  map other pixels into 229-255 (`USABLE_PAL_IDX`). Before this, the darkening
  mapped the fuse to static index 220, so the MKII fuse didn't flicker.
- `gl_dynamitemk2.int` calls `item_make_explosive(532, 535, 60, 100)` whenever
  `game_loaded` is true (sfall clears its custom-explosive list on game reset).
- Arming (engine `_obj_use_explosive`, patched by sfall): timer prompt, Traps roll,
  object pid swapped 532 → 535 in place (FID unchanged), timed explosion queued.
  At detonation sfall looks up damage by the **armed** pid; Demolition Expert
  adds +10 min/max as for vanilla dynamite (30–50, sfall defaults).
- Do NOT use `set_dynamite_damage` for a custom explosive: it rewrites the
  engine's vanilla dynamite constants (all regular dynamite) until game reset.
  Do NOT use `explosion(tile, elev, 0)`: max 0 → min 0 → no damage.
- TextIDs 53200/53201 (inert) and 53500/53501 (armed), convention `proto_id * 100`.
- Sold by Sajag (Golden Gecko, Klamath): 3 × 532 in his own map inventory
  (install.py `build_map_kladwtwn`). Not restocked — no vanilla restock for him.
- OFFSET_SCRIPT_ID = 28, OFFSET_COST = 48 (verified against binary of proto 51).

## Weapon-type items in container static inventory — correct ammo state AND max_slots required

The 8 weapon extra bytes (ammo_type + ammo_count) in a MAP-patched weapon item must
be set correctly or the engine crashes when the player opens the container.

**Correct values (confirmed by scanning all weapon items in kladwtwn.map):**

| Weapon class | ammo_type | ammo_count |
|---|---|---|
| No-ammo (melee, thrown) | `0x00000000` | `0xFFFFFFFF` |
| Loaded ranged weapon | ammo proto internal PID | number of rounds loaded |

Setting `ammo_count=0` for a no-ammo weapon causes a crash on container open.
Setting `ammo_count=0xFFFFFFFF` is the correct sentinel for "no ammo loaded."

**Verified examples from kladwtwn.map:** throwing knives (proto 45), knife (proto 4),
spear (proto 7) — `ammo_type=0, ammo_count=0xFFFFFFFF` (true no-ammo weapons).
Power Fist (proto 235) — `ammo_type=25 (Small Energy Cells), ammo_count=38`.
Loaded 10mm pistol (proto 299) — `ammo_type=1, ammo_count=29`.

**Warning:** The Power Fist is NOT a no-ammo weapon despite being melee. It requires
Small Energy Cells. Using `ammo_type=0, ammo_count=0xFFFFFFFF` crashes the engine
when the container is opened. All vanilla map instances use `ammo_type=25, ammo_count=38`.

**Container max_slots must be ≥ ammo_count for loaded weapons.**
The engine appears to validate `ammo_count ≤ max_slots` when opening a container.
If `ammo_count` (e.g. 38 for a Power Fist) exceeds the container's `max_slots` (e.g. 10),
the engine crashes on container open.  Always raise `max_slots` on the container to at
least the weapon's ammo_count before placing a loaded weapon in its static inventory.
(Power Fist: ammo_count=38, so max_slots must be ≥ 38; use 100 as a safe ceiling.)

## PID confusion: file number vs internal PID → wrong item created

Using a file number where an internal PID is expected produces the wrong item with
no error or warning from the engine.

**Example:** Power Armor is stored in `00000014.pro` (file number 14), but its
internal PID field (offset 0) is 3.  Patching kisbox.int to restock PID 14 instead
of PID 74 (leather jacket) caused the game to create the item whose internal PID is
14 — that is file `00000008.pro`, an Explosive Rocket ammo (TextID 1400).

**Rule (corrected 2026-12-01):**
- There is one PID space: internal PID = the proto's 1-based line in items.lst.
- MAP object `proto_pid` field, SSL `PID_X` constants, `check_restock_item(pid, ...)`,
  `create_object(pid, ...)` and `obj_pid(obj)` all use it.
- Only the `.pro` **filename** differs: items.lst lines 1–14 name other files
  (line 3 = `00000014.pro` = Power Armor, line 14 = `00000008.pro` = Explosive Rocket).
  This section used to say MAP `proto_pid` is the file number; that was wrong.

For items 15–531 the file number and internal PID are equal, masking the distinction.
Use `inspect_proto` to read the `PID` field from the .pro file before using any
proto in a script.  See proto-format.md §"Internal PID vs File Number".

## MAP patch + proto with ScriptID → black screen on fresh map load

Patching `kladwtwn.map` to add items of proto 600 (Dynamite MKII, ScriptID=1558)
to the Sajag Kisbox causes a completely black screen on fresh Klamath entry
(character and cursor visible, no tiles).  Existing saves load fine.

**Original conclusion:** a container's static inventory item whose proto has
ScriptID ≠ -1 triggers the black screen; adding "Power Armor T-51b (file 14,
ScriptID=-1)" instead did not.

**Re-assessed 2026-12-01 — the root cause is NOT confirmed.** Two later findings
undermine the test: (1) PID 600 could never resolve at the time, because the
engine finds a proto by its items.lst *line* and items.lst had only 535 lines;
an unresolvable PID alone could explain the failure. (2) `proto_pid=14` is
items.lst line 14 = `00000008.pro` (Explosive Rocket), not Power Armor, so the
control item was a different, resolvable, unscripted proto. The test changed
both variables at once.

**Rule (kept as a safe practice):** items placed in an inventory via MAP
patching should have ScriptID=-1 (install.py's `_add_to_critter_inventory`
enforces it). Dynamite MKII is now unscripted (protos 532/535).

See `map-format.md` for full Kisbox structure and patching recipe.

## Goris body type

All Goris proto variants (152, 319–324) already have PROTO_CR_BODY_TYPE = 0 (Biped)
in vanilla master.dat.  RPU does not override them.  No body-type patching is needed
for `wield_obj_critter` to work.

## MSG_ID conventions

- pro_item.msg ID for a proto = `proto_id * 100` (name), `proto_id * 100 + 1` (description).
- Do NOT use arbitrary IDs — check for collisions with existing entries first.

## GlobalScriptPaths

`ddraw.ini` setting `GlobalScriptPaths=scripts\gl*.int,scripts\sfall\gl*.int`
already covers all `gl_*.int` and `hs_*.int` files by wildcard.  The installer
does not need to modify this setting.

## game_loaded timing

`if game_loaded` in a global script fires on:
1. New game start
2. Save file load
3. **Every map transition**

Use it to set `set_global_script_repeat` and do one-time-per-session
initialisation, but guard stateful operations with checks (e.g. "already
stocked?") because the script will re-run on every map load.

## item_make_explosive silently fails — map-baked SID blocks obj_use_explosive

`item_make_explosive` hooks into `obj_use_explosive`, but the engine calls
`obj_use_radio` first.  The full call chain:

```
protinst_use_item → obj_use_radio → (obj->sid != -1): run use_p_proc, return 0 → STOP
                                  → (obj->sid == -1): return -1 → CONTINUE
                  → obj_use_explosive   ← item_make_explosive hook lives here
```

`obj_use_radio` checks the **object's in-memory `sid` field** — not the proto.
If the object has any sid (even if the script file is empty or has no `use_p_proc`),
`obj_use_radio` runs it and returns 0, and `obj_use_explosive` is never reached.

**Root cause of the silent failure:** Map-placed objects have their SID baked into
the map file at placement time (`obj_new_sid` reads the proto's ScriptID, creates a
script instance, and saves the SID to the map binary).  At load time, `obj_read_obj`
reads the SID directly from the map file — **the proto is not re-consulted**.
Patching the proto's ScriptID to -1 does NOT affect objects already placed on maps.

**Fix (runtime):** In the `game_loaded` handler of a global script, iterate the
player's inventory and clear the SID for any affected items:

```ssl
variable i, item;
for i := 0 to (inven_count(dude_obj) - 1) do begin
  item := inven_nth_item(dude_obj, i);
  if (item != 0 and obj_pid(item) == MY_INERT_PID) then
    set_object_data(item, OBJ_DATA_SID, -1);
end
```

`OBJ_DATA_SID = 0x78` (defined in `define_extra.h`).  Because `game_loaded` fires
on every map transition, this runs before the player can use the item regardless of
which map it was picked up on.

**Alternative fix:** Re-place the item in the mapper after patching the proto's
ScriptID to -1.  The new placement calls `obj_new_sid` against the updated proto,
so the saved SID will be -1 in the map file from then on.

## data\MAPS\*.SAV — working cache, not cleared between sessions

`data\MAPS\` is a working temp directory, separate from slot save directories
(`data\SAVEGAME\SLOT##\`).  The engine writes a `.SAV` for each visited map on
every map transition — even if the player never manually saves.

**The original Fallout 2 exe does not reliably clear this directory between game
sessions.**  If you start a new game after a prior session visited the same maps,
those stale `.SAV` files are loaded, and your mapper-placed items (picked up,
moved, or otherwise changed in the previous run) will be missing or wrong on the
new run.

**This directory is safe to delete when the game is not running.**  Slot saves
in `data\SAVEGAME\` are unaffected — they are an entirely separate copy written
only on manual save.

**Fix for test runs:** Delete `data\MAPS\*.SAV` before each test run to guarantee
a clean map state.  Failure to do so causes confusing "items missing on fresh new
game" bugs that have nothing to do with scripts or protos.

## obj_pid() on critters includes type bits

`obj_pid(critter_obj)` returns the **full** 32-bit PID including the object type
byte in bits 24–31.  The critter type is `1`, so the full PID is
`0x01000000 | file_number` = `16777216 + file_number`.

Comparing a critter PID against a bare file number (e.g., `obj_pid(goris) == 152`)
will **always fail** — the actual return value is `16777368` for Goris base (file
152).  This mistake makes any critter-identity check a silent no-op.

**Correct constant definition:**
```ssl
#define PID_GORIS_BASE  (16777216 + 152)   /* = 0x01000098 */
```

**Items have no type bits** — item type = 0, so an item PID is just its items.lst
line number (e.g., `PID_BRIDGEKEEPERS_ROBES = 524`). That equals the `.pro` file
number for items 15+, but not for items 1–14 (see proto-format.md).

Confirmed from: `fallout2-re` source (`opGetObjectPid` returns `obj->pid` raw),
RPU `critrpid.h` (`PID_GORIS = 16777368`), RPU `party.h`
(`Goris_Ptr = party_member_obj(PID_GORIS)`).

## Strength mechanics and HOOK_ITEMDAMAGE

### Confirmed Strength effects (vanilla Fallout 2)

| Effect | Formula |
|--------|---------|
| Carry Weight | `25 + (ST × 25)` lbs (Small Frame: × 15) |
| Melee Damage (derived stat) | `max(ST − 5, 1)` |
| Starting Unarmed skill | `65 + (AG + ST) / 2` |
| Starting Melee Weapons skill | `55 + (AG + ST) / 2` |
| Starting Hit Points | `15 + ST + (2 × EN)` |
| Weapon min-ST penalty | −20% to hit per missing ST point |

Melee Damage is added to **maximum damage only** (not minimum).  It applies to
**both** unarmed and melee weapon attacks — not unarmed only.  Example: a crowbar
with base 3–10 and Melee Damage 4 becomes 3–14.

Confirmed from: Fallout wiki weapon damage notation, NMA engine calculations,
`tartarus.rpgclassics.com` skill formulas, GOG forum min-ST penalty thread.

### Modifying melee damage with HOOK_ITEMDAMAGE

`HOOK_ITEMDAMAGE` fires whenever the engine retrieves the damage rating of the
player's weapon (including fists).

```
int  arg0 - default min damage (already includes vanilla Melee Damage bonus)
int  arg1 - default max damage (already includes vanilla Melee Damage bonus)
Item arg2 - weapon object (0 if unarmed)
Critter arg3 - the attacker
int  arg4 - attack type
int  arg5 - non-zero if melee weapon

int  ret0 - new min damage (or single fixed value if ret1 not set)
int  ret1 - new max damage
```

**Key detail:** `arg0`/`arg1` already have the vanilla `max(ST − 5, 1)` bonus
baked in.  To replace the formula entirely, subtract the vanilla bonus out first
or just set absolute values directly.

**Pattern for a custom ST-based melee bonus:**
```ssl
procedure hs_itemdamage_proc begin
    variable attacker := get_sfall_arg_at(3);
    if (attacker != dude_obj) then return;
    variable is_melee := get_sfall_arg_at(5);
    if (not is_melee) then return;

    variable st := get_critter_stat(attacker, STAT_st);
    variable cur_min := get_sfall_arg_at(0);
    variable cur_max := get_sfall_arg_at(1);
    /* replace with custom formula */
    set_sfall_return(cur_min);
    set_sfall_return(cur_max + (st - 5));
end
```

Registration: `register_hook_proc(HOOK_ITEMDAMAGE, hs_itemdamage_proc)` in
`game_loaded` block of any global script.

---

## NPC Naming

### Two name layers

| Layer | Source | Scope |
|-------|--------|-------|
| Proto name | `pro_crit.msg` entry at `TextID × 100` | All instances of that proto |
| Script name | `scrname.msg` entry at the script's 0-based scripts.lst index | That specific scripted instance only |

When a critter has a script attached, the engine shows the `scrname.msg` name
instead of the proto name.  This is how all named vanilla NPCs (Sulik, Vic, etc.)
get their individual names without needing unique protos.

### Renaming a specific map instance (no proto clone needed)

**Option A — static name via `scrname.msg`** (persistent, no code):
Add an entry to `scrname.msg` at the line matching the script's 0-based
scripts.lst index.  The engine picks it up automatically.

**Option B — dynamic name via `set_scr_name`** (resets on map leave):
```ssl
procedure map_enter_p_proc begin
  sfall_func1("set_scr_name", "My Custom Name");
end
```
Must be called in `map_enter_p_proc` (not just `start`) because the name
resets whenever the player leaves and re-enters the map.

`set_scr_name` is called from within the critter's own script and affects that
script instance's display name only.  The script must be listed in scripts.lst
and assigned to the critter in the mapper.

---

## NPC Identification — Fast Path

**Goal:** find a named NPC's script index and proto PID so you can gate a hook script on that specific NPC.

### Step 1 — get the scripts.lst index
```
mcp: read_scripts_lst search=<partial name>
```
Returns 0-based line numbers. `get_script(obj)` returns that index **+ 1**
(sfall docs: "line number in scripts.lst, or 0 if the object is unscripted").

Example: `read_scripts_lst search=ascorti` → `809  RCAscort.int` → `get_script` = 810

### Step 2 — get internal_pid (only if needed for obj_pid())
Look up the NPC in `tools/critters.csv` (columns: file_num, internal_pid, name, map).
- internal_pid = `0x01000000 | file_num`
- `obj_pid()` is only needed when `get_script()` alone isn't specific enough (rare).

### Step 3 — runtime gate in hook script
```ssl
if (get_script(target) == 810) then begin   // RCAscort.int = 0-based index 809, +1
    // Ascorti-specific logic
end
```

`get_script(obj)` returns the **1-based** scripts.lst line number (0-based index + 1)
of the script attached to an object. Returns 0 if unscripted, -1 on error. Works on
any object, not just the player. (This doc used to say 0-based; hs_useskill.ssl's
`SID_*` constants already use index + 1, e.g. SID_ASCORTI = 810.)

### Why this is faster than MAP binary analysis
MAP binary parsing (reading the scripts section, tracing SID→script index, scanning object fields)
is complex and error-prone. It's only needed for **static MAP patching**. For runtime hook scripts,
`get_script()` does the lookup in one call with no MAP parsing required.

### When multiple critters share a proto
Many named NPCs use a generic proto (e.g., Ascorti uses "Bureaucrat 2" / file_num 456).
`obj_pid()` alone can't distinguish them. `get_script(target) == <index>` uniquely identifies
the named NPC because each NPC has its own script file.

### NPCs confirmed (scripts.lst 0-based index; `get_script()` returns Index + 1)
| NPC | Script | Index | file_num | internal_pid | Notes |
|-----|--------|-------|----------|--------------|-------|
| Doc Andrew (Vault City) | VCAndy.int | 92 | 468 | 16777684 | — |
| Guards (Ascorti's bar) | RCAscGrd.int | 1113 | 456 | 16777672 | same proto as Ascorti |
| Sgt. Stark (Vault City) | VCStark.int | 122 | — | — | NOT Navarro |
| Sgt. Dornan (Navarro drill sergeant) | Ccdrill.int | 717 | — | — | "Drill Seargant in Colusa/Nevarro" |
| Metzger (The Den, slaver) | dcMetzge.int | 45 | — | — | — |
| Jo (Modoc) | mcJo.int | 101 | — | — | — |
| Mayor Ascorti (Redding) | RCAscort.int | 809 | 456 | 16777672 | — |
| Marge LeBarge (Redding) | RCMarge.int | 693 | — | — | — |
| Dan McGrew (Redding) | RCMcGrew.int | 806 | — | — | — |
| First Citizen Lynette (Vault City) | VCLynett.int | 127 | — | — | — |
| Valerie, Vic's daughter (Vault City) | VCMainWk.int | 971 | — | — | — |
| Festus (Gecko) | GCFestus.int | 130 | — | — | "Festering ghoul" in scripts.lst |
| Rose (Modoc diner) | mcRose.int | 107 | — | — | — |
| Liz (Broken Hills) | hcLiz.int | 596 | — | — | — |
| Intelligent Radscorpion (Broken Hills) | hcScorp.int | 1172 | — | — | only scorpion script in BH |
| Brian, Power Technician (Broken Hills) | hcBrian.int | 1131 | — | — | — |
| Doc Jubilee (NCR) | SCDocJub.int | 462 | — | — | painting = SIpaint.int index 953 |
| Fergus (NCR Congress House receptionist) | SCFergus.int | 520 | — | — | "Welcome to Congress House…" |
| Westin (NCR rancher, NCR3) | SCWestin.int | 470 | — | — | — |
| Raul (Navarro) | CcRaul.int | 1052 | — | — | — |
| Ken Lee (San Francisco) | FCKenLee.int | 855 | — | — | — |
| Big Jesus Mordino (New Reno) | ncBigJes.int | 455 | — | — | — |
| Mr. Salvatore (New Reno boss) | ncSalvat.int | 442 | — | — | — |
| John Bishop (New Reno) | ncBishop.int | 419 | — | — | — |
| Orville Wright (New Reno) | ncOrvill.int | 438 | — | — | — |
| President Richardson (Enclave) | qhPrzRch.int | 802 | — | — | — |

### Doc Jubilee painting — Vault 13 reveal mechanism
- PID 78 (Fuzzy Painting / "Velvet Elvii") has ScriptID=-1 in the proto.
- SIpaint.int (index 953) is attached to the painting OBJECT at runtime by Doc Jubilee's script.
- When the player examines the painting in inventory, SIpaint.int fires and marks Vault 13 on the world map.
- To replicate this for a stolen painting, use `create_object_sid(78, 0, 0, 953)` instead of `create_object(78, 0, 0)`.

### Compiler constraint: parametrized user-defined procedure calls
The F2 SSL compiler (sfall compile.exe) requires parametrized user-defined procedure calls to appear in an **assignment context**. Bare statement calls (`inject(target, pid, want);`) cause "Assignment operator expected." Always assign: `r := inject(target, pid, want);`

---

## Fake Selectable Perks (set_selectable_perk_npc)

### perk_add_mode is a direct opcode, not a metarule
Call as `perk_add_mode(value)` — NOT `sfall_func1("perk_add_mode", value)`.
The metarule form silently fails with `OPCODE ERROR: sfall_func1("perk_add_mode", ...) - metarule function is unknown.` in debug.log, leaving perk_add_mode at its default. The default appears to be `ADD_PERK_MODE_PERK (2)`.

### ADD_PERK_MODE_REMOVE (4) crashes the game on perk selection
Setting `perk_add_mode(ADD_PERK_MODE_PERK + ADD_PERK_MODE_REMOVE)` causes a hard crash when the player selects a fake perk from the level-up dialog. Use `ADD_PERK_MODE_PERK (2)` only. To prevent re-taking a perk, rely on `has_fake_perk_npc` at registration time — if the player already has it, don't call `set_selectable_perk_npc` again on the next game load.

### has_fake_perk_npc is also a direct opcode
`has_fake_perk_npc(critter, name)` returns 1 if taken, 0 if not taken or not registered. It is not defined in SFALL.H — call it directly.

### Registration pattern for player-selectable perks
```ssl
// In game_loaded block:
perk_add_mode(ADD_PERK_MODE_PERK);
if (has_fake_perk_npc(dude_obj, PERK_NAME) == 0) then
   set_selectable_perk_npc(dude_obj, PERK_NAME, 1, IMAGE_INDEX, PERK_DESC);
```
`set_selectable_perk_npc` uses `obj_dude->id` as the owner, bypassing the IsNpcControlled() check, which is what makes it work for the player character.

---

## HOOK_CALCAPCOST facts

### arg4 (weapon) can be non-zero garbage in non-combat contexts
The hook fires during interface redraws (not just combat). In those calls, arg4 is not 0 but is also not a valid object pointer (observed value: 5). Passing it to `obj_pid()` crashes. **Always get the weapon via `critter_inven_obj`** — never trust arg4:
```ssl
if (atktype < 2) then
   wpn := critter_inven_obj(critter, INVEN_TYPE_LEFT_HAND);
else
   wpn := critter_inven_obj(critter, INVEN_TYPE_RIGHT_HAND);
```

### The hook fires multiple times per attack action — arg3 (ap_cost) compounds
HOOK_CALCAPCOST fires for display updates, computing, sequencing, and running phases. Each subsequent firing receives the already-modified cost from the previous firing as arg3. A naive `-2` applied three times gives `5→3→1→1` instead of `5→3`. To compute the reduction idempotently, **read the vanilla AP cost from the proto** instead of from arg3:
```ssl
if (atktype bwand 1) then
   new_cost := get_proto_data(obj_pid(wpn), PROTO_WP_APCOST_2) - 2;
else
   new_cost := get_proto_data(obj_pid(wpn), PROTO_WP_APCOST_1) - 2;
```
`atktype bwand 1 == 0` = primary attack (LWEP1/RWEP1); `== 1` = secondary (LWEP2/RWEP2).

### Detecting throw attacks: use PROTO_FLAG_EXT, not PROTO_WP_ANIM
`PROTO_WP_ANIM` (offset 36) stores the **weapon animation class** (WPN_ANIM_KNIFE=1, WPN_ANIM_PISTOL=5, etc.) — NOT the attack mode.

Attack modes (Swing/Thrust/Throw/Single/Burst/Flame) are packed in **`PROTO_FLAG_EXT` (offset 24)**:
- **Lower nibble** (bits 0–3): primary attack mode
- **Upper nibble** (bits 4–7): secondary attack mode

Confirmed from `fallout2-ce` source (`weaponGetAttackTypeForHitMode` reads `extendedFlags & 0xF` for primary, `(extendedFlags & 0xF0) >> 4` for secondary).

```ssl
variable ext := get_proto_data(obj_pid(wpn), PROTO_FLAG_EXT);
if (atktype bwand 1) then
   is_throw := ((ext bwand 0xF0) == (ATTACK_MODE_THROW * 16));  // secondary
else
   is_throw := ((ext bwand 0xF) == ATTACK_MODE_THROW);           // primary
```
Both `PROTO_FLAG_EXT` and `ATTACK_MODE_THROW` are already defined in `define_extra.h`.

## HOOK_STEAL return values (verified 2026-12-17, sfall MiscHs.cpp StealCheckHook)
- ret0 = 1: force success. Replaces skill_check_stealing_'s result, so the
  engine's normal success path runs (item moved, vanilla steal XP).
- ret0 = 0: force fail (caught).
- ret0 = 2: "steal failed but didn't get caught": jumps to 0x474B18, skipping
  the transfer and XP. **Not a success code.** hs_steal.ssl returned 2 on
  success from c96ad76 until 2026-12-17: "You steal" message shown, item stayed
  on the NPC, no XP. Changed to 1 on 2026-12-17; **confirmed in game
  2026-12-18** (item moves, XP awarded).
- ret0 <= -1 or no return: engine handler.
- ret1 (optional): XP override; if not set, vanilla XP is used. Per the hack
  code, vanilla steal XP grows by 10 per success within one steal session.
- Engine success path (fallout2-ce inventory.cc `_move_inventory` /
  `inventoryOpenLooting`, read 2026-12-17): after a passing check the item is
  moved with itemMove; if that fails (over weight) the item stays and msg 25
  is shown, though our hook has already printed "You steal". Steal XP is
  accumulated (10, +20, +30 ... per moved item) and awarded ONCE when the
  window closes, only if not caught, target not a party member, capped at
  300 - thief's Steal. Caught (ret0 0): window closes, XP for the whole
  session is lost, target script's pickup_p_proc runs.
- Why 2 was used (c96ad76): no source found. The original hs_steal.ssl
  (5f5bd16) documented 1 = force success, 2 = fail silently; the rewrite's
  session notes say "2=success (item transferred)" uncited, and it was never
  tested in game before release.
- Over-weight handling (2026-12-17): hs_steal.ssl now checks carry weight
  before rolling, with the engine's own test (itemAttemptAdd):
  `has_trait(TRAIT_OBJECT, thief, OBJECT_CUR_WEIGHT)` (669 =
  objectGetInventoryWeight) + `item_weight(item)` (sfall -> engine item_weight)
  * quantity > `get_critter_stat(thief, STAT_carry_amt)`. Over: shows
  inventry.msg 25, returns 2 (not caught, no move, no XP), no roll, no
  session penalty. The quantity prompt runs before the hook, so arg4 is the
  chosen amount. **Not yet tested in game** (as of 2026-12-18); the formula
  comes from reading fallout2-ce source, not from an observed over-weight steal.
