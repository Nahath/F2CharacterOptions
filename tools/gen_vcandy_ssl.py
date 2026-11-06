"""
Read the modified RP source VCANDY.SSL, replace the RP-specific
include block with data/headers/ compatible includes, write to
data/scripts/vcandy.ssl.
"""
from pathlib import Path

SRC = Path(r"C:\git\f2Mod\F2Modding\BIS mapper patched (+complementary ressources)\Updated source codes\RP 2.3.3 source codes by Killap\VALTCITY\VCANDY.SSL")
DST = Path(r"C:\git\f2Mod\data\scripts\vcandy.ssl")

NEW_HEADER = """\
#define SCRIPT_REALNAME "vcandy"
#include "../headers/define.h"
#include "../headers/vctyctyd_vcandy.h"

#define NAME                    SCRIPT_VCANDY
#define TOWN_REP_VAR            (GVAR_TOWN_REP_VAULT_CITY)

#include "../headers/command.h"
#include "../headers/modreact.h"
"""

lines = SRC.read_text(encoding="latin-1").splitlines(keepends=True)

# Find the first procedure declaration - everything before it is the header block
# (copyright + includes). Replace up to and including the last #include line.
# The original header ends at: #include "..\headers\ModReact.h"
# We'll find that line and replace everything up to and including it.

start = None
for i, line in enumerate(lines):
    if line.strip().startswith('#include') and 'ModReact' in line:
        start = i
        break

if start is None:
    raise RuntimeError("Could not find ModReact #include line")

body = lines[start + 1:]  # everything after the last #include
result = NEW_HEADER + "".join(body)

DST.write_text(result, encoding="latin-1")
print(f"Written {len(result)} chars to {DST}")
