# Current Session

## Task
NEW: robot companion armor plating. 2026-11-24 user proposed unlocking it via the Emperor computer (SF) with Science/Repair 140 + Myron/Skynet/Vic party help; feasibility answered (see F2Modding/CURRENT_SESSION.md). Awaiting user decisions. Previous task below.
Implement the Melchior vial / Dr. Henry / enhanced Marcus sidequest (user approved the proposal with changes), plus re-apply companion bonuses after level-ups, including the companion implant DR bug.

## Progress
Implemented, installed, structurally verified. Not tested in game, not committed.
- Item: Mutagenic Catalyst, proto 538 (items.lst line 538), from proto 329 with Hypo (525) inventory art fedhypo.frm (least seen: 2 placements, both in RNDSHUTL special encounter, no script refs). pro_item.msg 53800/53801.
- Melchior: install.py build_map_mbase34 splices the catalyst into his static inventory in MBASE34.MAP (master.dat copy) -> f2mod.dat. Verified: +96 bytes, inv_count 3->4, rest of file byte-identical.
- Henry: data/scripts/schenry.ssl = vanilla F2Modding/scripts/NCR/SCHENRY.SSL + SCRIPT_REALNAME + SKILL_CONVERSANT define + quest (Node100-102, options in Node001 and Node016, Marcus float after the dialog). msg 200-209. Copied vanilla NCR.H/NCR1.H to data/headers/ncr.h, ncr1.h. Decompile diff vs shipped .int: Henry logic identical; only the project's (RPU) reaction/karma macros and debug strings differ.
- Enhancement: PE/AG raised to 10, AP+2, AC+10, Seq+4, DT/DR normal +8/+15, laser +6/+23 (halfway to parity), plasma +6/+15, fire +6/+20, explosive +6/+15. 3000 XP, applied before the XP.
- Level-up fix: data/headers/companion_bonus.h + data/scripts/gl_companion_bonus.ssl (saved array cb_levels, sfall global MrcsEnhc). Doctor scripts unchanged.
- Docs: mcp/docs/perks-implants.md section added.

- Review pass done (see F2Modding/CURRENT_SESSION.md 'Review pass'): full map walk validated; catalyst map flags changed 0x8 -> proto flags 0xA0000008 to match vanilla; reinstalled.

## Next Step
User tests in game (needs a save that has not entered MBASE34 yet, or a new game).

## Open Questions / Decisions
inspect_proto offsets and flags docs FIXED (MCP server needs restart). Use On removed from catalyst (ExtFlags 0xA000).

## Context
Scratchpad helpers: xmsg.py (DAT read), stats.py, findmelch.py, countuse.py, frm2png.py, patch_schenry.py.


## Emperor robot-plating entry: decisions (2026-11-29)
- New entry under Physics in FSEMPTER (vanilla has none; to be added).
- Only Skynet (robobrain with GVAR_BRAIN_BOT_BRAIN == BRAIN_CYBERNETIC) counts as the robobrain science helper.
- Companion presence in party is sufficient (no companion skill check).
- Installer NPC still undecided. Excluded by user: Navarro (Quincy, Schreber) and Hubologist complex (Crockett - FCCROCKE 'San Fran ELron map').
  Remaining candidates: Valerie (VC), Skeeter (Gecko), Smitty (Den), Eldridge/Algernon (New Reno), Dr. Henry (NCR1), Vic.
- Next: user picks the installer NPC and what the Emperor data unlocks; then message text.

- 2026-11-29: User requested robot plating via Valerie (VC) and Skeeter (Gecko): opening-dialog option gated on Emperor research done + an un-upgraded robot companion in party; $3000, 2 days; dogs also get armor piercing on bite (mechanic mentions teeth afterwards); Emperor success text says find a skilled mechanic; Vic float after Emperor dialog: "I'll bet we could get that armor installed in my daughter's shop". Pending: defense amounts, AP strength, what happens during 2 days (user clarifying). Plan: extend companion_bonus.h (re-apply after level-up), AP via hs_combatdamage or a damage hook.

