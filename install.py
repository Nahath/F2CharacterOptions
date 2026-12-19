"""
install.py — f2Mod installer
────────────────────────────
Packages all mod content into a single f2mod.dat archive, installs it into
the game's mods folder, and registers it in mods_order.txt.

Most files are bundled inside f2mod.dat.  A small number of scripts that the
engine loads via direct file I/O (bypassing DAT lookup) are also written as
loose files to <game>/data/scripts/.

Usage:
    python install.py [path_to_fallout2_directory]
"""

import io
import os
import re
import struct
import sys
import zlib

# ── Inventory art constants ───────────────────────────────────────────────────

DARKEN_FACTOR    = 0.70     # darken 30 % relative to vanilla
# How darkened colors are fitted back into the 256-color palette:
#   "rgb"    - nearest palette color by plain RGB distance (original method)
#   "lab"    - nearest palette color by perceptual (CIELAB) distance
#   "dither" - perceptual match + light Floyd-Steinberg error diffusion
DARKEN_METHOD    = "dither"
OFFSET_INVEN_FID = 52       # uint32 BE in MISC proto: 0x07000000 | inven.lst index
OFFSET_GROUND_FID = 8       # uint32 BE in item proto: 0x00000000 | items.lst index

SRC_INVEN_FRM = r"art\inven\DYNAMIT.FRM"   # vanilla inactive dynamite inven sprite
DST_INVEN_FRM = r"art\inven\DYNMK2.FRM"   # Dynamite MKII inven sprite
SRC_INVEN_ON_FRM = r"art\inven\DYNON.FRM"    # vanilla armed dynamite inven sprite (proto 206)
DST_INVEN_ON_FRM = r"art\inven\DYNMK2ON.FRM" # armed Dynamite MKII inven sprite
SRC_GROUND_FRM = r"art\items\DYNAMITE.FRM" # vanilla dynamite ground sprite (proto 51 FID 0x17)
DST_GROUND_FRM = r"art\items\DYNMK2.FRM"  # Dynamite MKII ground sprite
PAL_INTERNAL  = r"color.pal"               # Fallout 2 768-byte palette
INVEN_LST     = r"art\inven\inven.lst"     # inven art index file
ITEMS_LST     = r"art\items\items.lst"     # ground item art index file

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Script files to include in f2mod.dat.
# internal DAT path -> source path relative to SCRIPT_DIR
DAT_SCRIPTS = {
    r"scripts\gl_powerarmor.int":        r"data\scripts\gl_powerarmor.int",
    r"scripts\gl_fastreload.int":         r"data\scripts\gl_fastreload.int",
    r"scripts\gl_goris_armor.int":       r"data\scripts\gl_goris_armor.int",
    r"scripts\hs_inventorymove.int":     r"data\scripts\hs_inventorymove.int",
    r"scripts\hs_useskill.int":          r"data\scripts\hs_useskill.int",
    r"scripts\hs_stdprocedure.int":      r"data\scripts\hs_stdprocedure.int",
    r"scripts\hs_calcapcost.int":         r"data\scripts\hs_calcapcost.int",
    r"scripts\hs_combatdamage.int":      r"data\scripts\hs_combatdamage.int",
    r"scripts\hs_itemdamage.int":        r"data\scripts\hs_itemdamage.int",
    r"scripts\hs_steal.int":             r"data\scripts\hs_steal.int",
    r"scripts\hs_useobj.int":            r"data\scripts\hs_useobj.int",
    # Registers Dynamite MKII (532 -> armed 535) with sfall's explosive
    # system; the MKII protos themselves are unscripted.
    r"scripts\gl_dynamitemk2.int":       r"data\scripts\gl_dynamitemk2.int",
    r"scripts\vcandy.int":               r"data\scripts\vcandy.int",
    r"scripts\rcdrjohn.int":             r"data\scripts\rcdrjohn.int",
    r"scripts\fcdrfung.int":             r"data\scripts\fcdrfung.int",
    r"scripts\npcSargt.int":             r"data\scripts\npcSargt.int",
    r"scripts\scenDoor.int":             r"data\scripts\scenDoor.int",
    # Dr. Henry (NCR1), vanilla source + Mutagenic Catalyst quest dialog.
    r"scripts\schenry.int":              r"data\scripts\schenry.int",
    # Re-applies companion implant DR / Marcus's enhancement after the
    # engine's companion level-up wipes them (see data\headers\companion_bonus.h).
    r"scripts\gl_companion_bonus.int":   r"data\scripts\gl_companion_bonus.int",
    # Robot armor plating (data\headers\robot_plating.h): Emperor computer
    # research, and Valerie / Skeeter install it. Vanilla source + project
    # headers; the functional patch000.dat differences are ported.
    r"scripts\fsempter.int":             r"data\scripts\fsempter.int",
    r"scripts\vcmainwk.int":             r"data\scripts\vcmainwk.int",
    r"scripts\gcskeetr.int":             r"data\scripts\gcskeetr.int",
    # Stub for a spatial script that the Arroyo map references by name but
    # whose .int is absent from master.dat and all mod archives.  Without it
    # the engine crashes on "Couldn't open … for read" immediately after the
    # Temple-of-Trials cinematic.
    r"scripts\a swarm of mantis infesting some spore plants.int":
        r"data\scripts\a swarm of mantis infesting some spore plants.int",
}

