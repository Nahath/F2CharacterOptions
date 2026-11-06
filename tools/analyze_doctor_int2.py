"""
More targeted analysis: look for push_int(384) as actual opcode C0 01 + 4-byte big-endian value.
Also look for critter_add_trait/critter_rm_trait patterns near perk constants.
"""
import struct
from pathlib import Path

EXTRACTED = Path(r"C:\git\f2Mod\tools\extracted")

# In F2 .int, push a 4-byte integer: opcode C0 01 followed by 4-byte BE value
PUSH_INT = b'\xc0\x01'

def push(val):
    return PUSH_INT + struct.pack(">I", val)

def find_pattern(data, needle, context=32):
    results = []
    pos = 0
    while True:
        idx = data.find(needle, pos)
        if idx < 0:
            break
        ctx_start = max(0, idx - context)
        ctx_end = min(len(data), idx + len(needle) + context)
        results.append((idx, data[ctx_start:ctx_end]))
        pos = idx + 1
    return results

# Key constants
GVAR_IMPLANTS_KNOWN = 384
PERK_DERMAL_ARMOR  = 74
PERK_DERMAL_ENH    = 75
PERK_PHOENIX_ARMOR = 76
PERK_PHOENIX_ENH   = 77
TRAIT_PERK         = 1

for filename in ["rcdrjohn.int", "fcdrfung.int", "vcANDY.int"]:
    data = (EXTRACTED / filename).read_bytes()
    print(f"\n{'='*60}\n{filename}\n{'='*60}")

    # Check for push(GVAR_IMPLANTS_KNOWN=384)
    hits = find_pattern(data, push(GVAR_IMPLANTS_KNOWN), 16)
    print(f"\npush(GVAR_IMPLANTS_KNOWN=384): {len(hits)} occurrences")
    for idx, ctx in hits[:5]:
        print(f"  @ {idx}: {ctx.hex(' ')}")

    # Check for push(PERK_DERMAL_ARMOR=74)
    hits74 = find_pattern(data, push(PERK_DERMAL_ARMOR), 24)
    print(f"\npush(PERK_dermal_armor=74): {len(hits74)} occurrences")
    for idx, ctx in hits74[:5]:
        print(f"  @ {idx}: {ctx.hex(' ')}")

    # Check for push(PERK_DERMAL_ENH=75)
    hits75 = find_pattern(data, push(PERK_DERMAL_ENH), 24)
    print(f"\npush(PERK_dermal_enhancement=75): {len(hits75)} occurrences")
    for idx, ctx in hits75[:3]:
        print(f"  @ {idx}: {ctx.hex(' ')}")

    # Check for push(PERK_PHOENIX_ARMOR=76)
    hits76 = find_pattern(data, push(PERK_PHOENIX_ARMOR), 24)
    print(f"\npush(PERK_phoenix_armor=76): {len(hits76)} occurrences")
    for idx, ctx in hits76[:3]:
        print(f"  @ {idx}: {ctx.hex(' ')}")

    # Check for push(PERK_PHOENIX_ENH=77)
    hits77 = find_pattern(data, push(PERK_PHOENIX_ENH), 24)
    print(f"\npush(PERK_phoenix_enh=77): {len(hits77)} occurrences")
    for idx, ctx in hits77[:3]:
        print(f"  @ {idx}: {ctx.hex(' ')}")
