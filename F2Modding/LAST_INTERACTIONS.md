# Last Interactions

---
**User:** Wait, no new perks. Are you sure?

**Assistant:** Yes. Four new sfall fake perks exist: gl_fastreload.ssl registers Fast Reload, Mass Lobber, Tactician, Brute Force via set_selectable_perk_npc; added in commits 6360496, 1f84a0d, 4bf2ebc; installed f2mod.dat contains gl_fastreload.int, hs_calcapcost.int, hs_combatdamage.int. Only Fast Reload is offered at any level (on game load); Mass Lobber L9/ST5, Tactician L12/CH6, Brute Force L24, checked when the charscreen opens. Not confirmed in game. Heave Ho was a change to a vanilla perk (Perks.ini), not a new one.

---
**User:** OK. One more change I want to explore, but this one might be complicated. I want "Comprehension to make it so books always give at least two skill now matter how high your skill is. It needs a line at the bottom that says "Also, books will always give at least two skill", and you'll have to look into the functionality of how reading works.

**Assistant:** Implemented (not tested in game, not committed). New data/scripts/hs_useobj.ssl (HOOK_USEOBJ): player + Comprehension + not in combat + one of the 5 vanilla books; if vanilla gain (computed exactly as engine: (100-skill)/10, x1.5 with Comprehension) < 2, script does the read itself with 2 skill points (set_critter_skill_points, 300 cap), fade, (11-IN) hours, messages 800 + book msg, returns 1 (book consumed); else engine handles it. install.py: DAT_SCRIPTS += hs_useobj.int; perk.msg 1182 = vanilla text + '  Also, books will always give at least two skill'. Installed + verified in f2mod.dat. Flags: '2' = 2 skill points (tagged skill shows +4%); no map_update call; game_time_advance processes event queue; 300 cap still applies; text has no period (literal).

---
**User:** Add the closing period. Everything else looks like it should.

**Assistant:** Added the period to perk.msg 1182 in install.py, reinstalled, verified the text in f2mod.dat. Not tested in game, not committed.
