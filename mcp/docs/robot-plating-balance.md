# Robot armor plating: balance analysis and chosen numbers

Feature: the Emperor computer (San Francisco, `fsempter.ssl`, Physics > Robotics)
holds the plating research; Valerie (Vault City, `vcmainwk.ssl`) or Skeeter
(Gecko, `gcskeetr.ssl`) install it on Skynet, the Cyberdog or K-9 for 3000 caps
and two days. Plated dogs also get an armor-piercing bite. Constants live in
`data/headers/robot_plating.h`; stats are applied by `cb_apply_plating` in
`data/headers/companion_bonus.h` (re-applied after level-ups by
`gl_companion_bonus`); the bite is in `data/scripts/hs_combatdamage.ssl`.

Design goals (user, 2026-11-29):
1. Plated Skynet: slight survival advantage over Cassidy in Advanced Power Armor Mk II.
2. Plated dogs: slight survival advantage over plated Skynet.
3. Plated dogs: slightly less damage than Goris (via armor piercing on the bite).

## Chosen numbers

| Robot | DT (all but EMP) | DR (all but EMP) | AC |
|-------|------------------|------------------|----|
| Skynet   | +3  | +5  | +15 |
| Cyberdog | +18 | +30 | +25 |
| K-9      | +12 | +15 | +30 |

DR is still capped at 90 by the engine (`gStatDescriptions`, EMP cap 100).

| Bite (plated dog, unarmed) | Target DT that still applies | Target DR ignored |
|---|---|---|
| Cyberdog | 30% | 40 points |
| K-9      | 70% | 0 |

The dogs need separate numbers: one shared set put K-9 50-85% ahead of Skynet
(not "slight") while keeping the Cyberdog only just ahead.

## Results (player levels 18-30, where SF/Emperor content happens)

Survival ratios, min / mean / max over PL 18-30 and three enemy scenarios:

| Comparison | min | mean | max |
|---|---|---|---|
| plated Skynet / Cassidy + APA Mk II | 1.018 | 1.071 | 1.138 |
| plated Cyberdog / plated Skynet     | 1.022 | 1.078 | 1.218 |
| plated K-9 / plated Skynet          | 1.039 | 1.102 | 1.236 |

The spread comes from the companions' HP curves, not the plating: Cassidy stops
leveling at PL21 while Skynet keeps gaining HP until PL25, and the dogs top out
earlier (Cyberdog PL20, K-9 PL23) than Skynet. Flat plating cannot track that,
so the ratio is smallest where the reference companion has just leveled.

Damage per combat turn against late-game targets, dog / Goris:

| Dog | mean before | mean after bite AP | worst level after |
|---|---|---|---|
| Cyberdog | 0.49 | 0.80 | 1.07 (PL20 only) |
| K-9      | 0.83 | 0.91 | 1.09 (PL23-24)   |

Rule used for both dogs: get the PL 18-30 average as close to 0.93x Goris as
possible without exceeding Goris by more than 10% at any level.
- K-9 reaches 0.91x on average.
- **The Cyberdog cannot reach "slightly less than Goris" through armor piercing
  alone.** Its melee damage (21 at max) is half of Goris's (45), so even a bite
  that ignores all armor averages 0.93x but peaks at 1.23x at PL20. The chosen
  bite gives 0.80x. Getting closer would need extra bite damage (melee damage),
  which was not part of the request.
- K-9 already matches Goris at PL23-24 with no armor piercing at all, so any
  armor piercing puts it slightly over him there (1.09x).

Full per-level tables: `tools/plating_balance/final_report.txt`
(regenerate with `python final_report.py` in that folder).

## Model (all formulas verified from source this session)

Data: vanilla protos (`master.dat`; no loose/patch000 overrides for these
critters/items), party.txt stage lists, worldmap.txt Enclave patrol encounter.

- **Damage per bullet** (fallout2-ce `attackComputeDamage`, DamageFormula=0):
  `d = roll * (critMult * ammoMult) / ammoDiv / 2 * difficulty/100 - DT;`
  `if d > 0: d -= d * DR / 100`, with `DR = clamp(DR + ammoDRmod, 0, 100)`.
  Normal hit critMult = 2. `DAM_BYPASS` crits: DT and DR to 20%.
  Weapon perk Penetrate (perk 60, e.g. pulse weapons): DT to 20%.
  Integer division throughout. Enemy difficulty modifier 100 (normal).
- **Unarmed critter attack** (`weaponGetDamage`, `unarmedInitVanilla`):
  punch/kick = random(1, 2 + melee damage), 3 AP. sfall UnarmedFile is off.
- **To-hit** (`attackDetermineToHit`): skill - target AC (+ range terms),
  capped at 95. Unarmed skill (`skillGetValue`) = 30 + 2*(AG+ST) + points.
- **Crits** (`randomRoll`): chance on a hit = (toHit - d100)/10 + crit stat.
  Effect band from d100 + better criticals: 20/25/25/20/10%. Torso tables used:
  man/woman (bypass on effects 1-4, x1.5/1.5/2/2/3), robot (bypass 1,3,4),
  dog (no bypass), deathclaw (bypass on failed EN check, ~50% assumed),
  super mutant.
- **Party leveling** (`_partyMemberIncLevels`): a member gains a level every
  `level_up_every` player levels from `level_minimum`; the engine reads
  `level_pids[level]` after incrementing, so the first listed stage proto is
  never used and members gain at most count-1 levels. Early random level-ups
  are ignored in the model. Level-ups copy stats 0-32 from the stage proto
  (`_partyMemberCopyLevelInfo`), which is why the plating is re-applied.
- **Armor** (`_adjust_ac`): worn armor's AC/DT/DR is added to the critter's
  bonus stats. Cassidy wears APA Mk II (item 349: AC 35, DT 18/19/16/18/15/-/20,
  DR 60/90/70/60/65/-/70).

Survival index = HP / (hit chance * expected damage per enemy shot), averaged
over an attack mix. Three scenarios:
1. Enclave patrol encounter mix (worldmap.txt `NAV_Enclave_Patrol`, weighted by
   its ratios): Avenger 5mm JHP, plasma pistol, G11E, gatling laser, YK32 pulse
   pistol, PPK12 gauss pistol.
2. Broad late-game mix (equal weights): plasma rifle, turbo plasma, YK42B pulse
   rifle, gatling laser, laser rifle, Avenger JHP, minigun 5mm AP, Bozar, gauss
   rifle, rocket, flamer, Jackhammer, the three Enclave pistols, and tough
   deathclaw / nasty floater / tough alien melee.
3. Scenario 2 with attackers at 120 to-hit before AC (so AC matters).
Enemy crit stat 7 (Enclave patrol protos have 6-8). Sensitivity: at crit stat 0
Skynet/Cassidy drops to 0.94 mean; at 15 it rises to 1.19 (Cassidy's man crit
table bypasses armor more often than the robot table).

Damage index = attacks per turn (AP / 3) * hit chance * expected damage,
averaged over targets: Enclave patrol M/F, Enclave guard, tough deathclaw,
powerful mutant, nightkin, robobrain, mercenary (vanilla protos; the Enclave
protos already carry APA / APA Mk II values in their bonus stats).

## Vanilla data notes found during the analysis
- K-9's stage protos (files 472-475) have AC 8-9 vs 33 in its base proto, so
  K-9 loses ~25 AC at its first level-up. Part of why K-9 needs AC +30.
- Skynet's base proto (79) has better DT/DR (Brotherhood combat armor values)
  than its stage protos (combat armor values), so its defenses drop at the
  first level-up.