## 2026-11-29: Robot armor plating IMPLEMENTED (installed, not tested in game, not committed)
- Balance analysis + numbers: mcp/docs/robot-plating-balance.md; model in tools/plating_balance (final_report.py reproduces final_report.txt).
  Skynet DT+3/DR+5/AC+15; Cyberdog DT+18/DR+30/AC+25; K-9 DT+12/DR+15/AC+30 (all damage types but EMP).
  Bite: Cyberdog keeps 30% target DT, -40 DR; K-9 keeps 70% DT. Cyberdog can't reach ~0.93x Goris with AP alone (0.80x avg); K-9 0.91x avg but 1.09x at PL23-24.
- Engine facts verified (fallout2-ce): attackComputeDamage order (mult, /div, /2, difficulty, -DT, DR%); unarmed punch/kick 1..(2+MD), 3 AP; to-hit cap 95; crit = delta/10 + crit stat; torso crit tables (man/robot/dog/deathclaw/SM); _partyMemberIncLevels reads level_pids[level] AFTER increment (first listed stage never used); _adjust_ac adds armor to bonus stats; DR cap 90 (EMP 100).
- sfall HOOK_SUBCOMBATDAMAGE replaces the engine damage loop for ALL attacks (no return = 0 damage) -> NOT used. Bite done in hs_combatdamage by recomputing the unarmed hit (args: arg4 flags, arg6 weapon, arg8 mult, arg9 bullets).
- Files: data/headers/robot_plating.h (constants, sfall globals RbPlRsch/RbPlSkyn/RbPlCdog/RbPlK9__, eligibility macros); companion_bonus.h (cb_add_plating, cb_apply_plating in cb_reapply_all, cb_plate_install); hs_combatdamage.ssl (bite, Tactician applied on top); fsempter.ssl (Physics menu option 300 -> NodePlate, header 311, msgs 300-311, Vic float 310 after dialog when research first read); vcmainwk.ssl (option 400 in Node009 + Node027, msgs 400-409); gcskeetr.ssl (option 800 in Node009, msgs 800-809). Copied vanilla SANFRAN.H/GECKO.H to data/headers. install.py: 3 ints in DAT_SCRIPTS, 3 msg patches.
- Decompile vs shipped: ported patch000-only behavior (Skeeter destroy_p_proc drops fuel cell controller if not traded; Node006 destroys plasma transformer; Valerie Node038 option 257 -> Node033). Remaining diffs = project header macros (SF rep fix amounts in Emperor, day/night hours 7-18 vs 6-18 for Valerie, reaction/karma macros, Swift Learner XP display) -- flagged to user.
- Installed: f2mod.dat 44 files; ints byte-identical to data/scripts builds; msgs complete, no dup IDs; no loose overrides.
- Next: user tests in game. MCP server restart needed for doc index / inspect_proto fix.

## 2026-11-30: Robot plating static verification (no code changes)
- Recompiled hs_combatdamage/fsempter/vcmainwk/gcskeetr/gl_companion_bonus/schenry: byte-identical to installed; all match f2mod.dat; no loose overrides.
- All msg ids referenced by the three dialog scripts exist in DAT msgs (fsempter dup 100-102 is vanilla).
- Critter proto damage type (file offset 412, after body 400/exp 404/kill 408) = 0 for Cyberdog/K-9/Goris stages -> hook's normal DT/DR correct.
- Vanilla precedent for time skip inside dialog node: DCSMITTY Node012 (gfade_out + game_time_advance).
- Remaining: in-game test; commit on request; MCP restart; user decisions on Cyberdog damage shortfall + header-macro side effects.

## 2026-11-30: Start-map dynamite request -> already in place (no changes)
- Re-verified ARTEMPLE.MAP (loose): proto 51 @18491, proto 536 @18493, entry tile 18492. No .SAV caches in data/maps.
- Still open: MKII on map unscripted; loose scripts.lst idx 1303 = old DYNMK2.int. Awaiting user.

