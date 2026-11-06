[critter-proto-format]
# Fallout 2 Critter Proto (.pro) File Format

Verified empirically by cross-checking Sequence == 2×PE and MaxAP == 5+AG//2
across Radscorpion (fn=5), Deathclaw (fn=7), Super Mutant (fn=119), and
Powerful Mutant (fn=120). All integers are **big-endian**. Total size: **416 bytes**.

Critter protos live in master.dat at `proto\critters\XXXXXXXX.pro`.
Use the file_num from critters.csv as the zero-padded 8-digit filename.
**Do NOT use inspect_proto for critters** — that tool only parses item protos.

---

## Common Header (bytes 0–43, 11 × 4-byte fields)

| Offset | Field        | Notes |
|--------|--------------|-------|
| 0      | PID          | 0x01000000 + file_num for critters |
| 4      | TextID       | index into pro_crit.msg × 100 |
| 8      | FrmID        | critter animation FRM reference |
| 12     | LightDistance| usually 0 |
| 16     | LightIntensity| usually 0 |
| 20     | Flags        | object flags (0x20000000 for most critters) |
| 24     | ExtendedFlags| behavior flags (varies) |
| 28     | ScriptID     | SID = (type << 24) \| index; -1 if none; type 4 = critter |
| 32     | (ext script) | usually -1 |
| 36     | AI_packet    | AI package number from AI.TXT |
| 40     | TeamID       | 1 = hostile/enemy team |

---

## Critter-Specific Section (bytes 44–415)

### Critter Flags (offset 44, 4 bytes)

Bitfield of critter-type flags (e.g. bit 1 = can use weapons for humanoids).

### base_stats[35] (offsets 48–187, 35 × 4 bytes)

STAT_COUNT = 35. Index → offset = 48 + index × 4.

| Index | Stat            | Notes |
|-------|-----------------|-------|
| 0     | ST (Strength)   | |
| 1     | PE (Perception) | |
| 2     | EN (Endurance)  | |
| 3     | CH (Charisma)   | |
| 4     | IN (Intelligence)| |
| 5     | AG (Agility)    | |
| 6     | LK (Luck)       | |
| 7     | MaxHP           | base hit points |
| 8     | MaxAP           | base action points; formula: 5 + AG//2 |
| 9     | AC              | base armor class |
| 10    | UnarmedDmg      | unused derived stat |
| 11    | MeleeDmg        | base melee damage bonus |
| 12    | CarryWeight     | |
| 13    | Sequence        | formula: 2 × PE |
| 14    | HealRate        | formula: EN // 3 |
| 15    | CritChance      | base % critical hit chance |
| 16    | CritHitMod      | better criticals modifier |
| 17    | DT_Normal       | damage threshold vs normal |
| 18    | DT_Laser        | damage threshold vs laser |
| 19    | DT_Fire         | damage threshold vs fire |
| 20    | DT_Plasma       | damage threshold vs plasma |
| 21    | DT_Electrical   | damage threshold vs electrical |
| 22    | DT_EMP          | damage threshold vs EMP |
| 23    | DT_Explosive    | damage threshold vs explosive |
| 24    | DR_Normal       | % damage resistance vs normal |
| 25    | DR_Laser        | % damage resistance vs laser |
| 26    | DR_Fire         | % damage resistance vs fire |
| 27    | DR_Plasma       | % damage resistance vs plasma |
| 28    | DR_Electrical   | % damage resistance vs electrical |
| 29    | DR_EMP          | % damage resistance vs EMP |
| 30    | DR_Explosive    | % damage resistance vs explosive |
| 31    | Radiation       | radiation resistance |
| 32    | Poison          | poison resistance |
| 33    | Age             | |
| 34    | Gender          | 0=male, 1=female |

### bonus_stats[35] (offsets 188–327, 35 × 4 bytes)

Same stat layout as base_stats. **Effective stat = base + bonus.**
The bonus array is where the real final values live for high-tier critters —
e.g. Pres. Bodyguard has bonus[7] (MaxHP) = 954 giving effective HP = 999.

### skills[18] (offsets 328–399, 18 × 4 bytes)

| Index | Skill |
|-------|-------|
| 0     | Small Guns |
| 1     | Big Guns |
| 2     | Energy Weapons |
| 3     | Unarmed |
| 4     | Melee Weapons |
| 5     | Throwing |
| 6     | First Aid |
| 7     | Doctor |
| 8     | Sneak |
| 9     | Lockpick |
| 10    | Steal |
| 11    | Traps |
| 12    | Science |
| 13    | Repair |
| 14    | Pilot |
| 15    | Barter |
| 16    | Gambling |
| 17    | Outdoorsman |

### Tail fields (offsets 400–415)

| Offset | Field      |
|--------|------------|
| 400    | body_type  |
| 404    | experience |
| 408    | kill_type  |
| 412    | gender (redundant with base_stat[34]) |

---

## Reading critter stats in Python

```python
import struct
from install import read_file_from_dat

def read_critter_proto(file_num, dat_path):
    raw = read_file_from_dat(dat_path, f'proto\\critters\\{file_num:08d}.pro')
    if raw is None or len(raw) < 416:
        return None
    base  = [struct.unpack_from('>i', raw, 48  + i*4)[0] for i in range(35)]
    bonus = [struct.unpack_from('>i', raw, 188 + i*4)[0] for i in range(35)]
    skills = [struct.unpack_from('>i', raw, 328 + i*4)[0] for i in range(18)]
    xp = struct.unpack_from('>i', raw, 404)[0]
    eff = [base[i] + bonus[i] for i in range(35)]
    return {
        'ST': eff[0], 'PE': eff[1], 'EN': eff[2], 'CH': eff[3],
        'IN': eff[4], 'AG': eff[5], 'LK': eff[6],
        'MaxHP': eff[7], 'MaxAP': eff[8], 'AC': eff[9],
        'MeleeDmg': eff[11],
        'Sequence': eff[13], 'HealRate': eff[14],
        'CritChance': eff[15], 'CritHitMod': eff[16],
        'DT': eff[17:24], 'DR': eff[24:31],
        'skills': skills, 'xp': xp,
    }
```

---

## Key gotchas

- **inspect_proto tool cannot read critter protos** — it only handles items.
- **base stats alone are misleading** — always use base + bonus for effective values.
  High-tier critters (Enclave Guards, Deathclaws, Pres. Bodyguards) get large
  bonus_stat arrays that represent their armor and racial bonuses.
- **DR_EMP = 500** on many critters is the engine's "immune to EMP" sentinel, not a real 500%.
- **file_num ≠ internal PID** — internal PID = 0x01000000 + file_num for critters.
  Use file_num for proto file lookup; use internal PID in SSL scripts (obj_pid(), etc.).
- The extraction script is at `tools/extract_critter_stats.py`.
  Output CSV: `tools/critter_stats.csv` (base stats only; add bonus separately for full picture).