# Dialog MSG files to patch: internal DAT path -> list of (msg_id, text) to append.
# Each file is extracted from master.dat (or rpu.dat), entries appended, then
# included in f2mod.dat so the engine uses our patched version.
DIALOG_MSG_PATCHES = {
    r"text\english\dialog\vcandy.msg": [
        (360, "Who do you want this for?"),
        (361, "On myself."),
        (362, "Actually, I changed my mind."),
        (363, "They already have as many implants as I can give them."),
    ],
    r"text\english\dialog\rcdrjohn.msg": [
        (330, "Who do you want this for?"),
        (331, "On myself."),
        (332, "Actually, I changed my mind."),
        (333, "They already have as many implants as I can give them."),
    ],
    r"text\english\dialog\fcdrfung.msg": [
        (241, "Who do you want this for?"),
        (242, "On myself."),
        (243, "Actually, I changed my mind."),
        (244, "They already have as many implants as I can give them."),
    ],
    # IDs follow proto_id * 100 (asserted below against DST_PROTO_ID /
    # KEYCARD_PROTO_ID). Also applied to the loose pro_item.msg by
    # step_update_msg, because a loose data\ file overrides f2mod.dat.
    r"text\english\game\pro_item.msg": [
        (53200, "Dynamite MKII"),
        (53201, "A military-grade demolition charge packing twice the explosive "
                "force of standard dynamite. The casing is reinforced and the blasting "
                "compound has been enhanced for maximum yield. Handle with extreme care."),
        # Armed Dynamite MKII (vanilla armed dynamite 206 uses the same name
        # and its inert description plus "which is ticking").
        (53500, "Dynamite MKII"),
        (53501, "A military-grade demolition charge packing twice the explosive "
                "force of standard dynamite. Includes a timer, which is ticking."),
        (53300, "Sargeant's Key Card"),
        (53301, "A security key card."),
        (53400, "Mutagenic Catalyst"),
        (53401, "Label suggests it's some kind of genetic enhancement for mutants"),
    ],
    # Dr. Henry: Mutagenic Catalyst quest (vanilla file ends at 168).
    r"text\english\dialog\schenry.msg": [
        (200, "There were some experiments on mutants in an old military base. "
              "Would you take a look at this substance I found?"),
        (201, "...Fascinating. This is a neuromuscular accelerant built for the "
              "super-mutant genome. Faster reaction time and sharper senses. "
              "Someone was building better soldiers."),
        (202, "Your large friend is an ideal candidate. I'll administer it, "
              "provided I keep a small sample for study."),
        (203, "Do it."),
        (204, "No. I'll hold on to it."),
        (205, "This would kill anyone but a super mutant, but I'd love to see what "
              "it does to one. Bring me a subject if you can."),
        (206, "Hold still... There. Remarkable, the reflex response is already "
              "measurably faster. Thank you for the sample."),
        (207, "You gain "),
        (208, " experience points."),
        (209, "Well, now I can shoot closer to you than ever!"),
    ],
    # Robot armor plating (data\headers\robot_plating.h).
    # Emperor computer: Physics > Robotics research (vanilla file ends at 223).
    r"text\english\dialog\fsempter.msg": [
        (300, "Robotics"),
        (301, "(You pull up page after page of schematics for bonding hardened alloy plates "
              "onto robot chassis: servo load tables, stress diagrams, heat-treatment curves "
              "and assembly notes. It all looks too complicated for you.)"),
        (302, "(Working through the schematics, you piece it together. The Shi have worked out "
              "how to bond hardened alloy plating directly onto a robot's chassis without "
              "fouling its servos or joints. The notes are complete enough to follow, but the "
              "work calls for a real machine shop. You'll need to find a skilled mechanic to "
              "install it.)"),
        (303, "(The metallurgy is beyond you, but Myron leans over your shoulder, mutters "
              "something about amateurs, and walks you through the alloy chemistry. With the "
              "science sorted out, the mechanical side makes sense: the Shi have worked out how "
              "to bond hardened alloy plating onto a robot's chassis without fouling its servos. "
              "You'll need to find a skilled mechanic to install it.)"),
        (304, "(The metallurgy is beyond you, but Skynet links into the terminal and translates "
              "the materials data into terms you can follow. With the science sorted out, the "
              "mechanical side makes sense: the Shi have worked out how to bond hardened alloy "
              "plating onto a robot's chassis without fouling its servos. You'll need to find a "
              "skilled mechanic to install it.)"),
        (305, "(The alloy science is clear enough to you, but the assembly diagrams lose you. "
              "Vic squints at the screen and starts pointing out how the brackets mount and "
              "where the load goes. Between the two of you, it comes together: the Shi have "
              "worked out how to bond hardened alloy plating onto a robot's chassis without "
              "fouling its servos. You'll need to find a skilled mechanic to install it.)"),
        (306, "(Most of this is over your head, but not over your companions'. Myron untangles "
              "the alloy chemistry while Vic works out how the plates mount to the frame. "
              "Between the three of you, it comes together: the Shi have worked out how to bond hardened "
              "alloy plating onto a robot's chassis without fouling its servos. You'll need to "
              "find a skilled mechanic to install it.)"),
        (307, "(Most of this is over your head, but not over your companions'. Skynet decodes "
              "the materials data while Vic works out how the plates mount to the frame. "
              "Between the three of you, it comes together: the Shi have worked out how to bond hardened "
              "alloy plating onto a robot's chassis without fouling its servos. You'll need to "
              "find a skilled mechanic to install it.)"),
        (308, "(You look over the robot armor plating schematics again. You already understand "
              "the method; what you need is a skilled mechanic to install it.)"),
        (309, "Back."),
        (310, "I'll bet we could get that armor installed in my daughter's shop."),
        (311, "Physics database: Exploration - Theory - Robotics"),
    ],
    # Valerie (Vault City): installs the plating (vanilla file ends at 360).
    r"text\english\dialog\vcmainwk.msg": [
        (400, "Can you put armor plating on one of my robots?"),
        (401, "Armor plating on a robot? Let me see those notes. ...Huh. Okay, that's actually "
              "clever. I can do it. Three thousand, and it'll be in my shop for two days. "
              "Which one?"),
        (402, "I can do it, but it's three thousand for the work and the alloy, and I don't see "
              "three thousand on you. Come back when you do."),
        (403, "Skynet."),
        (404, "The cyberdog."),
        (405, "K-9."),
        (406, "Never mind."),
        (407, "(Two days later) There. Your walking computer is wearing hardened alloy plates "
              "now. It should stop a lot more lead before it starts leaking oil."),
        (408, "(Two days later) Done. And here's something I didn't plan on: the hardened "
              "alloy took to its teeth, too. That bite is a lot meaner now, so it'll chew "
              "right through armor. Keep it away from anything you like."),
        (409, "Thanks."),
    ],
    # Skeeter (Gecko): installs the plating (vanilla file has 100-710, 5500).
    r"text\english\dialog\gcskeetr.msg": [
        (800, "Can you put armor plating on one of my robots?"),
        (801, "Robot armor, huh? Lemme see them schematics... Well, I'll be. Yeah, I can rig "
              "that up fer ya. It'll run ya three thousand and take me a couple days. Which "
              "one we talkin' about?"),
        (802, "I can do it, but it's gonna cost three thousand fer the alloy and the work, and "
              "you ain't got it. Come back when ya do."),
        (803, "Skynet."),
        (804, "The cyberdog."),
        (805, "K-9."),
        (806, "Never mind."),
        (807, "(Two days later) There ya go. Plated up nice and tight. That robot oughta shrug "
              "off a whole lot more punishment now."),
        (808, "(Two days later) All done. Funny thing, that hardened metal took to its teeth "
              "real good, too. That dog's got itself a meaner bite now, it'll go right through "
              "armor. I'd keep my fingers clear."),
        (809, "Thanks."),
    ],
    r"text\english\game\pro_crit.msg": [
        (48400, "Mutant Overlord"),  # = MUTANT_OVERLORD_MSG_NAME (defined below)
    ],
    r"text\english\game\perk.msg": [
        (1103, "Experience in unarmed combat has given you the edge when it comes to damage.  You cause +4 points of damage with hand-to-hand and melee attacks for each level of this Perk."),
        (1105, "Your training in firearms and other ranged weapons has made you more deadly in ranged combat.  For each level of this Perk, you do +3 points of damage with ranged weapons."),
        (1202, "You do A LOT of extra damage with fire-based weapons, and enemies always seem to die in the most painful fiery fashion."),
        (1206, "An expert thief, you can steal items that no other person could steal or loot. Also provides a one-time bonus of +10% to your Sneak, Lockpick, Steal, and Traps skills."),
        (1182, "You pay much closer attention to the smaller details when reading.  You gain 50% more skill points when reading books.  Also, books will always give at least two skill."),
    ],
}

# Item proto numbering: the engine resolves an item proto's file via its
# 1-based LINE NUMBER in proto\items\items.lst (_proto_list_str in the
# engine; fails if the number is past the end of the list, no fallback to
# the filename). Map objects store that same line number. So custom item
# protos must sit on contiguous lines right after the existing ones.
# Vanilla items.lst has 531 lines. Custom items: Dynamite MKII = 532, key
# card = 533, Mutagenic Catalyst = 534, armed Dynamite MKII = 535.
# (Renumbered 2026-12-01 from 536-539, which sat after four abandoned
# "Super Dynamite" test protos at 532-535; those were removed. Before that,
# MKII/key card were 600/601, which a 535-line list could never resolve.)
VANILLA_ITEMS_LST_LINES = 531

# Dynamite MKII works through the engine's own explosive code, like vanilla
# dynamite (51 inert -> 206 armed): both protos are UNSCRIPTED Misc items
# (a scripted item never reaches the explosive code -- see
# mcp/docs/debugging-facts.md), and data\scripts\gl_dynamitemk2.ssl
# registers the pair with sfall's item_make_explosive. Arming swaps the
# object's pid to the armed proto in place; damage is looked up by the
# armed pid at detonation.
SRC_PROTO_ID = 51
DST_PROTO_ID = 532
NEW_COST     = 1000   # barter value in caps (vanilla dynamite: 500)
MKII_ARMED_SRC_PROTO_ID = 206                       # vanilla armed dynamite
MKII_ARMED_PROTO_ID     = 535                       # = PID_DYNAMITE_MKII_ARMED in gl_dynamitemk2.ssl
MKII_ARMED_MSG_NAME     = MKII_ARMED_PROTO_ID * 100     # 53500
MKII_ARMED_MSG_DESC     = MKII_ARMED_PROTO_ID * 100 + 1 # 53501
OFFSET_PID       = 0   # uint32 BE
OFFSET_TEXT_ID   = 4   # uint32 BE
OFFSET_SCRIPT_ID = 28  # int32  BE  (-1 = no script)
OFFSET_COST      = 48  # uint32 BE

# Proto constants for key card (based on proto 140, Access Card)
KEYCARD_SRC_PROTO_ID = 140
KEYCARD_PROTO_ID     = 533
KEYCARD_MSG_NAME     = KEYCARD_PROTO_ID * 100      # 53300
KEYCARD_MSG_DESC     = KEYCARD_PROTO_ID * 100 + 1  # 53301

# pro_item.msg message IDs for Dynamite MKII (convention: proto_id * 100)
MSG_ID_NAME = DST_PROTO_ID * 100      # 53200
MSG_ID_DESC = DST_PROTO_ID * 100 + 1  # 53201