## 2026-11-30: Cleanup analysis (findings only; awaiting user decisions)
- Dynamite MKII broken end to end: loose scripts.lst (== patch000 list + 4 lines) idx 1303 = DYNMK2.int (empty start) so proto 536 'use' does nothing; dynamitemk2.ssl itself: explosion(tile,elev,0) -> min=max=0 dmg (fallout2-ce opExplosion: min=1 unless max==0), set_dynamite_damage only patches armed-dynamite constants (sfall Explosions.cpp, reset on load) so it buffs ALL normal dynamite; fixed 10s fuse while held. No vendor since b9ee78b. ARTEMPLE copy sid -1.
- Super Dynamite leftovers live: loose protos 532 (RidiculousPistol, weapon), 533 (no name), 534/535 Super Dynamite; loose DYNMK2.int/DYNMK2ON.int/gl_superdyn.int (+.ssl); gl_superdyn auto-runs (GlobalScriptPaths=scripts\gl*.int); installer appends DYNMK2ON to DAT scripts.lst.
- Heave Ho Perks.ini [35] never written (memory corrected).
- Loose data\data: CITY.TXT, karmavar.txt, VAULT13.GAM == master.dat, override patch000 fixes (VAULT13.GAM lacks GVAR 695 GVAR_PATCH_INVAIDITATOR; karmavar prizefighter gvar; CITY.TXT entrance coords). MAPS.TXT = master + EXPTNL 151-154 (reverts patch000 line 500 saved=No). Other data\data files identical to master (redundant).
- Installer: scripts.lst built from master.dat (patch000 has own list; names identical, local_vars comments differ at 32 idx). DIALOG msgs not in patch000 (ok). fcdrfung build already contains patch000's gvar 361 fix; rcdrjohn patch000==master.
- EXPTNL1-4 unreachable (ARTEMPLE grids vanilla; no worldmap/city entry): Sargeant/key card 537/scenDoor and Mutant Overlord placements unreachable. list_map_objects fails on EXPTNL.MAP (inventory item type 255 at obj 3). npcSargt creates key card via script (data-file rule).
- get_script is 1-based (sfall docs; hs_useskill uses +1 correctly); debugging-facts.md says 0-based (wrong). scripts-lst.md says engine ignores local_vars (unverified).
- Junk: data/scripts *.bak, *_stub.ssl, stub_*.ssl, kladwtwn.ssl/.int; root '-o', ocGoris*, sfall.cfg (stale: gl_klamath, data\scripts paths), dat_*.py, debug_bookcase.py, WallDisplay.png; game data/scripts pngs, define_extra.h, sfall.h; map backups + TMP$MAP#.MAP + ZZWALLTST; empty data/critter.dat dir; art/tiles/grid000.FRM differs from master (purpose unknown).

## 2026-12-01: MAPS.TXT rebuilt, Dynamite MKII rebuilt, docs corrected (not tested in game, not committed)
- MAPS.TXT (loose data\data) = patch000.dat copy + EXPTNL [Map 151]-[Map 154] block (restores patch000 line 500 saved=No). Backup of old file: scratchpad MAPS.TXT.before.
- Dynamite MKII now on the engine explosive path (sfall Explosions.cpp + fallout2-ce proto_instance.cc/queue.cc, fetched 2026-12-01): arming swaps pid in place (FID unchanged), damage looked up by ARMED pid, custom list cleared on game reset, Demolition Expert +10 applies, vanilla dynamite 30-50.
  - 536 inert (from 51) and NEW 539 armed (from 206): Misc, ScriptID -1, cost 1000, TextIDs 53600/53601 and 53900/53901. items.lst now 539 lines.
  - Art: inven DYNMK2.FRM (idx 367), NEW inven DYNMK2ON.FRM (idx 368, darkened DYNON.FRM), ground DYNMK2.FRM (idx 192).
  - data/scripts/gl_dynamitemk2.ssl/.int (DAT): item_make_explosive(536, 539, 60, 100) when game_loaded.
  - Vendor: vanilla KLADWTWN.MAP Kisbox is UNSCRIPTED (sid/script_index -1) so klam_sajag_box_obj is never set; Sajag's barter = his own inventory. install.py build_map_kladwtwn adds 3 x 536 to Sajag (critter 0x01000038, script idx 80). Built map = master + inv_count+1 + 96 inserted bytes only (verified).
  - install.py: _add_to_critter_inventory() generic helper (MBASE34 output byte-identical to before); CUSTOM_SCRIPTS_LST_LINES (1303/1304 'reserved.int' placeholders, npcSargt local_vars=1 (was 0, script uses LVAR 0), scenDoor local_vars=1; all with .int); LEGACY_FILES += DYNMK2.int, DYNMK2ON.int, gl_superdyn.int.
  - Loose scripts.lst lines 1303-1306 replaced with the same lines (head still == patch000; no trailing newline).
  - Recycled: game data/scripts DYNMK2.int/.ssl, DYNMK2ON.int/.ssl, gl_superdyn.int/.ssl; repo data/scripts/dynamitemk2.ssl/.int; F2Modding/scripts/CUSTOM DYNMK2.SSL, DYNMK2ON.SSL, gl_superdyn.SSL, temp.ssl, compile.bat.
  - ARTEMPLE test MKII (sid -1, proto 536) now uses the working design.
