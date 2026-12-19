/*
 * robot_plating.h -- robot companion armor plating (f2Mod).
 *
 * The Emperor computer in San Francisco (fsempter.ssl, Physics > Robotics)
 * holds the research. Once it is read, Valerie (vcmainwk.ssl, Vault City) or
 * Skeeter (gcskeetr.ssl, Gecko) install the plating on Skynet, the Cyberdog
 * or K-9 for PLATE_COST caps and two days.
 *
 * Only plain #defines here, so the file can be included both by scripts that
 * use the project headers (../headers/define.h) and by the hook scripts that
 * use data/scripts/DEFINE.H.
 *
 * The numbers come from the balance analysis recorded in
 * mcp/docs/robot-plating-balance.md (fallout2-ce damage formula, vanilla
 * protos, late-game enemy weapon mix):
 *   - Skynet ends slightly more survivable than Cassidy in Advanced Power
 *     Armor Mk II.
 *   - Each dog ends slightly more survivable than plated Skynet.
 *   - The dogs' bite armor piercing keeps their damage a little under Goris's
 *     (K-9 reaches about 0.91x Goris on average; the Cyberdog's low melee
 *     damage caps it near 0.8x, see the doc).
 */

#ifndef ROBOT_PLATING_H
#define ROBOT_PLATING_H

// sfall globals (8 chars, saved in savegames).
#define SGV_PLATE_RESEARCH      "RbPlRsch"   // 1 = Emperor research read
#define SGV_PLATE_SKYNET        "RbPlSkyn"   // 1 = Skynet plated
#define SGV_PLATE_CYBERDOG      "RbPlCdog"   // 1 = Cyberdog plated
#define SGV_PLATE_K9            "RbPlK9__"   // 1 = K-9 plated

// Companion PIDs (same values as PID_BRAINBOT / PID_CYBERDOG / PID_K9 in
// critrpid.h; repeated here so the hook scripts need no project headers).
#define PLATE_PID_SKYNET        (16777295)
#define PLATE_PID_CYBERDOG      (16777352)
#define PLATE_PID_K9            (16777687)

#define PLATE_COST              (3000)
#define PLATE_DAYS              (2)

// Emperor research gate: player skill needed without companion help.
#define PLATE_SKILL_NEEDED      (140)

// Plating stat bonuses. DT and DR are added to normal, laser, fire, plasma,
// electrical and explosion (not EMP); AC is added once.
#define PLATE_SKYNET_DT         (3)
#define PLATE_SKYNET_DR         (5)
#define PLATE_SKYNET_AC         (15)

#define PLATE_CYBERDOG_DT       (18)
#define PLATE_CYBERDOG_DR       (30)
#define PLATE_CYBERDOG_AC       (25)

#define PLATE_K9_DT             (12)
#define PLATE_K9_DR             (15)
#define PLATE_K9_AC             (30)

// Hardened-teeth bite (plated dogs, unarmed attacks only, applied in
// hs_combatdamage.ssl). DT_KEEP = percent of the target's DT that still
// applies; DR_CUT = points of the target's DR ignored.
#define BITE_CYBERDOG_DT_KEEP   (30)
#define BITE_CYBERDOG_DR_CUT    (40)
#define BITE_K9_DT_KEEP         (70)
#define BITE_K9_DR_CUT          (0)

// For dialog scripts only (these expand to party.h / global.h names, which
// the project's command.h brings in). Skynet is the robobrain companion with
// the cybernetic brain installed.
#define plate_skynet_in_party   ((Robobrain_Ptr != 0) and (global_var(GVAR_BRAIN_BOT_BRAIN) == BRAIN_CYBERNETIC))
#define plate_skynet_ok         (plate_skynet_in_party and (get_sfall_global_int(SGV_PLATE_SKYNET) == 0))
#define plate_cyberdog_ok       ((Cyberdog_Ptr != 0) and (get_sfall_global_int(SGV_PLATE_CYBERDOG) == 0))
#define plate_k9_ok             ((K9_Ptr != 0) and (get_sfall_global_int(SGV_PLATE_K9) == 0))
// Mechanic offers the work: research read and at least one robot left to plate.
#define plate_offer_ok          (get_sfall_global_int(SGV_PLATE_RESEARCH) and (plate_skynet_ok or plate_cyberdog_ok or plate_k9_ok))

#endif