# Mutagenic Catalyst: quest item carried by Melchior, used by Dr. Henry on
# Marcus. Built from proto 329 (Mutagenic Serum: Misc, unscripted proto, small
# generic ground sprite) with the inventory sprite of proto 525 ("Hypo",
# fedhypo.frm) -- the least-seen vial/hypo sprite in vanilla: placed only twice,
# both in the Special Shuttle random encounter (RNDSHUTL.MAP), and referenced by
# no script. PID must equal PID_MUTAGENIC_CATALYST in data\scripts\schenry.ssl.
CATALYST_SRC_PROTO_ID = 329
CATALYST_ART_PROTO_ID = 525
CATALYST_PROTO_ID     = 534
CATALYST_MSG_NAME     = CATALYST_PROTO_ID * 100      # 53400
CATALYST_MSG_DESC     = CATALYST_PROTO_ID * 100 + 1  # 53401

_item_msg_ids = [i for i, _ in DIALOG_MSG_PATCHES[r"text\english\game\pro_item.msg"]]
assert _item_msg_ids == [MSG_ID_NAME, MSG_ID_DESC, MKII_ARMED_MSG_NAME, MKII_ARMED_MSG_DESC,
                         KEYCARD_MSG_NAME, KEYCARD_MSG_DESC,
                         CATALYST_MSG_NAME, CATALYST_MSG_DESC], \
    "pro_item.msg patch IDs out of sync with DST_PROTO_ID / MKII_ARMED_PROTO_ID / " \
    "KEYCARD_PROTO_ID / CATALYST_PROTO_ID"

# Lines appended to scripts.lst (master.dat's list has 1303 lines, 0-1302).
# Same format as vanilla lines: name + ".int", comment, "# local_vars=N".
# 1303/1304 held the old item-scripted Dynamite MKII attempts; nothing uses
# them now (the MKII protos are unscripted), but the EXPTNL maps reference
# npcSargt/scenDoor at 1305/1306, so they stay as reserved placeholders.
# npcSargt and scenDoor each use one local variable (LVAR 0).
SCRIPTS_LST_FIRST_CUSTOM_INDEX = 1303
CUSTOM_SCRIPTS_LST_LINES = [
    "reserved.int    ; Reserved (unused; keeps the next indices stable) # local_vars=0",
    "reserved.int    ; Reserved (unused; keeps the next indices stable) # local_vars=0",
    "npcSargt.int    ; Sargeant (EXPTNL maps)                          # local_vars=1",
    "scenDoor.int    ; Key card door (EXPTNL maps)                     # local_vars=1",
]

# Sajag, owner and barman of the Golden Gecko (Klamath), sells Dynamite MKII
# (Changes.md item 3). Vanilla barter stock is the merchant's own inventory:
# KCSajag.ssl also moves the Kisbox container's contents to him, but in
# vanilla KLADWTWN.MAP the Kisbox is unscripted, so klam_sajag_box_obj is
# never set and only his own inventory is offered. The MKII stack is added to
# his static inventory in the map (no restock -- like the rest of his stock).
# He is identified by proto (critter 56, "Bad Merchant", PID 0x01000038) plus
# script (scripts.lst index 80, KCSajag.int); only one object matches both.
KLADWTWN_MAP          = r"maps\KLADWTWN.MAP"
SAJAG_CRITTER_PID     = 0x01000038
SAJAG_SCRIPT_INDEX    = 80
SAJAG_MKII_QUANTITY   = 3

# Melchior carries the catalyst: it is added to his static inventory in
# MBASE34.MAP (Mariposa Military Base, levels 3-4). He is identified by his
# proto (critter 121, PID 0x01000079) plus his script (scripts.lst index 367,
# ECMelchr.int); only one object in that map matches both.
MBASE34_MAP           = r"maps\MBASE34.MAP"
MELCHIOR_CRITTER_PID  = 0x01000079
MELCHIOR_SCRIPT_INDEX = 367

# Proto constants for Mutant Overlord, based on proto 120, Powerful Mutant
# (the strongest generic mutant: higher HP/AC/DT/DR/skills than Super Mutant,
# fn=119). FrmID is swapped to Melchoir's (fn=121) for visuals only --
# Melchoir's proto already has ScriptID=-1, and every other proto field
# relevant to rendering (flags/extflags/crit_flags/body_type) is identical
# across Melchoir/Super Mutant/Powerful Mutant, so the FrmID swap is the only
# change needed to reuse Melchoir's art. See F2Modding/CURRENT_SESSION.md for
# the full research behind these numbers.
#
# PROTO ID = 484, NOT 600: the standalone BIS mapper (mapper2.exe) resolves
# a critter's proto file via proto\critters\critters.lst, where the proto's
# usable ID *is its 1-based line number* in that list -- confirmed by reading
# the mapper's own source (proset.cpp/lists.cpp/main.cpp in
# F2ModTools/mapper0.99_src). When the mapper places an object, it writes
# that list POSITION as the map object's proto_pid (objset.cpp SetObjType),
# not any number embedded in the filename. Vanilla critters.lst has exactly
# 483 contiguous lines (critter file numbers 1-483, no gaps), so 484 is the
# only number that keeps "list position == file number" true, which is
# required for the mapper to place this critter with a proto_pid that
# actually resolves to the right .pro file. Using 600 would place as
# proto_pid=484 -- pointing at a nonexistent file -- unless critters.lst
# were padded with 116 dummy entries, which was rejected as messy. The same
# rule applies to item protos (see VANILLA_ITEMS_LST_LINES above).
MUTANT_OVERLORD_SRC_PROTO_ID = 120         # Powerful Mutant
MUTANT_OVERLORD_PROTO_ID     = 484
MUTANT_OVERLORD_FRM_ID       = 0x01000014  # Melchoir's (fn=121) FrmID
MUTANT_OVERLORD_MSG_NAME     = MUTANT_OVERLORD_PROTO_ID * 100  # 48400 (pro_crit.msg)
MUTANT_OVERLORD_HP = 165  # Powerful Mutant eff HP 110 * 1.5
MUTANT_OVERLORD_AC = 32   # Powerful Mutant eff AC 29 * 1.10 = 31.9, rounded up
MUTANT_OVERLORD_XP = 553  # Powerful Mutant XP 425 * 1.3 = 552.5, rounded up

OFFSET_FRM_ID      = 8    # uint32 BE (common critter/item header)
OFFSET_BASE_STATS  = 48   # int32 BE array[35]
OFFSET_BONUS_STATS = 188  # int32 BE array[35]; effective = base + bonus
STAT_IDX_MAXHP = 7
STAT_IDX_AC    = 9
OFFSET_EXPERIENCE = 404   # int32 BE

# Scripts that must be loose files because the engine loads them via direct
# file I/O, bypassing DAT archive lookup.
# internal game path (relative to game_root) -> source path relative to SCRIPT_DIR
LOOSE_SCRIPTS = {
    # Spatial script absent from master.dat/rpu.dat; engine loads it by name
    # (not via scripts.lst index) so the DAT copy is not found.
    os.path.join("data", "scripts", "a swarm of mantis infesting some spore plants.int"):
        os.path.join("data", "scripts", "a swarm of mantis infesting some spore plants.int"),
    # Loose copies exist for BIS mapper visibility; a loose data\ file
    # overrides f2mod.dat in game, so keep them in sync with the DAT copies.
    os.path.join("data", "scripts", "npcSargt.int"):
        os.path.join("data", "scripts", "npcSargt.int"),
    os.path.join("data", "scripts", "scenDoor.int"):
        os.path.join("data", "scripts", "scenDoor.int"),
}

# Loose files written by older versions of this installer — remove on install.
LEGACY_FILES = [
    os.path.join("data", "scripts", "gl_powerarmor.int"),
    os.path.join("data", "scripts", "gl_klamath.int"),
    os.path.join("data", "scripts", "gl_goris_armor.int"),
    os.path.join("data", "scripts", "hs_inventorymove.int"),
    os.path.join("data", "scripts", "dynamitemk2.int"),
    os.path.join("data", "proto", "items", "00000600.pro"),   # old Dynamite MKII number
    os.path.join("data", "proto", "items", "00000601.pro"),   # old key card number
    # Earlier Dynamite MKII / "Super Dynamite" attempts (hand-placed loose files).
    # gl_superdyn.int auto-ran as a global script (GlobalScriptPaths=scripts\gl*.int).
    os.path.join("data", "scripts", "DYNMK2.int"),
    os.path.join("data", "scripts", "DYNMK2ON.int"),
    os.path.join("data", "scripts", "gl_superdyn.int"),
    # Custom item protos before the 2026-12-01 renumbering (536-539 -> 532-535).
    os.path.join("data", "proto", "items", "00000536.pro"),
    os.path.join("data", "proto", "items", "00000537.pro"),
    os.path.join("data", "proto", "items", "00000538.pro"),
    os.path.join("data", "proto", "items", "00000539.pro"),
]