- Engine facts verified (fallout2-ce scripts.cc): scripts.lst name = text before '.int' (line without .int gets NO name; >13 chars fails load); '# local_vars=N' IS used (localVarsCount); scripts loaded lazily. So installer's old appended lines (no .int) were broken, masked by the loose list.
- Items: internal PID == items.lst line for all 531 vanilla items; filename differs only for lines 1-14. Map proto_pid = internal PID (docs said file number -- wrong).
- tools/map_objects.py walker fails on vanilla KLADWTWN.MAP too (item type 255 at abs 83156, record misaligned by 4) -> walker bug, not EXPTNL.MAP damage. Not fixed.
- mcp/server.py verify_f2mod: checks 536/539 ScriptID -1, gl_dynamitemk2.int presence, lists loose files shadowing f2mod.dat. MCP server needs restart to load it.
- Docs fixed: debugging-facts (get_script 1-based, load order, MKII section, PID rule, black-screen re-assessment), scripts-lst.md (rewritten), map-format (+64 sid/+68 script_index, proto_pid, Kisbox RPU-only, recipe), proto-format (PID vs file number, rows), inventory-editing (Sajag current state).
- Open: legacy protos 532-535 (decision #2), loose data\data CITY.TXT/karmavar.txt/VAULT13.GAM master copies, installer DAT scripts.lst from master (local_vars differ at 32), junk files, Heave Ho (STR=0, Ranks=1 never written), MKII quantity 3 (chosen, unspecified), in-game test of MKII (arm, drop, detonate damage, Sajag barter on a fresh Klamath visit).

## 2026-12-01 (later): cleanup, Heave Ho removed, map tool fixed (not tested in game, not committed)
- RENUMBERED custom items: Dynamite MKII 536->532, key card 537->533, Mutagenic Catalyst 538->534, armed MKII 539->535; msg IDs 532xx-535xx. Old loose 532-539 .pro recycled (532 RidiculousPistol, 533, 534/535 Super Dynamite gone). Updated install.py constants (LEGACY_ITEM_PROTO_IDS removed; LEGACY_FILES += loose 536-539.pro), gl_dynamitemk2/npcSargt/scenDoor/schenry .ssl (recompiled), ARTEMPLE.MAP test item proto_pid 536->532 (backup scratchpad ARTEMPLE.MAP.before_renum), mcp/server.py, docs. items.lst = 535 lines. No map references any item > 535 (verified with the fixed walker).
- Installer: scripts.lst base = patch000.dat (rpu.dat if present); identical list written loose (no trailing newline). Loose pro_item.msg = the DAT copy (built from master.dat + patches each install); step_update_msg removed.
- Recycled loose data\data files identical to master.dat (AI.TXT ... quests.txt, incl. CITY.TXT/karmavar.txt/VAULT13.GAM) -> patch000 versions now used. Only MAPS.TXT remains.
- Recycled 65 junk files: repo data/scripts .bak/stub/kladwtwn; root -o, ocGoris*, sfall.cfg, dat_*.py, debug_bookcase.py, WallDisplay.png; game data/scripts pngs + define_extra.h + sfall.h; map backups, TMP$MAP#.MAP, ZZWALLTST.*, ZZTESTGD.edg, master-identical KLADWTWN/RAIDERS2/REDDTUN .cfg; art/tiles/grid000.FRM (= BIS mapper f2_res.dat's copy, overrode game's); empty data\critter.dat dir; old superdyn tooling, WorkingFolder/work DYNMK2 art, tools/create_dynamitemk2_proto.py.
- Heave Ho dropped: sfall\Perks.ini recycled, ddraw.ini PerksFile commented out (vanilla default), memory updated.
- MAP TOOL FIXED (tools/map_objects.py): objects header located exactly by parsing the scripts section (5 lists, ceil(n/16) extents x 16 records + 8; record 64, Spatial 72, Timed 68); objects read per elevation (total, then count+objects for each of 3 elevations — the old 'total==e0' scan broke on multi-elevation maps); scenery extras Door +4, Stairs/Elevator/Ladders +8 (old all-0 was wrong); exit grids = misc pid 0x10-0x17; proto lookup through loose data + f2mod + patch000 + master; inventories returned nested; walk must end exactly at EOF. Verified: all 155 master.dat maps, EXPTNL1-4, ARTEMPLE, patched KLADWTWN/MBASE34. ITEM_SIZE_OVERRIDE hack removed. mcp list_map_objects: finds maps in DATs, elevation + inv columns, show_inventory, proto filter matches inventory items. Docs (map-geometry, map-format) corrected. Backup of old module: scratchpad map_objects.py.before.
- Not done: tools/add_map_critter.py still has its own heuristic header scan (single-elevation only). MCP server restart needed for new tools.

## 2026-12-01 (later): add_map_critter.py fixed; perk list compiled
- tools/add_map_critter.py rewritten on map_objects (exact parse, any elevation, clone inserted after source's full extent incl. inventory -- old version spliced it INSIDE the source's inventory and copied inv_count; updates total + that elevation's count; --copy-inventory optional; re-walk self-check before write; --elevation, --game-root). Tested on scratch copies: EXPTNL (tile 16928 -> 16930, empty and with inventory) and MBASE34 elevation 1. Live maps untouched.
- Perks in the mod (from source): NEW fake perks Fast Reload (any level), Mass Lobber (ST>=5, L>=9), Tactician (CH>=6, L>=12), Brute Force (L>=24) [gl_fastreload, hs_calcapcost, hs_combatdamage]; CHANGED Bonus HtH Damage (+2/rank on top of engine's +2 => +4), Bonus Ranged Damage (+1/rank on top => +3), Pyromaniac (fire weapon min/max x1.4) [hs_itemdamage], Thief (gates custom steal system, hs_useskill) + perk.msg 1103/1105/1202/1206; companion implants (vcandy/rcdrjohn/fcdrfung) apply Dermal/Phoenix implant perks to companions; Heave Ho dropped. None verified in game.

## 2026-12-01 (later): Comprehension book minimum (not tested in game, not committed)
- Researched book reading: fallout2-ce _obj_use_book (increase=(100-skill)/10; <=0 -> msg 801; Comprehension x150/100; skillAddForce per point = proto skills[]+1, refused at skill>=300; fade, (11-IN)h, map_update, msgs 800+802..806; book consumed). sfall Books.cpp only replaces the lookup (BooksFile unset here).
- NEW data/scripts/hs_useobj.ssl/.int: dude + Comprehension (perk 81) + not in combat + vanilla book pid (73/76/80/86/102); if vanilla gain < 2, performs the read with 2 points itself and returns 1; else engine path.
- install.py: DAT_SCRIPTS += hs_useobj.int; perk.msg 1182 (= 1101 + perk id) adds '  Also, books will always give at least two skill'. Installed; verified hs_useobj.int and 1182 text in f2mod.dat.
- Doc: mcp/docs/perks-implants.md section added.
- Open: '2' implemented as 2 skill points (tagged = +4%); map_update not replicated; game_time_advance processes queue; needs in-game test (read a book with skill > 80 and Comprehension).
- Comprehension text: closing period added (user confirmed the rest of the design). Reinstalled, verified.

## 2026-12-10: Crash on first attack in temple -> FIXED (installed, not retested in game, not committed)
- Evidence: debug.log ends at "computing attack..."; Windows event log: APPCRASH fallout2.exe c0000005 at offset 0x59781 = 0x459781, inside op_metarule_ (0x4594A0-0x4598BB, sfall FunctionOffsets_def.h).
- Cause: hs_itemdamage.ssl `if (weapon != 0 and weapon_dmg_type(weapon) == DMG_fire)` -- SSL `and` is not short-circuit (compile without -s), so on unarmed player attacks metarule(METARULE_W_DAMAGE_TYPE, 0) runs -> null deref. Dynamite pickup unrelated (as far as evidence shows).
- Fix: nested ifs. Recompiled (826 bytes), install.py rerun, f2mod.dat copy == build.
- Not changed, flagged: gl_powerarmor.ssl:37 `worn != 0 and is_pa_pid(obj_pid(worn))` -> "op_obj_pid: obj is NULL" log spam (non-fatal); hs_combatdamage.ssl:64 `target != 0 and obj_type(target)` -- obj_type(0) null handling not verified.
- Next: user retests unarmed attack in the temple.
- 2026-12-10 (later): same pattern fixed in gl_powerarmor.ssl:37 (flag var) and hs_combatdamage.ssl:64 (is_critter flag). Recompiled, reinstalled; all 3 ints in f2mod.dat == builds. NEW tools/check_null_guard.py (heuristic scanner, 15 hits, rest guarded/harmless). Docs: ssl-compiler.md new section; debugging-facts.md Crashes entry (crash evidence, opcode severity, rule, scanner, known hits).
- Open (user decision): hs_stdprocedure.ssl:51/71 same pattern (obj from tile_get_objs); hs_combatdamage.ssl:94/99 obj_in_party(attacker/target) unguarded (attacker can be 0; obj_pid(0) = log error only); vanilla den.h:801-805 (unused by our scripts).

## 2026-12-15: Armed MKII inventory fuse not animating -> FIXED (installed, not tested in game, not committed)
- User confirmed (12-15): the unarmed-attack crash fix looks good so far; Dynamite MKII works and the darkened art looks right.
- Cause: armed-dynamite flicker is palette color cycling (dynon.frm is 1 frame; 18 fuse pixels at idx 238-242 = fire_slow). darken_pixels mapped them to static idx 220.
- Fix: install.py CYCLING_PAL_IDX = range(229,255); darken_pixels copies those source pixels unchanged (both dither and plain paths). Reinstalled. DYNMK2ON fuse pixels == vanilla; 26 neighboring pixels changed slightly (dither error no longer diffused from the fuse); inert inven + ground DYNMK2.FRM byte-identical to before. Backup of prior f2mod.dat in scratchpad f2mod.dat.before_cycle. Doc: debugging-facts.md MKII section.
- Next: user checks the armed MKII in inventory.

## 2026-12-17: Stealing shows success but item not taken, no XP -> FIXED (installed, not tested in game, not committed)
- User confirmed (12-17): the armed-MKII fuse fix works.
- Cause: hs_steal.ssl returned ret0=2 on success (since c96ad76); sfall: 2 = failed but not caught (skips transfer + XP). Earlier versions used 1 for success.
- Fix: success -> 1, fail stays 0. Recompiled, reinstalled, f2mod.dat == build, no loose override. Doc: debugging-facts.md "HOOK_STEAL return values".
- Not changed: XP stays vanilla (no ret1). Failures still return 0 (caught), unchanged.
- 2026-12-17 (later) review of the 2 -> 1 change: no source supports 2 = success (5f5bd16 version had 1 = success, 2 = fail silently; c96ad76 notes claim "2=success (item transferred)" uncited, "pending test"). sfall MiscHs.cpp + fallout2-ce inventory.cc read. Side effects of 1: items now really move (Thief-perk injected items now obtainable, as designed; death cleanup math still correct); XP awarded at window close only if not caught (vanilla); over-weight success shows our "You steal" msg + engine msg 25, item stays, session_count still +1 (flagged, not fixed). No code changed in this review.
- 2026-12-17: user approved the pre-roll weight check. hs_steal.ssl: arg4 quantity used; engine-equivalent weight test (see debugging-facts HOOK_STEAL section); over limit -> mstr_inventry(25), ret0 2, no roll/session increment. Compiled 3,688 bytes, installed, f2mod.dat == build. Not tested in game, not committed.
- 2026-12-18: user confirmed in game: the steal fix works (item moves). Pre-roll weight check NOT yet verified in game. Docs updated (debugging-facts.md HOOK_STEAL section marks both states). Not committed.
- Next: user tests an over-weight steal (expect inventry.msg 25, window stays open, no roll).
