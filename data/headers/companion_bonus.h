/*
 * companion_bonus.h -- script-applied companion stat bonuses, and their
 * re-application after companion level-ups.
 *
 * WHY THIS EXISTS
 * When a party member levels up, the engine (_partyMemberCopyLevelInfo,
 * verified in fallout2-ce src/party_member.cc) copies baseStats[0..32] and
 * bonusStats[0..32] (SPECIAL_STAT_COUNT = 33: SPECIAL, HP, AP, AC, Sequence,
 * all DT/DR) from that level's stage proto into the companion's own proto.
 * For party members, sfall's set_critter_extra_stat writes straight into that
 * same shared proto (sfall Modules/CritterStats.cpp, SetStatToProto). So every
 * bonus a script adds with set_critter_extra_stat is silently wiped at the
 * companion's next level-up.
 *
 * Bonuses covered here:
 *   - Companion combat implants (dermal / phoenix). The engine only applies
 *     these perks' stat effects to the player, so the doctor scripts
 *     (fcdrfung, rcdrjohn, vcandy) add the DR by hand when implanting.
 *   - Marcus's enhancement from Dr. Henry (schenry.ssl), flagged by the sfall
 *     global SGV_MARCUS_ENHANCED.
 *   - Robot armor plating on Skynet / Cyberdog / K-9 (vcmainwk.ssl,
 *     gcskeetr.ssl), flagged by the SGV_PLATE_* globals in robot_plating.h.
 *
 * The scripts that grant a bonus apply it immediately. gl_companion_bonus
 * re-applies the full set right after a companion's level changes (i.e.
 * right after the engine reset his proto). A granting script that also hands
 * out XP must apply the bonus BEFORE giving the XP: if that XP levels the
 * companion, the level-up then wipes the bonus and the global script puts
 * it back exactly once.
 */

#ifndef COMPANION_BONUS_H
#define COMPANION_BONUS_H

#include "robot_plating.h"

// sfall global (8 chars, saved in savegames): 1 = Dr. Henry enhanced Marcus.
#define SGV_MARCUS_ENHANCED      "MrcsEnhc"

// Saved sfall array: companion PID -> companion level last seen.
#define CB_LEVELS_KEY            "cb_levels"

// Marcus enhancement. PE and AG are raised to 10 (the cap); the rest are
// flat additions. Laser DR is +23: halfway between the +15 used for the
// other damage types and the +30 that would match Cassidy in Advanced
// Power Armor Mk II (Marcus stage 5: 60 -> 83).
#define MARCUS_ENH_SPECIAL_TARGET   (10)
#define MARCUS_ENH_AP               (2)
#define MARCUS_ENH_AC               (10)
#define MARCUS_ENH_SEQUENCE         (4)
#define MARCUS_ENH_DT_NORMAL        (8)
#define MARCUS_ENH_DR_NORMAL        (15)
#define MARCUS_ENH_DT_LASER         (6)
#define MARCUS_ENH_DR_LASER         (23)
#define MARCUS_ENH_DT_PLASMA        (6)
#define MARCUS_ENH_DR_PLASMA        (15)
#define MARCUS_ENH_DT_FIRE          (6)
#define MARCUS_ENH_DR_FIRE          (20)
#define MARCUS_ENH_DT_EXPLOSION     (6)
#define MARCUS_ENH_DR_EXPLOSION     (15)

procedure cb_add_extra(variable who, variable stat, variable amount) begin
   if (amount != 0) then
      set_critter_extra_stat(who, stat, get_critter_extra_stat(who, stat) + amount);
end

// Raise base+extra of a SPECIAL stat to target (never lowers it).
procedure cb_raise_to(variable who, variable stat, variable target) begin
   variable raw;
   raw := get_critter_base_stat(who, stat) + get_critter_extra_stat(who, stat);
   if (raw < target) then
      call cb_add_extra(who, stat, target - raw);
end

// Implant DR for a companion. Mirrors the engine's player-side logic in
// stat.cc, which uses else-if: tier 1 wins if both perks are present.
procedure cb_apply_implants(variable who) begin
   if (has_trait(TRAIT_PERK, who, PERK_dermal_armor_perk)) then begin
      call cb_add_extra(who, STAT_dmg_resist, 5);
      call cb_add_extra(who, STAT_dmg_resist_explosion, 5);
   end else if (has_trait(TRAIT_PERK, who, PERK_dermal_enhancement_perk)) then begin
      call cb_add_extra(who, STAT_dmg_resist, 10);
      call cb_add_extra(who, STAT_dmg_resist_explosion, 10);
   end
   if (has_trait(TRAIT_PERK, who, PERK_phoenix_armor_perk)) then begin
      call cb_add_extra(who, STAT_dmg_resist_laser, 5);
      call cb_add_extra(who, STAT_dmg_resist_fire, 5);
      call cb_add_extra(who, STAT_dmg_resist_plasma, 5);
   end else if (has_trait(TRAIT_PERK, who, PERK_phoenix_enhancement_perk)) then begin
      call cb_add_extra(who, STAT_dmg_resist_laser, 10);
      call cb_add_extra(who, STAT_dmg_resist_fire, 10);
      call cb_add_extra(who, STAT_dmg_resist_plasma, 10);
   end