# ── Helpers ──────────────────────────────────────────────────────────────────

def abort(msg):
    print(f"\nERROR: {msg}")
    sys.exit(1)


def read_file_from_dat(dat_path, internal_path):
    """Extract a file from a Fallout 2 DAT2 archive.

    DAT2 layout (little-endian integers unless noted):
      [file data]
      [directory tree:
          uint32  file_count
          per file: uint32 name_len, char[] name, uint8 compression,
                    uint32 uncompressed_size, uint32 packed_size, uint32 offset]
      uint32  tree_size
      uint32  dat_size
    compression: 0 = stored, 1 = zlib deflate
    """
    target = internal_path.replace("/", "\\").lower()
    with open(dat_path, "rb") as fh:
        fh.seek(-8, 2)
        tree_size, dat_size = struct.unpack("<II", fh.read(8))
        fh.seek(dat_size - tree_size - 8)
        tree = fh.read(tree_size)
        pos = 4  # skip file_count
        while pos < len(tree):
            name_len = struct.unpack_from("<I", tree, pos)[0]; pos += 4
            name = tree[pos:pos + name_len].decode("latin-1").lower(); pos += name_len
            compression = tree[pos]; pos += 1
            uncompressed_size, packed_size, offset = struct.unpack_from("<III", tree, pos); pos += 12
            if name == target:
                fh.seek(offset)
                raw = fh.read(packed_size)
                return zlib.decompress(raw) if compression else raw
    return None


def load_palette(pal_bytes):
    """Parse a 768-byte Fallout 2 color.pal into a list of 256 (r,g,b) tuples (0-255)."""
    pal = []
    for i in range(256):
        pal.append((pal_bytes[i*3] * 4, pal_bytes[i*3+1] * 4, pal_bytes[i*3+2] * 4))
    return pal


# Palette indices a darkened pixel may be mapped to: skip 0 (transparent) and
# 229-255 (Fallout's animated color-cycling ranges: slime, shoreline, fire,
# monitor screens, alarm — mapping to these would make pixels flicker/glow).
USABLE_PAL_IDX = range(1, 229)

# Source pixels already in a color-cycling range are copied unchanged, so the
# engine keeps animating them (e.g. the lit fuse of armed dynamite, DYNON.FRM,
# uses fire_slow 238-242). Ranges from fallout2-ce src/cycle.cc
# colorCycleTicker(): slime 229-232, monitors 233-237, fire_slow 238-242,
# fire_fast 243-247, shoreline 248-253, bobber 254. There are no darker
# animated colors to map them to, so these pixels keep vanilla brightness.
CYCLING_PAL_IDX = range(229, 255)


