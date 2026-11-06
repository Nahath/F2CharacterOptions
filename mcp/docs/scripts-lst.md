# scripts.lst — Format and ScriptID Rules

## File format

Plain text, one script entry per line.  Line endings can be LF or CRLF.

```
; This is a comment — the semicolon is NOT the entry
ai_p1                   ; Standard AI  #1
...
dynamitemk2
```

A line's **0-based index** (counting from the very first line, including blank
and comment lines) is the `ScriptID` value written into a proto file's
ScriptID field.

## Where scripts.lst lives — game engine vs mapper

These two consumers use **different** copies of scripts.lst and have **opposite** priority rules.

### Game engine (runtime)

The engine uses the highest-priority copy it can find, following `mods_order.txt`
(last entry = highest priority).

| Source | Priority (typical setup) |
|--------|--------------------------|
| loose `data/scripts/scripts.lst` | **Lowest** — overridden by any .dat that contains one |
| `f2mod.dat` → `scripts\scripts.lst` | **Highest** (last in mods_order.txt) |

**Always bundle a complete scripts.lst inside f2mod.dat.**  If f2mod.dat does
not contain one, the engine falls back to the loose file instead of the more
complete version inside any other DAT, causing "Couldn't open scripts\<X>.int"
errors on map load.

### BIS mapper

The mapper reads `mapper2.cfg`, which has no mechanism to load custom `.dat`
files (no `mods_order.txt` support, no f2mod.dat awareness).  It reads only:

- Loose files under `master_patches=` (i.e. `data/`)
- `master.dat`
- Its own `f2_res.dat`

**The mapper reads the loose `data/scripts/scripts.lst` — this is the HIGHEST
priority source for the mapper** (overrides master.dat).  It never sees
f2mod.dat's bundled copy.

**Consequence:** the loose scripts.lst and the f2mod.dat-bundled scripts.lst
must have identical indices for every entry, or the mapper will write a wrong
ScriptID into the map file and the game will load the wrong script at runtime.

## Adding a new critter/NPC script (complete workflow)

1. Write the `.ssl` source under `data/scripts/` in the repo root.
2. Compile it to `data/scripts/<name>.int`.
3. Add the entry to **both**:
   - The loose `data/scripts/scripts.lst` in the game folder (for the mapper)
   - `install.py` `DAT_SCRIPTS` + the append block (for f2mod.dat, used by the game)
   - Both must place the script at the **same 0-based index**.
4. Copy the compiled `.int` to the game's loose `data/scripts/` folder (for the mapper).
   The game engine finds the `.int` inside f2mod.dat at runtime; the mapper needs the
   loose copy to show the script in its picker and to execute it.
5. **Ensure no trailing blank line** in the loose scripts.lst (see bug below).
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

## Adding a new item script

1. Find the last line index in the base scripts.lst (e.g. rpu.dat's copy has
   1558 lines → valid indices 0–1557).
2. Append your entry: `dynamitemk2` (filename without `.int` extension).
3. New entry is at index 1558 — write `ScriptID = 1558` into the proto.
4. Bundle the modified scripts.lst inside f2mod.dat at `scripts\scripts.lst`.

## Counting lines in Python

```python
text_lines = scripts_lst.replace(b"\r\n", b"\n").split(b"\n")
if text_lines and text_lines[-1] == b"":
    text_lines = text_lines[:-1]   # strip trailing empty element
script_id = len(text_lines)        # index of the entry you are about to append
```

## local_vars comment

Some tools write `# local_vars=N` as a trailing comment.  The Fallout 2 engine
ignores it; the compiled `.int` file's header contains the actual local variable
count.  For item scripts with no top-level `variable` declarations, `local_vars=0`.
