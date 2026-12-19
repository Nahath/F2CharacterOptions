# SSL Compiler (compile.exe) — Usage Reference

## Critical: the -p flag

**Always compile with `-p`.**  Without it the preprocessor does not run and
`#define`, `#include`, and symbolic constants from `DEFINE.H` / `SFALL.H` are
not expanded.  The compiler exits with "Undefined symbol" errors even for
standard symbols like `REPEAT_FRAMES`.

```
compile.exe -q -p script.ssl -o script.int
```

| Flag | Meaning |
|------|---------|
| `-p` | **Run the C-style preprocessor** (handles `#include`, `#define`, `#ifdef`). Required. |
| `-q` | Quiet — suppress progress output. |
| `-O` | Enable optimiser. Does NOT imply `-p`. |
| `-o <file>` | Output file path. Defaults to same name as input with `.int` extension. |

## Include paths

`DEFINE.H` and `SFALL.H` must be on the include path.  Place them in the same
directory as the `.ssl` file, or pass `-I <path>` to add a search directory.

Common additional headers:
- `define_extra.h` — extra sfall constants (e.g. `LIST_CRITTERS`)
- `MAPS.H` — map index constants

## Script types

| Type prefix | Description | Registration |
|-------------|-------------|--------------|
| `gl_`       | Global script — runs every map | Listed in `ddraw.ini` `GlobalScriptPaths` |
| `hs_`       | Hook script — called by sfall hook points | Same as above |
| (plain name) | Item / critter / spatial script | Entry in `scripts.lst`; ScriptID in proto |

## Global script behaviour

- `game_loaded` fires on: new game, save load, **and every map transition**.
- `set_global_script_repeat(0)` means **every frame** (not disabled).  Use `300` for ~5 s interval.
- SSL `and` / `or` always evaluate both sides (see next section).

## `and` / `or` do not short-circuit: never null-check and use an object in one expression

We compile without `-s`, so in `a and b` / `a or b` **both** sides always run.
`if (obj != 0 and f(obj))` still calls `f(0)` when obj is 0. Depending on the
opcode, that is a log error (`obj_pid(0)`) or an **engine crash**
(`weapon_dmg_type(0)`, the 2026-12-10 unarmed-attack crash; details in
debugging-facts.md "Crashes"). Write it as separate ifs:

```
// WRONG                                   // RIGHT
if (obj != 0 and obj_pid(obj) == P) then   if (obj != 0) then begin
   ...                                        if (obj_pid(obj) == P) then ...
                                           end
```

With an `else` branch, compute a flag first (`v := 0; if (obj != 0) then
v := ...; if (v) then ... else ...`). The same applies inside `#define` macros
and to `x == 0 or f(x)`. Check with `python tools/check_null_guard.py`.

## Compiling all scripts (build.bat)

```bat
@echo off
set COMPILE=C:\path\to\compile.exe
set SCRIPTS=C:\git\f2Mod\data\scripts
for %%f in (%SCRIPTS%\*.ssl) do (
    echo Compiling %%~nxf ...
    %COMPILE% -q -p "%%f" -o "%%~dpnf.int"
)
echo Done.
```