def _srgb_to_lab(rgb):
    def lin(u):
        u /= 255.0
        return u / 12.92 if u <= 0.04045 else ((u + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in rgb)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


class PaletteMatcher:
    """Nearest-usable-palette-color lookup (RGB or perceptual CIELAB distance)."""

    def __init__(self, pal, perceptual):
        self.pal = pal
        self.perceptual = perceptual
        self.lab = {i: _srgb_to_lab(pal[i]) for i in USABLE_PAL_IDX}
        self.cache = {}

    def nearest(self, rgb):
        key = tuple(int(round(v)) for v in rgb)
        hit = self.cache.get(key)
        if hit is not None:
            return hit
        if self.perceptual:
            t = _srgb_to_lab(key)
            best = min(USABLE_PAL_IDX, key=lambda i: sum((self.lab[i][k] - t[k]) ** 2 for k in range(3)))
        else:
            best = min(USABLE_PAL_IDX, key=lambda i: sum((self.pal[i][k] - key[k]) ** 2 for k in range(3)))
        self.cache[key] = best
        return best


def darken_pixels(pixels, width, height, pal, factor, method):
    """Darken one frame of palette-indexed pixels. Index 0 stays transparent;
    color-cycling pixels (CYCLING_PAL_IDX) are kept so they still animate."""
    matcher = PaletteMatcher(pal, perceptual=(method != "rgb"))
    out = bytearray(pixels)
    if method != "dither":
        for i, c in enumerate(pixels):
            if c and c not in CYCLING_PAL_IDX:
                out[i] = matcher.nearest(tuple(v * factor for v in pal[c]))
        return bytes(out)

    # Floyd-Steinberg error diffusion, only between opaque pixels, damped to
    # 60 % so it recovers shading detail without adding visible noise.
    err = [[0.0, 0.0, 0.0] for _ in pixels]
    for y in range(height):
        for x in range(width):
            i = y * width + x
            if not pixels[i] or pixels[i] in CYCLING_PAL_IDX:
                continue
            tgt =[min(255.0, max(0.0, pal[pixels[i]][k] * factor + err[i][k])) for k in range(3)]
            j = matcher.nearest(tgt)
            out[i] = j
            e = [tgt[k] - pal[j][k] for k in range(3)]
            for dx, dy, wt in ((1, 0, 7 / 16), (-1, 1, 3 / 16), (0, 1, 5 / 16), (1, 1, 1 / 16)):
                xx, yy = x + dx, y + dy
                if 0 <= xx < width and yy < height and pixels[yy * width + xx]:
                    for k in range(3):
                        err[yy * width + xx][k] += e[k] * wt * 0.6
    return bytes(out)


def darken_frm(frm_bytes, pal):
    """
    Return a darkened copy of a single-direction FRM (inven or ground item art).
    Only the pixel data changes; the 62-byte FRM header and per-frame record
    headers (width/height/pixel_count/offsets) are left intact.
    """
    FRM_HEADER = 62
    FRAME_HDR  = 12   # 2+2+4+2+2 bytes: width, height, pixel_count, x_off, y_off
    data = bytearray(frm_bytes)
    frames_per_dir = struct.unpack_from(">H", data, 8)[0]
    pos = FRM_HEADER
    for _ in range(frames_per_dir):
        width, height, pixel_count = struct.unpack_from(">HHI", data, pos)
        pix_start = pos + FRAME_HDR
        data[pix_start:pix_start + pixel_count] = darken_pixels(
            bytes(data[pix_start:pix_start + pixel_count]), width, height,
            pal, DARKEN_FACTOR, DARKEN_METHOD)
        pos = pix_start + pixel_count
    return bytes(data)


def _append_art_lst(game_root, lst_path, frm_name):
    """Read an art .lst (rpu.dat first, then master.dat), append frm_name.
    Returns (extended_lst_bytes, 0-based index of the new entry)."""
    master_dat = os.path.join(game_root, "master.dat")
    rpu_dat = os.path.join(game_root, "mods", "rpu.dat")
    lst = None
    if os.path.isfile(rpu_dat):
        lst = read_file_from_dat(rpu_dat, lst_path)
    if lst is None:
        lst = read_file_from_dat(master_dat, lst_path)
    if lst is None:
        abort(f"{lst_path!r} not found in rpu.dat or master.dat.")

    lines = lst.replace(b"\r\n", b"\n").split(b"\n")
    if lines and lines[-1] == b"":
        lines = lines[:-1]
    index = len(lines)

    if not lst.endswith((b"\n", b"\r\n")):
        lst += b"\n"
    lst += frm_name + b"\n"
    return lst, index


def build_dynmk2_art(game_root):
    """
    Darken the vanilla dynamite inven and ground sprites from master.dat and
    extend inven.lst / items.lst with the new entries.
    Returns dict with keys: inven_frm, inven_lst, inven_idx,
                            ground_frm, items_lst, ground_idx.
    """
    master_dat = os.path.join(game_root, "master.dat")

    pal_raw = read_file_from_dat(master_dat, PAL_INTERNAL)
    if pal_raw is None:
        abort("color.pal not found in master.dat.")
    pal = load_palette(pal_raw)

    art = {}
    for kind, src, lst_path in (("inven", SRC_INVEN_FRM, INVEN_LST),
                                ("ground", SRC_GROUND_FRM, ITEMS_LST)):
        src_frm = read_file_from_dat(master_dat, src)
        if src_frm is None:
            abort(f"{src!r} not found in master.dat.")
        art[f"{kind}_frm"] = darken_frm(src_frm, pal)
        lst, idx = _append_art_lst(game_root, lst_path, b"DYNMK2.FRM")
        art[f"{kind}_idx"] = idx
        art["inven_lst" if kind == "inven" else "items_lst"] = lst

    # Armed inventory sprite, appended to the already-extended inven.lst.
    src_frm = read_file_from_dat(master_dat, SRC_INVEN_ON_FRM)
    if src_frm is None:
        abort(f"{SRC_INVEN_ON_FRM!r} not found in master.dat.")
    art["inven_on_frm"] = darken_frm(src_frm, pal)
    art["inven_on_idx"] = art["inven_idx"] + 1
    art["inven_lst"] += b"DYNMK2ON.FRM\n"
    return art


def build_dat2(file_map):
    """Build a Fallout 2 DAT2 archive.

    file_map: dict of {internal_path (backslash-separated): bytes}
    Returns: bytes of the complete .dat file.
    """
    entries = sorted(file_map.items())
    data_buf = io.BytesIO()
    meta = []

    for path, content in entries:
        offset = data_buf.tell()
        compressed = zlib.compress(content, 6)
        if len(compressed) < len(content):
            data_buf.write(compressed)
            meta.append((path, 1, len(content), len(compressed), offset))
        else:
            data_buf.write(content)
            meta.append((path, 0, len(content), len(content), offset))

    tree_buf = io.BytesIO()
    tree_buf.write(struct.pack("<I", len(meta)))
    for path, compression, uncompressed, packed, offset in meta:
        name = path.encode("latin-1")
        tree_buf.write(struct.pack("<I", len(name)))
        tree_buf.write(name)
        tree_buf.write(struct.pack("<B", compression))
        tree_buf.write(struct.pack("<III", uncompressed, packed, offset))

    data_bytes = data_buf.getvalue()
    tree_bytes = tree_buf.getvalue()
    tree_size  = len(tree_bytes)
    dat_size   = len(data_bytes) + tree_size + 8
    return data_bytes + tree_bytes + struct.pack("<II", tree_size, dat_size)


def build_proto_dynmk2(game_root, inven_fid, ground_fid):
    """Return patched Dynamite MKII proto bytes, derived from proto 51 (inactive dynamite).
    Unscripted (ScriptID -1, as proto 51) so using it reaches the engine's
    explosive code; see MKII_ARMED_PROTO_ID."""
    src_filename = f"{SRC_PROTO_ID:08d}.pro"

    # Prefer a loose override; fall back to master.dat.
    src_disk = os.path.join(game_root, "data", "proto", "items", src_filename)
    if os.path.isfile(src_disk):
        with open(src_disk, "rb") as fh:
            data = bytearray(fh.read())
        print(f"  Proto source: {src_disk}")
    else:
        dat_path = os.path.join(game_root, "master.dat")
        if not os.path.isfile(dat_path):
            abort("master.dat not found. Make sure the path points to the Fallout 2 game directory.")
        raw = read_file_from_dat(dat_path, "proto\\items\\" + src_filename)
        if raw is None:
            abort(f"{src_filename!r} not found in master.dat.")
        data = bytearray(raw)
        print(f"  Proto source: {src_filename} (from master.dat)")

    struct.pack_into(">I", data, OFFSET_PID,       DST_PROTO_ID)
    struct.pack_into(">I", data, OFFSET_TEXT_ID,   MSG_ID_NAME)
    struct.pack_into(">i", data, OFFSET_SCRIPT_ID, -1)
    struct.pack_into(">I", data, OFFSET_COST,      NEW_COST)
    struct.pack_into(">I", data, OFFSET_INVEN_FID, inven_fid)
    struct.pack_into(">I", data, OFFSET_GROUND_FID, ground_fid)
    return bytes(data)


def build_proto_dynmk2_armed(game_root, inven_fid, ground_fid):
    """Return armed Dynamite MKII proto bytes, derived from proto 206 (armed
    dynamite): own PID/TextID, doubled cost, darkened armed inventory sprite.
    The ground FID is the MKII ground sprite: arming changes only the object's
    pid, never its FID, so the armed object keeps the inert one's ground art."""
    data = bytearray(_read_game_file(game_root, f"proto\\items\\{MKII_ARMED_SRC_PROTO_ID:08d}.pro"))
    if struct.unpack_from(">I", data, 32)[0] != 5:
        abort(f"proto {MKII_ARMED_SRC_PROTO_ID} is not a Misc item.")
    if struct.unpack_from(">i", data, OFFSET_SCRIPT_ID)[0] != -1:
        abort(f"proto {MKII_ARMED_SRC_PROTO_ID} has a script; the armed MKII must not.")
    struct.pack_into(">I", data, OFFSET_PID,        MKII_ARMED_PROTO_ID)
    struct.pack_into(">I", data, OFFSET_TEXT_ID,    MKII_ARMED_MSG_NAME)
    struct.pack_into(">I", data, OFFSET_COST,       NEW_COST)
    struct.pack_into(">I", data, OFFSET_INVEN_FID,  inven_fid)
    struct.pack_into(">I", data, OFFSET_GROUND_FID, ground_fid)
    return bytes(data)


def build_proto_keycard(game_root):
    """Return patched key card proto bytes, derived from proto 140 (Access Card)."""
    src_filename = f"{KEYCARD_SRC_PROTO_ID:08d}.pro"

    src_disk = os.path.join(game_root, "data", "proto", "items", src_filename)
    if os.path.isfile(src_disk):
        with open(src_disk, "rb") as fh:
            data = bytearray(fh.read())
        print(f"  Keycard proto source: {src_disk}")
    else:
        dat_path = os.path.join(game_root, "master.dat")
        if not os.path.isfile(dat_path):
            abort("master.dat not found.")
        raw = read_file_from_dat(dat_path, "proto\\items\\" + src_filename)
        if raw is None:
            abort(f"{src_filename!r} not found in master.dat.")
        data = bytearray(raw)
        print(f"  Keycard proto source: {src_filename} (from master.dat)")

    struct.pack_into(">I", data, OFFSET_PID,     KEYCARD_PROTO_ID)
    struct.pack_into(">I", data, OFFSET_TEXT_ID, KEYCARD_MSG_NAME)
    return bytes(data)


def build_proto_mutant_overlord(game_root):
    """Return patched proto-600 bytes (Mutant Overlord, critters namespace),
    derived from proto 120 (Powerful Mutant) with Melchoir's FrmID for visuals
    and boosted HP/AC/XP. See F2Modding/CURRENT_SESSION.md for the research
    behind these numbers."""
    src_filename = f"{MUTANT_OVERLORD_SRC_PROTO_ID:08d}.pro"

    src_disk = os.path.join(game_root, "data", "proto", "critters", src_filename)
    if os.path.isfile(src_disk):
        with open(src_disk, "rb") as fh:
            data = bytearray(fh.read())
        print(f"  Mutant Overlord proto source: {src_disk}")
    else:
        dat_path = os.path.join(game_root, "master.dat")
        if not os.path.isfile(dat_path):
            abort("master.dat not found.")
        raw = read_file_from_dat(dat_path, "proto\\critters\\" + src_filename)
        if raw is None:
            abort(f"{src_filename!r} not found in master.dat.")
        data = bytearray(raw)
        print(f"  Mutant Overlord proto source: {src_filename} (from master.dat)")

    base_hp = struct.unpack_from(">i", data, OFFSET_BASE_STATS + STAT_IDX_MAXHP * 4)[0]
    base_ac = struct.unpack_from(">i", data, OFFSET_BASE_STATS + STAT_IDX_AC * 4)[0]

    struct.pack_into(">I", data, OFFSET_PID,     0x01000000 | MUTANT_OVERLORD_PROTO_ID)
    struct.pack_into(">I", data, OFFSET_TEXT_ID, MUTANT_OVERLORD_MSG_NAME)
    struct.pack_into(">I", data, OFFSET_FRM_ID,  MUTANT_OVERLORD_FRM_ID)
    struct.pack_into(">i", data, OFFSET_BONUS_STATS + STAT_IDX_MAXHP * 4, MUTANT_OVERLORD_HP - base_hp)
    struct.pack_into(">i", data, OFFSET_BONUS_STATS + STAT_IDX_AC * 4,    MUTANT_OVERLORD_AC - base_ac)
    struct.pack_into(">i", data, OFFSET_EXPERIENCE, MUTANT_OVERLORD_XP)
    return bytes(data)


def _read_game_file(game_root, internal_path):
    """Vanilla copy of a game file: patch000.dat first, then master.dat."""
    for dat in ("patch000.dat", "master.dat"):
        dat_path = os.path.join(game_root, dat)
        if os.path.isfile(dat_path):
            raw = read_file_from_dat(dat_path, internal_path)
            if raw is not None:
                return raw
    abort(f"{internal_path!r} not found in patch000.dat or master.dat.")


def build_proto_catalyst(game_root):
    """Return Mutagenic Catalyst proto bytes: proto 329 (Mutagenic Serum) with
    its own PID/TextID and proto 525's (Hypo) inventory sprite."""
    data = bytearray(_read_game_file(game_root, f"proto\\items\\{CATALYST_SRC_PROTO_ID:08d}.pro"))
    art_src = _read_game_file(game_root, f"proto\\items\\{CATALYST_ART_PROTO_ID:08d}.pro")
    if struct.unpack_from(">I", data, 32)[0] != 5:
        abort(f"proto {CATALYST_SRC_PROTO_ID} is not a Misc item.")
    if struct.unpack_from(">i", data, OFFSET_SCRIPT_ID)[0] != -1:
        abort(f"proto {CATALYST_SRC_PROTO_ID} has a script; map inventory items must not.")
    inven_fid = struct.unpack_from(">I", art_src, OFFSET_INVEN_FID)[0]
    struct.pack_into(">I", data, OFFSET_PID,       CATALYST_PROTO_ID)
    struct.pack_into(">I", data, OFFSET_TEXT_ID,   CATALYST_MSG_NAME)
    struct.pack_into(">I", data, OFFSET_INVEN_FID, inven_fid)
    # Remove the serum's "Use On" action: fallout2-ce _proto_action_can_use_on
    # shows it when ExtendedFlags (offset 24) has 0x1000 or the item is a Drug;
    # this is a Misc item, so clearing the bit removes it (0xB000 -> 0xA000).
    ext_flags = struct.unpack_from(">I", data, 24)[0]
    struct.pack_into(">I", data, 24, ext_flags & ~0x1000)
    return bytes(data)


# Item proto subtype -> extra bytes after the 88-byte object header in a MAP
# file (0=Armor 1=Container 2=Drug 3=Weapon 4=Ammo 5=Misc 6=Key); same table
# as tools/map_objects.py ITEM_EXTRA.
MAP_ITEM_EXTRA = {0: 0, 1: 0, 2: 0, 3: 8, 4: 4, 5: 4, 6: 4}


def _add_to_critter_inventory(game_root, map_key, owner, critter_pid, script_index,
                              item_pid, item_proto, quantity, items_lst_lines):
    """Return the vanilla map `map_key` with one stack of `quantity` x item
    `item_pid` (an unscripted Misc item; `item_proto` = its proto bytes)
    appended to a critter's inventory.

    Inventory items are stored right after their owner's 128-byte critter
    record as (uint32 quantity, item record) pairs, and are not part of the
    map's object counts, so the only other change is the owner's inv_count
    (+72). The owner is the one critter object with `critter_pid` whose
    script_index (+68) is `script_index`. Every assumption is checked; any
    mismatch aborts.
    items_lst_lines: the final items.lst lines (index = list position - 1)."""
    name = os.path.basename(map_key)
    data = bytearray(_read_game_file(game_root, map_key))
    u32 = lambda off: struct.unpack_from(">I", data, off)[0]

    if struct.unpack_from(">I", item_proto, 32)[0] != 5:
        abort(f"{name}: item {item_pid} is not a Misc item.")
    if struct.unpack_from(">i", item_proto, OFFSET_SCRIPT_ID)[0] != -1:
        abort(f"{name}: item {item_pid} has a script; map inventory items must not.")

    # Find the owner: critter object (frm type 1) with his PID and script.
    target = struct.pack(">I", critter_pid)
    hits = []
    i = data.find(target)
    while i != -1:
        o = i - 44
        if o >= 0 and (u32(o + 32) >> 24) == 1 and u32(o + 68) == script_index:
            hits.append(o)
        i = data.find(target, i + 1)
    if len(hits) != 1:
        abort(f"{name}: expected exactly 1 {owner} object, found {len(hits)}.")
    own = hits[0]
    elevation = u32(own + 40)
    inv_count = u32(own + 72)
    max_slots = u32(own + 76)

    # Walk his existing inventory to find where it ends.
    def item_size(off):
        pid_field = u32(off + 44)
        if (pid_field >> 24) != 0 or u32(off + 4) != 0xFFFFFFFF or u32(off + 72) != 0:
            abort(f"{name}: unexpected inventory record at {off}.")
        pos = pid_field & 0xFFFFFF
        proto = _read_game_file(game_root, "proto\\items\\" + items_lst_lines[pos - 1])
        return 88 + MAP_ITEM_EXTRA[struct.unpack_from(">I", proto, 32)[0]]

    p = own + 128
    for _ in range(inv_count):
        p += 4                     # quantity
        if u32(p + 44) == item_pid:
            abort(f"{name}: {owner} already carries item {item_pid}.")
        p += item_size(p)
    # The next object must look like a real placed object on his elevation.
    nxt_tile, nxt_elev, nxt_type = u32(p + 4), u32(p + 40), u32(p + 44) >> 24
    if not (nxt_tile < 40000 and nxt_elev == elevation and nxt_type <= 5):
        abort(f"{name}: no valid object after {owner}'s inventory (offset {p}).")
    if max_slots < inv_count + 1:
        abort(f"{name}: {owner}'s max_slots {max_slots} too small.")

    # New object ID. The engine and mapper don't enforce unique IDs (the BIS
    # mapper itself writes duplicates), so this only aims to avoid an obvious
    # clash: one above the highest ID found on anything after the tile data
    # that looks like an object record. IDs >= 18000 are skipped: that range
    # is used by party members, and byte patterns that only look like records
    # produce huge bogus values.
    num_local_vars = struct.unpack_from(">i", data, 0x20)[0]
    num_global_vars = struct.unpack_from(">i", data, 0x30)[0]
    map_flags = u32(0x28)
    elev_count = sum(1 for bit in (0x2, 0x4, 0x8) if not map_flags & bit)
    tile_data_end = 236 + (num_global_vars + num_local_vars) * 4 + elev_count * 10000 * 4
    max_id = 0
    for off in range(tile_data_end, len(data) - 88, 4):
        ptype = u32(off + 44) >> 24
        if (ptype <= 5 and (u32(off + 32) >> 24) == ptype and u32(off + 40) <= 2
                and (u32(off + 4) == 0xFFFFFFFF or u32(off + 4) < 40000)
                and u32(off) < 18000):
            max_id = max(max_id, u32(off))
    obj_id = max_id + 1

    # Object flags = the proto's own Flags (offset 20), as vanilla maps store
    # them: Melchior's existing weapon (proto 118) and misc item (proto 462)
    # both carry their protos' 0xA0000008 verbatim. Charges (Misc extra) stay
    # 0: the protos used here have no power type (-1), so the engine never
    # reads them.
    item = bytearray(88 + 4)                              # Misc: 4 extra bytes (charges = 0)
    struct.pack_into(">I", item, 0,  obj_id)
    struct.pack_into(">I", item, 4,  0xFFFFFFFF)          # tile -1: in an inventory
    struct.pack_into(">I", item, 32, struct.unpack_from(">I", item_proto, OFFSET_FRM_ID)[0])
    struct.pack_into(">I", item, 36, struct.unpack_from(">I", item_proto, 20)[0])   # flags
    struct.pack_into(">I", item, 40, elevation)
    struct.pack_into(">I", item, 44, item_pid)            # items.lst position
    struct.pack_into(">I", item, 48, 0xFFFFFFFF)
    struct.pack_into(">I", item, 64, 0xFFFFFFFF)          # no script
    struct.pack_into(">I", item, 68, 0xFFFFFFFF)

    data[p:p] = struct.pack(">I", quantity) + item
    struct.pack_into(">I", data, own + 72, inv_count + 1)
    print(f"  {name}: {quantity} x item {item_pid} added to {owner}'s inventory "
          f"(item {inv_count + 1} of {inv_count + 1}, ObjID {obj_id}, elevation {elevation})")
    return bytes(data)


def build_map_mbase34(game_root, items_lst_lines):
    """Return MBASE34.MAP bytes with one Mutagenic Catalyst appended to
    Melchior's inventory."""
    return _add_to_critter_inventory(
        game_root, MBASE34_MAP, "Melchior", MELCHIOR_CRITTER_PID, MELCHIOR_SCRIPT_INDEX,
        CATALYST_PROTO_ID, build_proto_catalyst(game_root), 1, items_lst_lines)


def build_map_kladwtwn(game_root, items_lst_lines, mkii_proto):
    """Return KLADWTWN.MAP bytes with a stack of Dynamite MKII appended to
    Sajag's (Golden Gecko barman) inventory, i.e. his barter stock."""
    return _add_to_critter_inventory(
        game_root, KLADWTWN_MAP, "Sajag", SAJAG_CRITTER_PID, SAJAG_SCRIPT_INDEX,
        DST_PROTO_ID, mkii_proto, SAJAG_MKII_QUANTITY, items_lst_lines)


def build_critters_lst(game_root):
    """Return critters.lst bytes: master.dat's 483-line list plus one new
    line for the Mutant Overlord proto. Required for the standalone BIS
    mapper to see/place proto 484 -- see the MUTANT_OVERLORD_PROTO_ID
    comment above for why the list (not just the loose .pro file) is
    needed."""
    dat_path = os.path.join(game_root, "master.dat")
    raw = read_file_from_dat(dat_path, r"proto\critters\critters.lst")
    if raw is None:
        abort("critters.lst not found in master.dat.")
    if not raw.endswith((b"\n", b"\r\n")):
        raw += b"\r\n"
    new_line = f"{MUTANT_OVERLORD_PROTO_ID:08d}.pro\r\n".encode("latin-1")
    return raw + new_line


def build_items_lst(game_root):
    """Return proto\\items\\items.lst bytes: master.dat's 531-line list, then
    Dynamite MKII, the key card, the Mutagenic Catalyst and the armed
    Dynamite MKII, so each custom
    proto's line number equals its proto number (see VANILLA_ITEMS_LST_LINES)."""
    dat_path = os.path.join(game_root, "master.dat")
    raw = read_file_from_dat(dat_path, r"proto\items\items.lst")
    if raw is None:
        abort("items.lst not found in master.dat.")
    lines = [l for l in raw.decode("latin-1").replace("\r\n", "\n").split("\n") if l.strip()]
    if len(lines) != VANILLA_ITEMS_LST_LINES:
        abort(f"master.dat items.lst has {len(lines)} lines, expected {VANILLA_ITEMS_LST_LINES}.")
    for pid in [DST_PROTO_ID, KEYCARD_PROTO_ID, CATALYST_PROTO_ID, MKII_ARMED_PROTO_ID]:
        if pid != len(lines) + 1:
            abort(f"items.lst numbering gap: proto {pid} would land on line {len(lines) + 1}.")
        lines.append(f"{pid:08d}.pro")
    return ("\r\n".join(lines) + "\r\n").encode("latin-1")


# ── Steps ────────────────────────────────────────────────────────────────────

def step_cleanup_loose(game_root):
    """Remove any loose files written by previous installs."""
    removed = []
    for rel in LEGACY_FILES:
        path = os.path.join(game_root, rel)
        if os.path.exists(path):
            try:
                os.chmod(path, 0o644)  # clear read-only if set
                os.remove(path)
                removed.append(rel)
            except OSError as e:
                print(f"  WARNING: could not remove {rel}: {e}")
    if removed:
        for r in removed:
            print(f"  Removed {r}")
    else:
        print("  Nothing to remove.")


def step_build_and_install_dat(game_root):
    """Build f2mod.dat from scripts + proto and copy it to <game>/mods/."""
    file_map = {}

    for dat_path, src_rel in DAT_SCRIPTS.items():
        src = os.path.join(SCRIPT_DIR, src_rel)
        if not os.path.isfile(src):
            abort(f"Source file not found: {src}")
        with open(src, "rb") as fh:
            file_map[dat_path] = fh.read()

    # scripts.lst: the official one (patch000.dat, else master.dat) plus our
    # lines. patch000's list matters: the engine uses each line's
    # "# local_vars=N", and patch000 corrects that value for 32 vanilla scripts.
    # rpu.dat's list is used instead if RPU is installed.
    scripts_lst = None
    rpu_dat = os.path.join(game_root, "mods", "rpu.dat")
    if os.path.isfile(rpu_dat):
        scripts_lst = read_file_from_dat(rpu_dat, r"scripts\scripts.lst")
        if scripts_lst is not None:
            print("  scripts.lst base: rpu.dat")
    if scripts_lst is None:
        scripts_lst = _read_game_file(game_root, r"scripts\scripts.lst")
        print("  scripts.lst base: patch000.dat (or master.dat)")

    # Append the custom entries. Every line is a script slot (0-based index).
    # Line format matters (fallout2-ce scriptsLoadScriptsList): the name is
    # the text before ".int" (a line without ".int" gets no name), and
    # "# local_vars=N" sets how many local variables the script gets (0 if
    # absent). The EXPTNL maps reference npcSargt/scenDoor by index, so the
    # two slots before them (the old, now unused Dynamite MKII scripts) stay
    # as reserved placeholders to keep those indices at 1305/1306.
    text_lines = scripts_lst.replace(b"\r\n", b"\n").split(b"\n")
    if text_lines and text_lines[-1] == b"":
        text_lines = text_lines[:-1]
    first_idx = len(text_lines)
    if first_idx != SCRIPTS_LST_FIRST_CUSTOM_INDEX:
        abort(f"scripts.lst has {first_idx} lines, expected {SCRIPTS_LST_FIRST_CUSTOM_INDEX}.")
    eol = b"\r\n" if b"\r\n" in scripts_lst else b"\n"
    if not scripts_lst.endswith(b"\n"):
        scripts_lst += eol
    for i, line in enumerate(CUSTOM_SCRIPTS_LST_LINES):
        scripts_lst += line.encode("latin-1") + eol
        print(f"  scripts.lst index {first_idx + i}: {line.split(';')[0].strip()}")
    file_map[r"scripts\scripts.lst"] = scripts_lst

    art = build_dynmk2_art(game_root)
    file_map[DST_INVEN_FRM]    = art["inven_frm"]
    file_map[DST_INVEN_ON_FRM] = art["inven_on_frm"]
    file_map[INVEN_LST]        = art["inven_lst"]
    file_map[DST_GROUND_FRM]   = art["ground_frm"]
    file_map[ITEMS_LST]        = art["items_lst"]
    inven_fid    = 0x07000000 | art["inven_idx"]
    inven_on_fid = 0x07000000 | art["inven_on_idx"]
    ground_fid   = 0x00000000 | art["ground_idx"]
    print(f"  Built inven DYNMK2.FRM (index {art['inven_idx']}, FID=0x{inven_fid:08X}, method={DARKEN_METHOD})")
    print(f"  Built inven DYNMK2ON.FRM (index {art['inven_on_idx']}, FID=0x{inven_on_fid:08X}, method={DARKEN_METHOD})")
    print(f"  Built ground DYNMK2.FRM (index {art['ground_idx']}, FID=0x{ground_fid:08X}, method={DARKEN_METHOD})")

    master_dat = os.path.join(game_root, "master.dat")
    rpu_dat    = os.path.join(game_root, "mods", "rpu.dat")
    for dat_msg_path, new_entries in DIALOG_MSG_PATCHES.items():
        raw = None
        if os.path.isfile(rpu_dat):
            raw = read_file_from_dat(rpu_dat, dat_msg_path)
        if raw is None:
            raw = read_file_from_dat(master_dat, dat_msg_path)
        if raw is None:
            abort(f"{dat_msg_path!r} not found in rpu.dat or master.dat.")
        text = raw.decode("latin-1")
        if not text.endswith("\n"):
            text += "\n"
        added = replaced = 0
        for msg_id, msg_text in new_entries:
            entry = f"{{{msg_id}}}{{}}{{{msg_text}}}"
            pattern = re.compile(r'\{' + str(msg_id) + r'\}\{[^}]*\}\{[^}]*\}')
            if pattern.search(text):
                text = pattern.sub(entry, text)
                replaced += 1
            else:
                text += entry + "\n"
                added += 1
        file_map[dat_msg_path] = text.encode("latin-1")
        parts = []
        if added:    parts.append(f"+{added} added")
        if replaced: parts.append(f"{replaced} replaced")
        print(f"  Patched {os.path.basename(dat_msg_path)} ({', '.join(parts)})")

    proto_key = f"proto\\items\\{DST_PROTO_ID:08d}.pro"
    file_map[proto_key] = build_proto_dynmk2(game_root, inven_fid, ground_fid)

    armed_proto_key = f"proto\\items\\{MKII_ARMED_PROTO_ID:08d}.pro"
    file_map[armed_proto_key] = build_proto_dynmk2_armed(game_root, inven_on_fid, ground_fid)

    keycard_proto_key = f"proto\\items\\{KEYCARD_PROTO_ID:08d}.pro"
    file_map[keycard_proto_key] = build_proto_keycard(game_root)

    catalyst_proto_key = f"proto\\items\\{CATALYST_PROTO_ID:08d}.pro"
    file_map[catalyst_proto_key] = build_proto_catalyst(game_root)

    items_lst_key = r"proto\items\items.lst"
    file_map[items_lst_key] = build_items_lst(game_root)
    print(f"  Built items.lst: Dynamite MKII at line {DST_PROTO_ID}, key card at line "
          f"{KEYCARD_PROTO_ID}, Mutagenic Catalyst at line {CATALYST_PROTO_ID}, "
          f"armed Dynamite MKII at line {MKII_ARMED_PROTO_ID}")

    items_lst_lines = [l for l in file_map[items_lst_key].decode("latin-1").splitlines() if l.strip()]
    file_map[MBASE34_MAP] = build_map_mbase34(game_root, items_lst_lines)
    file_map[KLADWTWN_MAP] = build_map_kladwtwn(game_root, items_lst_lines, file_map[proto_key])

    mutant_overlord_key = f"proto\\critters\\{MUTANT_OVERLORD_PROTO_ID:08d}.pro"
    file_map[mutant_overlord_key] = build_proto_mutant_overlord(game_root)

    critters_lst_key = r"proto\critters\critters.lst"
    file_map[critters_lst_key] = build_critters_lst(game_root)
    print(f"  Appended {MUTANT_OVERLORD_PROTO_ID:08d}.pro to critters.lst at line {MUTANT_OVERLORD_PROTO_ID}")

    dat_bytes = build_dat2(file_map)

    mods_dir = os.path.join(game_root, "mods")
    os.makedirs(mods_dir, exist_ok=True)
    out_path = os.path.join(mods_dir, "f2mod.dat")
    with open(out_path, "wb") as fh:
        fh.write(dat_bytes)
    print(f"  Built f2mod.dat ({len(dat_bytes):,} bytes, {len(file_map)} files)")

    pro_crit_msg_key = r"text\english\game\pro_crit.msg"

    return {
        proto_key: file_map[proto_key],
        armed_proto_key: file_map[armed_proto_key],
        keycard_proto_key: file_map[keycard_proto_key],
        catalyst_proto_key: file_map[catalyst_proto_key],
        items_lst_key: file_map[items_lst_key],   # loose copy must replace the old 535-line loose list
        # A loose scripts.lst overrides f2mod.dat's (and the mapper reads only
        # the loose one), so write the same list loose. No trailing newline:
        # the BIS mapper duplicates the last entry otherwise (scripts-lst.md).
        r"scripts\scripts.lst": file_map[r"scripts\scripts.lst"].rstrip(b"\r\n"),
        mutant_overlord_key: file_map[mutant_overlord_key],
        critters_lst_key: file_map[critters_lst_key],
        pro_crit_msg_key: file_map[pro_crit_msg_key],
        # Loose pro_item.msg overrides f2mod.dat's (and the mapper reads only the
        # loose one): write the same, freshly built file, so stale entries
        # from earlier installs can't accumulate.
        r"text\english\game\pro_item.msg": file_map[r"text\english\game\pro_item.msg"],
    }


def step_update_mods_order(game_root):
    """Add f2mod.dat to mods_order.txt (if not already present)."""
    path = os.path.join(game_root, "mods", "mods_order.txt")

    if not os.path.isfile(path):
        with open(path, "w", encoding="latin-1") as fh:
            fh.write("f2mod.dat\n")
        print("  Created mods_order.txt with f2mod.dat")
        return

    with open(path, "r", encoding="latin-1") as fh:
        content = fh.read()

    # Already active (not commented out)?
    if re.search(r"^f2mod\.dat\s*$", content, re.MULTILINE | re.IGNORECASE):
        print("  f2mod.dat already in mods_order.txt — skipped.")
        return

    # Remove any commented-out entry from a previous install.
    content = re.sub(r"^;+\s*f2mod\.dat.*\n?", "", content, flags=re.MULTILINE | re.IGNORECASE)

    if not content.endswith("\n"):
        content += "\n"
    content += "f2mod.dat\n"

    with open(path, "w", encoding="latin-1") as fh:
        fh.write(content)
    print("  Added f2mod.dat to mods_order.txt")


def step_install_loose_protos(game_root, proto_file_map):
    """Write custom protos as loose files too, for the standalone BIS mapper
    (mapper2.exe) to see them in its object palette.

    The mapper is a separate legacy tool with its own config (mapper2.cfg)
    that points only at master_dat/master_patches and critter_dat/
    critter_patches -- it has no concept of the sfall "mods" folder /
    mods_order.txt / f2mod.dat at all. DAT-bundling (done in
    step_build_and_install_dat) is sufficient for the live game but
    invisible to the mapper, which was the root cause of the Mutant Overlord
    critter not appearing in the mapper's palette.

    Safe to write these loose because ddraw.ini already has
    DontDeleteProtos=1, so the game will not delete them on startup either.

    proto_file_map: dict of {internal DAT path -> bytes}, as returned by
    step_build_and_install_dat, so the same already-built proto bytes are
    reused rather than rebuilt (avoids any chance of drift between the two).
    """
    for dat_key, data in proto_file_map.items():
        dst = os.path.join(game_root, "data", dat_key.replace("\\", os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as fh:
            fh.write(data)
        print(f"  Wrote loose {os.path.basename(dst)} ({len(data):,} bytes) for mapper visibility")


def step_install_loose_scripts(game_root):
    """Write scripts that require loose-file access to <game>/data/scripts/."""
    scripts_dir = os.path.join(game_root, "data", "scripts")
    os.makedirs(scripts_dir, exist_ok=True)
    for rel_dest, rel_src in LOOSE_SCRIPTS.items():
        src = os.path.join(SCRIPT_DIR, rel_src)
        if not os.path.isfile(src):
            abort(f"Source file not found: {src}")
        dst = os.path.join(game_root, rel_dest)
        with open(src, "rb") as fh:
            data = fh.read()
        with open(dst, "wb") as fh:
            fh.write(data)
        print(f"  Wrote loose {os.path.basename(dst)} ({len(data):,} bytes)")


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) >= 2:
        game_root = sys.argv[1]
    else:
        print("f2Mod Installer\n---------------")
        game_root = input("Enter the path to your Fallout 2 directory: ").strip().strip('"')

    game_root = os.path.normpath(game_root)

    if not os.path.isdir(game_root):
        abort(f"Directory not found: {game_root}")

    if os.path.basename(game_root).lower() == "data":
        game_root = os.path.dirname(game_root)

    if not os.path.isdir(os.path.join(game_root, "data")):
        abort(
            f"'data' subdirectory not found in {game_root!r}.\n"
            "Make sure you are pointing at the Fallout 2 game folder."
        )

    print(f"\nInstalling into: {game_root}\n")

    print("1. Removing loose files from previous installs ...")
    step_cleanup_loose(game_root)

    print("\n2. Building and installing f2mod.dat ...")
    proto_file_map = step_build_and_install_dat(game_root)

    print("\n3. Updating mods_order.txt ...")
    step_update_mods_order(game_root)

    print("\n4. Installing loose script stubs ...")
    step_install_loose_scripts(game_root)

    print("\n5. Installing loose proto files (for BIS mapper visibility) ...")
    step_install_loose_protos(game_root, proto_file_map)


    print("\nInstallation complete.")


if __name__ == "__main__":
    main()
