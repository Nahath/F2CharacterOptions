"""
Analyze doctor .int files for key constants and procedure names.
Looks for:
  - GVAR_IMPLANTS_KNOWN = 384 (0x180)
  - Perk IDs 74-77 (dermal/phoenix implants)
  - STAT_charisma and critter_add_trait / critter_rm_trait sequences
  - Procedure names (ASCII strings in the file)
"""
import struct
import re
from pathlib import Path

EXTRACTED = Path(r"C:\git\f2Mod\tools\extracted")

# Constants to search for (as 4-byte big-endian ints, which is what F2 uses)
CONSTANTS = {
    384:  "GVAR_IMPLANTS_KNOWN",
    74:   "PERK_dermal_armor_perk",
    75:   "PERK_dermal_enhancement_perk",
    76:   "PERK_phoenix_armor_perk",
    77:   "PERK_phoenix_enhancement_perk",
    1:    "TRAIT_PERK (=1)",
    5:    "STAT_charisma (=5?)",
    6:    "STAT_charisma (=6?)",
}

def find_strings(data):
    """Find all ASCII strings >= 4 chars."""
    return re.findall(rb'[A-Za-z_][A-Za-z_0-9]{3,}', data)

def find_const(data, val, context=24):
    """Find all occurrences of val as big-endian uint32, show context."""
    needle = struct.pack(">I", val)
    results = []
    pos = 0
    while True:
        idx = data.find(needle, pos)
        if idx < 0:
            break
        ctx_start = max(0, idx - context)
        ctx_end = min(len(data), idx + context + 4)
        results.append((idx, data[ctx_start:ctx_end]))
        pos = idx + 1
    return results

def analyze(filename):
    path = EXTRACTED / filename
    data = path.read_bytes()
    print(f"\n{'='*60}")
    print(f"FILE: {filename} ({len(data)} bytes)")
    print(f"{'='*60}")

    # Show all recognizable strings
    strings = find_strings(data)
    interesting = [s.decode() for s in strings
                   if len(s) >= 6 and not s.startswith(b'Node') and not s.startswith(b'Proc')]
    proc_names = [s.decode() for s in strings if s.startswith(b'Node') or s.lower().startswith(b'proc')]
    print(f"\nProcedure-like names found: {sorted(set(proc_names))[:40]}")

    # Search for key constants
    for val, name in CONSTANTS.items():
        hits = find_const(data, val)
        if hits:
            print(f"\n  Constant {val} ({name}): {len(hits)} occurrences")
            # Show first 3 hits
            for idx, ctx in hits[:3]:
                hex_ctx = ' '.join(f'{b:02X}' for b in ctx)
                print(f"    @ offset {idx}: {hex_ctx}")

for f in ["rcdrjohn.int", "fcdrfung.int", "vcANDY.int"]:
    analyze(f)
