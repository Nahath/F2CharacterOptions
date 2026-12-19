# scripts.lst — Format and ScriptID Rules

## File format

Plain text, one script entry per line, CRLF in the vanilla files. Vanilla format:

```
ai_p1.int       ; Standard AI #1                                # local_vars=0
...
ntRicRom.int    ; New Reno Richard Wright Room Spacial          # local_vars=1
```

How the engine parses each line (fallout2-ce `scriptsLoadScriptsList`,
verified 2026-12-01 from src/scripts.cc):

- **Name** = the text before the first `.int` in the line. The line **must
  contain `.int`**: a line without it never gets a name (the entry is left
  uninitialised). A name longer than 13 characters makes the whole list load fail.
- **local_vars**: if the line contains `#` and `local_vars=`, the number after
  it becomes the script's local-variable count; otherwise 0. The engine **uses**
  this when it runs the script (`_scr_find_str_run_info`:
  `script->localVarsCount = gScriptsListEntries[i].local_vars_num`). A script
  that calls `local_var(N)` / `set_local_var(N, …)` needs `local_vars=` > N here.
- The file opened is `scripts\<name>.int`; scripts are loaded lazily the first
  time they run. Nothing checks at startup that every listed file exists — a
  missing file only errors when that script first executes.

Each line read appends one entry, so a line's **0-based index** is the
`ScriptID` written into a proto's ScriptID field and the `script_index` stored
on map objects. (Whether a blank line consumes an index was not verified; the
vanilla list has no blank or comment-only lines, so don't add any.)

`get_script(obj)` (sfall) returns the index **+ 1** (0 = unscripted).

## This project's entries (2026-12-01)

master.dat and patch000.dat both have 1303 lines (0–1302). Custom lines:

| Index | Line | Notes |
|------:|------|-------|
| 1303 | `reserved.int` | unused placeholder (was the old item-scripted Dynamite MKII) |
| 1304 | `reserved.int` | unused placeholder (was the old "DYNMK2ON" script) |
| 1305 | `npcSargt.int … # local_vars=1` | Sargeant (EXPTNL maps reference this index) |
| 1306 | `scenDoor.int … # local_vars=1` | key card door (EXPTNL maps reference this index) |

Defined once in `install.py` (`CUSTOM_SCRIPTS_LST_LINES`). The placeholders keep
1305/1306 stable; nothing uses 1303/1304 (Dynamite MKII is now unscripted).

## Where scripts.lst lives — game engine vs mapper

### Game engine (runtime)

Loose `data\` files are searched **before** every DAT, mods included
(ddraw.ini: master_patches > critter_patches > mods_order.txt; fallout2.cfg
`master_patches=data`). So:

| Source | Priority |
|--------|----------|
| loose `data/scripts/scripts.lst` | **Highest** — wins whenever it exists |
| `mods/f2mod.dat` → `scripts\scripts.lst` | used only if there is no loose copy |
| `patch000.dat`, `master.dat` | below the mod DATs |

(An earlier version of this doc had the loose file as lowest priority. That was
wrong: in this install the loose list overrode f2mod.dat's, which is how proto
536 (Dynamite MKII's number at the time) ran the old `DYNMK2.int` via ScriptID 1303.)

Current state (2026-12-01): install.py builds the list from patch000.dat's
scripts.lst (master.dat's differs in the `local_vars=` value of 32 vanilla
scripts, and the engine uses that value) + `CUSTOM_SCRIPTS_LST_LINES`, bundles
it in f2mod.dat AND writes the identical list loose (without the trailing
newline, for the mapper). Don't hand-edit the loose list; change install.py.

### BIS mapper

The mapper reads `mapper2.cfg`, which has no mechanism to load custom `.dat`
files (no `mods_order.txt` support, no f2mod.dat awareness).  It reads only:

- Loose files under `master_patches=` (i.e. `data/`)
- `master.dat`
- Its own `f2_res.dat`

It reads the loose `data/scripts/scripts.lst`, never f2mod.dat's copy.

**Consequence:** the loose scripts.lst and the f2mod.dat-bundled scripts.lst
must have identical indices for every entry, or the mapper will write a wrong
script index into the map file.

## Adding a new critter/NPC script (complete workflow)

1. Write the `.ssl` source under `data/scripts/` in the repo root.
2. Compile it to `data/scripts/<name>.int`.
3. Add the line (vanilla format: `<name>.int`, comment, `# local_vars=N`) to
   `install.py` `CUSTOM_SCRIPTS_LST_LINES` (+ `DAT_SCRIPTS` for the .int). The
   installer writes both the f2mod.dat copy and the loose copy.
4. Copy the compiled `.int` to the game's loose `data/scripts/` folder (for the mapper;
   `LOOSE_SCRIPTS` in install.py does this). A loose copy overrides f2mod.dat's,
   so keep them identical.
5. (The installer already strips the trailing newline from the loose copy — see bug below.)
6. Run `install.py` to rebuild f2mod.dat.

### scripts.lst trailing blank line — mapper duplicates last entry

**Bug:** The BIS mapper duplicates the **last** entry in scripts.lst if the file
ends with a blank line (i.e. a trailing `\r\n` that produces an empty final element
after splitting).

**Symptom:** The newest script appears twice in the mapper's script picker; no other
scripts are affected.

**Fix:** The file must end with the last real character of the last entry, with no
trailing newline — matching the vanilla convention used in `patch000.dat`:

```python
with open("scripts.lst", "rb") as f:
    content = f.read()
content = content.rstrip(b"\r\n")   # strip all trailing newlines
with open("scripts.lst", "wb") as f:
    f.write(content)
```

**Verified:** `patch000.dat`'s `SCRIPTS.LST` ends at byte `0x31` (`1`) with no
trailing newline.  Our loose file must match this convention.

## Item scripts and explosives

An item whose object has a script never reaches the engine's explosive code
(`_obj_use_radio` runs its `use_p_proc` and stops). Explosive items must be
unscripted and registered with sfall `item_make_explosive` instead — see
debugging-facts.md §"Dynamite MKII".

## Counting lines in Python

```python
text_lines = scripts_lst.replace(b"\r\n", b"\n").split(b"\n")
if text_lines and text_lines[-1] == b"":
    text_lines = text_lines[:-1]   # strip trailing empty element
next_index = len(text_lines)       # index of the entry you are about to append
```
