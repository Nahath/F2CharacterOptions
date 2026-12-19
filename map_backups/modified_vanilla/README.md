# Modified vanilla map files (removed from the game install 2026-11-06)

These are the loose copies of maps that ship with Fallout 2 (inside master.dat)
that had been edited. They were removed from `F2Modding/Fallout 2/data/maps/`
so the game falls back to the vanilla versions in master.dat. Kept here to
restore later. Reference used to identify them: the GOG install's
master.dat/patch000.dat (byte-identical to the modded install's).

| File | What was changed |
|------|------------------|
| ARTEMPLE.MAP / .cfg | Exit grid to EXPTNL2 (5 objects, Map ID 152, tile 20100) |
| MBASE12.MAP / .cfg | 3 Mutant Overlords placed (tiles 26490, 26499, 26697), unscripted |
| MBCLOSE.MAP / .cfg | 3 Mutant Overlords placed (tiles 21720, 22519, 22724), unscripted |
| DEPOLVA.MAP / .cfg | Saved in BIS Mapper; content change not recorded |
| VAULT13.MAP / .cfg | Saved in BIS Mapper; content change not recorded |
| DEPOLVB, ENCPRES, GECKJUNK, REDMENT, VCTYDWTN .cfg | Mapper .cfg files only (these maps don't ship a .cfg) |

To restore one, copy it back into `F2Modding/Fallout 2/data/maps/`.

## Re-modified on purpose (2026-11-12)
`F2Modding/Fallout 2/data/maps/ARTEMPLE.MAP` is loose again: vanilla Arroyo
Temple plus two ground items for in-game testing — vanilla Dynamite (proto 51,
tile 18491) and Dynamite MKII (proto 532 since 2026-12-01, was 536; tile 18493), both next to the entry
tile 18492. Unscripted (sid -1). Delete the loose file to return to vanilla.
