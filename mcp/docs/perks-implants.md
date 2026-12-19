# Perk System — Combat Implants

Verified from fallout2-ce `stat.cc` and `perk_defs.h`.

## Engine: perk stat bonuses are player-only

`critter_add_trait(critter, TRAIT_PERK, perk_id, 1)` sets the perk flag in the
critter's bitmask and is confirmed by the engine log
(`intextra::critter_add_trait: Adding Perk ... to <name>`).

**However**, the engine's perk-to-stat-bonus logic inside `critterGetStat()`
is gated on the critter being `dude_obj`. For any other critter (companions,
etc.) the perk flag is set but no stat changes follow automatically.

**Fix:** after every `critter_add_trait` for a combat-implant perk on a
companion, call `set_critter_extra_stat` manually to apply the delta.
Guard with `if (target_critter != dude_obj)` so the player (who does get
engine-applied bonuses) isn't double-counted.

## Implant perk IDs and stat bonuses

| ID | Constant                        | Stats changed                                                   |
|----|---------------------------------|-----------------------------------------------------------------|
| 74 | PERK_dermal_armor_perk          | +5 STAT_dmg_resist, +5 STAT_dmg_resist_explosion               |
| 75 | PERK_dermal_enhancement_perk    | +10 STAT_dmg_resist, +10 STAT_dmg_resist_explosion (total)     |
| 76 | PERK_phoenix_armor_perk         | +5 STAT_dmg_resist_laser/fire/plasma                           |
| 77 | PERK_phoenix_enhancement_perk   | +10 STAT_dmg_resist_laser/fire/plasma (total)                  |

**No AC bonus, no CH penalty** from the engine's stat calculator for these
perks. Wikis describe a −1 CH, but that is applied by the NPC doctor scripts
at grant time (not relevant for companions since the scripts don't do it).

## Engine uses else-if, not stacked ifs

```c
// stat.cc (simplified)
case STAT_DAMAGE_RESISTANCE:
case STAT_DAMAGE_RESISTANCE_EXPLOSION:
    if (perkGetRank(critter, PERK_DERMAL_IMPACT_ARMOR))         value += 5;
    else if (perkGetRank(critter, PERK_DERMAL_IMPACT_ASSAULT_ENHANCEMENT)) value += 10;
    break;
case STAT_DAMAGE_RESISTANCE_LASER:
case STAT_DAMAGE_RESISTANCE_FIRE:
case STAT_DAMAGE_RESISTANCE_PLASMA:
    if (perkGetRank(critter, PERK_PHOENIX_ARMOR_IMPLANTS))      value += 5;
    else if (perkGetRank(critter, PERK_PHOENIX_ASSAULT_ENHANCEMENT)) value += 10;
    break;
```

If a critter has **both** tier-1 and tier-2 simultaneously, only tier-1 fires.
The upgrade flow removes tier-1 before granting tier-2 (via `critter_rm_trait`),
which is correct. Manual `set_critter_extra_stat` calls must mirror this:
subtract tier-1 delta after `critter_rm_trait`, add tier-2 delta after
`critter_add_trait`.

## DR cap

`get_critter_stat` clamps all DR stats to 90%. A companion with a naturally
high DR (e.g. Goris: plasma DR 90%) will show no change in logged output even
though the extra stat is correctly set. The bonus is present internally; it
simply has nowhere to go because of the cap.

## Upgrade path — correct delta sequence

```
critter_rm_trait(target_critter, TRAIT_PERK, PERK_phoenix_armor_perk, 1);
// subtract tier-1: extra_stat -= 5
critter_add_trait(target_critter, TRAIT_PERK, PERK_phoenix_enhancement_perk, 1);
// add tier-2: extra_stat += 10  →  net is +10 from base
```

## STAT constants (define.h)

| Constant                    | ID |
|-----------------------------|----|
| STAT_dmg_resist             | 24 |
| STAT_dmg_resist_laser       | 25 |
| STAT_dmg_resist_fire        | 26 |
| STAT_dmg_resist_plasma      | 27 |
| STAT_dmg_resist_electrical  | 28 |
| STAT_dmg_resist_emp         | 29 |
| STAT_dmg_resist_explosion   | 30 |

## Companion level-ups wipe script-added stat bonuses

Verified in source (fallout2-ce `party_member.cc` `_partyMemberCopyLevelInfo`,
`stat_defs.h`; sfall `Modules/CritterStats.cpp`):

- On a companion level-up the engine copies `baseStats[0..32]` and
  `bonusStats[0..32]` (`SPECIAL_STAT_COUNT` = 33: SPECIAL, HP, AP, AC,
  Sequence, all DT/DR; Age/Gender excluded) plus all skills from the next
  stage proto into the companion's own proto. The PID does not change.
- For the player and party members, sfall's `set_critter_extra_stat` writes
  straight into that shared proto (other critters get a per-object copy).
- So every companion DR bonus the implant doctors add is lost at the next
  level-up, while the perk itself stays.

Fix: `data/scripts/gl_companion_bonus.ssl` + `data/headers/companion_bonus.h`.
The global script tracks each party member's level (saved sfall array
`cb_levels`) and, when it changes, re-applies the bonuses implied by the
companion's implant perks (and Marcus's Dr. Henry enhancement, sfall global
`MrcsEnhc`; and robot armor plating, sfall globals `RbPlSkyn` / `RbPlCdog` /
`RbPlK9__`, see robot-plating-balance.md). The doctor scripts still apply the bonus at grant time. A granting
script that also gives XP must apply the bonus first. Saves where a wipe
already happened before this fix are not repaired (first sighting only records
the level).

## Comprehension — minimum book gain (2026-12-01, not yet tested in game)

Vanilla book reading (fallout2-ce `_obj_use_book`, 0x49B9F0; sfall's Books
module only swaps the pid → skill/message lookup when `BooksFile` is set, which
it isn't here):

- `increase = (100 - skill value) / 10`; if `<= 0` → proto.msg 801 "You learn
  nothing new." and no points.
- Comprehension: `increase = 150 * increase / 100` (so 1 stays 1).
- `skillAddForce` × increase: each call adds 1 to the proto's base skill points
  (`proto->critter.skills[skill]`), refused once the skill value is ≥ 300. A
  tagged skill shows 2% per point.
- Fade out, `(11 - IN)` hours pass, map_update, fade in, messages 800 + the
  book's message (802–806); the book is consumed (return 1).
- In combat: message 902, nothing else.

Mod: `hs_useobj.ssl` (HOOK_USEOBJ). For the player with Comprehension, outside
combat, reading one of the 5 vanilla books: if the vanilla result is < 2 points,
the script does the whole read itself with 2 points
(`set_critter_skill_points` = the same proto field, with the 300 check), fades,
`game_time_advance((11 - IN) hours)`, shows 800 + the book's message, and
returns 1 so the engine removes the book. Otherwise the engine handles it.
Differences from the engine path: `game_time_advance` also processes the event
queue; the engine's map_update call is not replicated (no script opcode for it).
perk.msg 1182 (Comprehension description = 1101 + perk 81) gets the extra
sentence.