end

procedure cb_apply_marcus_enhancement(variable who) begin
   call cb_raise_to(who, STAT_pe, MARCUS_ENH_SPECIAL_TARGET);
   call cb_raise_to(who, STAT_ag, MARCUS_ENH_SPECIAL_TARGET);
   call cb_add_extra(who, STAT_max_move_points,      MARCUS_ENH_AP);
   call cb_add_extra(who, STAT_ac,                   MARCUS_ENH_AC);
   call cb_add_extra(who, STAT_sequence,             MARCUS_ENH_SEQUENCE);
   call cb_add_extra(who, STAT_dmg_thresh,           MARCUS_ENH_DT_NORMAL);
   call cb_add_extra(who, STAT_dmg_resist,           MARCUS_ENH_DR_NORMAL);
   call cb_add_extra(who, STAT_dmg_thresh_laser,     MARCUS_ENH_DT_LASER);
   call cb_add_extra(who, STAT_dmg_resist_laser,     MARCUS_ENH_DR_LASER);
   call cb_add_extra(who, STAT_dmg_thresh_plasma,    MARCUS_ENH_DT_PLASMA);
   call cb_add_extra(who, STAT_dmg_resist_plasma,    MARCUS_ENH_DR_PLASMA);
   call cb_add_extra(who, STAT_dmg_thresh_fire,      MARCUS_ENH_DT_FIRE);
   call cb_add_extra(who, STAT_dmg_resist_fire,      MARCUS_ENH_DR_FIRE);
   call cb_add_extra(who, STAT_dmg_thresh_explosion, MARCUS_ENH_DT_EXPLOSION);
   call cb_add_extra(who, STAT_dmg_resist_explosion, MARCUS_ENH_DR_EXPLOSION);
end

// Robot armor plating (see robot_plating.h): DT/DR on every damage type
// except EMP, plus AC.
procedure cb_add_plating(variable who, variable dt, variable dr, variable ac) begin
   call cb_add_extra(who, STAT_dmg_thresh,            dt);
   call cb_add_extra(who, STAT_dmg_thresh_laser,      dt);
   call cb_add_extra(who, STAT_dmg_thresh_fire,       dt);
   call cb_add_extra(who, STAT_dmg_thresh_plasma,     dt);
   call cb_add_extra(who, STAT_dmg_thresh_electrical, dt);
   call cb_add_extra(who, STAT_dmg_thresh_explosion,  dt);
   call cb_add_extra(who, STAT_dmg_resist,            dr);
   call cb_add_extra(who, STAT_dmg_resist_laser,      dr);
   call cb_add_extra(who, STAT_dmg_resist_fire,       dr);
   call cb_add_extra(who, STAT_dmg_resist_plasma,     dr);
   call cb_add_extra(who, STAT_dmg_resist_electrical, dr);
   call cb_add_extra(who, STAT_dmg_resist_explosion,  dr);
   call cb_add_extra(who, STAT_ac,                    ac);
end

// Applies the plating if this robot's flag is set. Call once when the
// mechanic finishes the work, and again only after a level-up reset.
procedure cb_apply_plating(variable who) begin
   variable pid;
   pid := obj_pid(who);
   if (pid == PLATE_PID_SKYNET and get_sfall_global_int(SGV_PLATE_SKYNET)) then
      call cb_add_plating(who, PLATE_SKYNET_DT, PLATE_SKYNET_DR, PLATE_SKYNET_AC);
   else if (pid == PLATE_PID_CYBERDOG and get_sfall_global_int(SGV_PLATE_CYBERDOG)) then
      call cb_add_plating(who, PLATE_CYBERDOG_DT, PLATE_CYBERDOG_DR, PLATE_CYBERDOG_AC);
   else if (pid == PLATE_PID_K9 and get_sfall_global_int(SGV_PLATE_K9)) then
      call cb_add_plating(who, PLATE_K9_DT, PLATE_K9_DR, PLATE_K9_AC);
end

// Mechanic finished plating this robot: remember it and apply the stats.
procedure cb_plate_install(variable who, variable sgv) begin
   set_sfall_global(sgv, 1);
   call cb_apply_plating(who);
end

// Everything a companion should carry on top of his stage proto. Only call
// right after a level-up reset, or the bonuses stack.
procedure cb_reapply_all(variable who) begin
   call cb_apply_implants(who);
   if (obj_pid(who) == PID_MARCUS and get_sfall_global_int(SGV_MARCUS_ENHANCED)) then
      call cb_apply_marcus_enhancement(who);
   call cb_apply_plating(who);
end

#endif
