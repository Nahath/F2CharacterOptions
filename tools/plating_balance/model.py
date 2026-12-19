"""Survival / damage model for robot plating balance.

Engine formulas from fallout2-ce (verbatim fetch this session):
  attackComputeDamage, weaponGetDamage, attackDetermineToHit, randomRoll,
  unarmed punch/kick = 1-2 dmg, 3 AP, crit tables (torso), skill formula.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = sys.argv[:1]
import wpn, tgt, functools
tgt.crit = functools.lru_cache(None)(tgt.crit)
wpn.armor = functools.lru_cache(None)(wpn.armor)
import copy

N, L, F, P, E, EMP, X = range(7)

# crit tables, torso: list of (mult, bypass_prob) for effects 0..4 (BC=0 -> bands 20/25/25/20/10)
BANDS = [0.20, 0.25, 0.25, 0.20, 0.10]
CRIT = {
    0:  [(3, 0), (3, 1), (4, 1), (4, 1), (6, 1)],          # man
    1:  [(3, 0), (3, 1), (4, 1), (4, 1), (6, 1)],          # woman
    3:  [(3, 0), (3, 1), (4, 1), (4, 1), (4, 1)],          # super mutant
    10: [(3, 0), (3, 1), (4, 0), (4, 1), (6, 1)],          # robot
    11: [(3, 0), (3, 0), (4, 0), (4, 0), (4, 0)],          # dog
    # deathclaw: effects 1 and 3 bypass only on a failed EN check (approx 50%)
    13: [(3, 0), (3, 0.5), (4, 0), (4, 0.5), (5, 1)],
}


@functools.lru_cache(None)
def per_bullet(roll_min, roll_max, mult, ammo_mult, ammo_div, dt, dr, ammo_drmod, penetrate, bypass):
    """Average damage over a uniform roll, exactly as attackComputeDamage (difficulty 100)."""
    if bypass:
        dt = 20 * dt // 100
        dr = 20 * dr // 100
    elif penetrate:
        dt = 20 * dt // 100
    dr = max(0, min(100, dr + ammo_drmod))
    tot = 0
    for r in range(roll_min, roll_max + 1):
        d = r * (mult * ammo_mult)
        if ammo_div:
            d = int(d / ammo_div)
        d = int(d / 2)
        d -= dt
        if d > 0:
            d -= int(d * dr / 100)
        tot += max(0, d)
    return tot / (roll_max - roll_min + 1)


def expected_hit(roll_min, roll_max, dtype, ammo, penetrate, d, p_crit, ap_dt=0.0, ap_dr=0):
    """Expected damage of one hitting bullet on defender d (dict with dt, dr capped, kill)."""
    dt = d["dt"][dtype]
    dr = min(90, d["dr"][dtype])
    if ap_dt or ap_dr:
        dt = int(dt * (1 - ap_dt))
        dr = max(0, dr - ap_dr)
    am, adv, adr = (ammo["mult"], ammo["div"], ammo["drmod"]) if ammo else (1, 1, 0)
    normal = per_bullet(roll_min, roll_max, 2, am, adv, dt, dr, adr, penetrate, False)
    crit = 0.0
    for band, (mult, byp) in zip(BANDS, CRIT[d["kill"]]):
        c_by = per_bullet(roll_min, roll_max, mult, am, adv, dt, dr, adr, penetrate, True)
        c_no = per_bullet(roll_min, roll_max, mult, am, adv, dt, dr, adr, penetrate, False)
        crit += band * (byp * c_by + (1 - byp) * c_no)
    return (1 - p_crit) * normal + p_crit * crit


def hit_chance(base, ac):
    return max(0, min(95, base - ac)) / 100


def crit_chance(to_hit_pct, crit_stat):
    # randomRoll: delta = toHit - d100 (>=0 on hit), crit if d100' <= delta/10 + critStat
    hits = [to_hit_pct - r for r in range(1, 101) if to_hit_pct - r >= 0]
    if not hits:
        return 0
    return sum(min(100, max(0, int(dl / 10) + crit_stat)) for dl in hits) / len(hits) / 100


# ---------------- enemy attacks (late game) ----------------
def W(pid, ammo_pid, label):
    w = wpn.weapon(pid)
    a = wpn.ammo(ammo_pid) if ammo_pid else None
    return dict(label=label, min=w["min"], max=w["max"], dtype=w["dtype"], ammo=a, pen=(w["perk"] == 60))


ENCLAVE = [  # NAV_Enclave_Patrol encounter (worldmap.txt), weighted by its ratios
    (W(389, 35, "Avenger 5mm JHP"), 0.10), (W(24, 38, "Plasma pistol"), 0.25), (W(391, 359, "G11E 4.7mm"), 0.10),
    (W(28, 39, "Gatling laser"), 0.10), (W(396, 38, "YK32 pulse pistol"), 0.25), (W(394, 358, "PPK12 gauss pistol"), 0.25),
]
BROAD = [(x, 1.0) for x in [
    W(15, 39, "Plasma rifle"), W(233, 39, "Turbo plasma"), W(397, 39, "YK42B pulse rifle"), W(28, 39, "Gatling laser"),
    W(118, 39, "Laser rifle"), W(389, 35, "Avenger 5mm JHP"), W(12, 36, "Minigun 5mm AP"), W(350, 34, ".223 Bozar"),
    W(392, 358, "Gauss rifle"), W(13, 14, "Rocket"), W(11, 32, "Flamer"), W(354, 95, "Jackhammer"),
    W(24, 38, "Plasma pistol"), W(396, 38, "YK32 pulse pistol"), W(394, 358, "PPK12 gauss pistol")]]
for m, md in [(245, 19), (247, 13), (243, 15)]:  # melee: tough deathclaw, nasty floater, tough alien (punch 1..MD+2)
    BROAD.append((dict(label="melee %d" % m, min=1, max=md + 2, dtype=N, ammo=None, pen=False), 1.0))


def survival(d, mix, to_hit_base=200, enemy_crit=7):
    """Hits-to-kill style index: HP / expected damage per attack attempt."""
    th = int(hit_chance(to_hit_base, d["ac"]) * 100)
    pc = crit_chance(th, enemy_crit)
    tw = sum(w for _, w in mix)
    e = sum(w * expected_hit(a["min"], a["max"], a["dtype"], a["ammo"], a["pen"], d, pc) for a, w in mix) / tw
    return d["hp"] / (e * th / 100)


def defender(num, extra_dt=None, extra_dr=None, armor=None, label=None):
    c = tgt.crit(num)
    d = dict(label=label or str(num), hp=c["hp"], ac=c["ac"], dt=list(c["dt"]), dr=list(c["dr"]), kill=c["kill"])
    if armor:
        a = wpn.armor(armor)
        d["ac"] += a["ac"]
        d["dt"] = [x + y for x, y in zip(d["dt"], a["dt"])]
        d["dr"] = [x + y for x, y in zip(d["dr"], a["dr"])]
    if extra_dt:
        d["dt"] = [x + y for x, y in zip(d["dt"], extra_dt)]
    if extra_dr:
        d["dr"] = [x + y for x, y in zip(d["dr"], extra_dr)]
    return d


# ---------------- melee damage output ----------------
TARGETS = [250, 251, 291, 245, 120, 256, 75, 254]  # Enclave M/F/guard, tough deathclaw, powerful mutant, nightkin, robobrain, mercenary


def unarmed_skill(c):
    return 30 + 2 * (c["AG"] + c["ST"]) + c["sk"][3]


def melee_output(num, ap_dt=0.0, ap_dr=0, targets=TARGETS):
    """Expected damage per combat turn (all AP spent on 3-AP punches), averaged over targets."""
    c = tgt.crit(num)
    attacks = c["ap"] // 3
    skill = unarmed_skill(c)
    tot = 0
    for t in targets:
        tc = tgt.crit(t)
        d = dict(dt=tc["dt"], dr=tc["dr"], kill=tc["kill"])
        th = int(hit_chance(skill, tc["ac"]) * 100)
        pc = crit_chance(th, c["crit"])
        per = expected_hit(1, c["md"] + 2, N, None, False, d, pc, ap_dt, ap_dr)
        tot += attacks * th / 100 * per
    return tot / len(targets)
