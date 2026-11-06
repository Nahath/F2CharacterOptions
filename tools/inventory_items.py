"""inventory_items.py — build correctly-formed Fallout 2 MAP inventory item
objects (weapon/ammo/drug/misc) from scratch, for giving critters or
containers new inventory via direct binary patching.

Every rule encoded here was derived from a real, multi-hour debugging
session (EXPTNL3.MAP critter armaments, see F2Modding/CURRENT_SESSION.md)
that started from a mapper crash and ended by comparing against real
vanilla inventory data. See mcp/docs/inventory-editing.md for the full
rule writeup with sourcing; this module is the resulting reusable code.

Do NOT rebuild this from first principles again -- the flags convention,
the proto_pid list-position rule, and the max_slots requirement below were
each confirmed against real game data or a real crash, not guessed.
"""

import struct

from map_objects import resolve_lst_filename, read_dat


def get_item_proto_fields(file_or_position: int, dat_paths):
    """Reads (internal_pid, frm_id, flags) from an item proto, resolving
    file_or_position through items.lst position first (see
    map_objects.resolve_lst_filename) -- do not read a proto by assuming
    its filename number equals the map's proto_pid value; they only agree
    outside the low file-number range (see inventory-editing.md)."""
    filename = resolve_lst_filename("items", file_or_position, dat_paths)
    if filename is None:
        filename = f"{file_or_position:08d}.pro"
    raw = None
    for dp in dat_paths:
        raw = read_dat(dp, f"proto\\items\\{filename}")
        if raw is not None:
            break
    if raw is None:
        raise FileNotFoundError(f"item proto not found: {filename} (pos {file_or_position})")
    pid, _textid, frm = struct.unpack_from(">III", raw, 0)
    flags = struct.unpack_from(">I", raw, 20)[0]
    return pid, frm, flags


def build_item_common(obj_id: int, proto_pid: int, frm: int, weapon_hand: str | None = None) -> bytearray:
    """Builds the common 88-byte object header for a new inventory item.

    proto_pid: the value to write into the object's own proto_pid field
    (offset +44) -- this MUST be the target .lst file's list position, not
    the number embedded in the .pro filename (they differ for the known
    low file-number range; see inventory-editing.md). Use
    get_item_proto_fields()'s resolution, or pass the position directly if
    already known.

    frm: the proto's own raw FrmID (offset +8 in the .pro file) -- copied
    directly into the object's frm_pid field, unmodified.

    weapon_hand: None for a plain carried item, "right" or "left" for an
    actively wielded weapon (sets the 0x02000000/0x01000000 equip bit).
    Confirmed against a real armed vanilla raider (Raiders2.map, ObjID
    344): plain items are flags=0x8; a proto's own raw Flags field must
    NEVER be copied into the object -- doing so crashed BIS Mapper on load
    when one ammo proto's raw Flags happened to be 0xffffefff.
    """
    rec = bytearray(88)
    struct.pack_into(">I", rec, 0, obj_id)          # ObjID
    struct.pack_into(">I", rec, 4, 0xFFFFFFFF)      # tile = -1 (inventory item)
    # +8,+12,+16,+20,+24,+28 stay 0 (x,y,sx,sy,frame,orientation)
    struct.pack_into(">I", rec, 32, frm)            # frm_pid (raw proto FrmID)
    item_flags = 0x00000008
    if weapon_hand == "right":
        item_flags |= 0x02000000
    elif weapon_hand == "left":
        item_flags |= 0x01000000
    struct.pack_into(">I", rec, 36, item_flags)     # flags
    struct.pack_into(">I", rec, 40, 0)              # elevation -- should match the parent object's own elevation for full correctness (only ever verified against elevation-0 maps so far)
    struct.pack_into(">I", rec, 44, proto_pid)      # proto_pid = .lst list position
    struct.pack_into(">I", rec, 48, 0xFFFFFFFF)     # critter_idx (n/a for items)
    # +52,+56,+60 light/outline stay 0
    struct.pack_into(">I", rec, 64, 0xFFFFFFFF)     # script_pid
    struct.pack_into(">I", rec, 68, 0xFFFFFFFF)     # map_script_id
    # +72 inv_count = 0, +76 max_slots = 0, +80,+84 stay 0
    return rec


def build_weapon(obj_id: int, proto_pid: int, frm: int, ammo_quantity: int, ammo_type_pid: int) -> bytes:
    """A weapon item, always built as actively wielded (right hand) --
    confirmed necessary for AI to actually use it in combat, not just
    carry it. ammo_type_pid must itself be resolved via items.lst position
    for low-range ammo protos (same rule as proto_pid) -- this is the exact
    bug that caused a real "assertion failed: pid != 0" mapper crash when
    a filename number (8) was used instead of the correct list position
    (14) for Explosive Rocket ammo."""
    rec = build_item_common(obj_id, proto_pid, frm, weapon_hand="right") + bytearray(8)
    struct.pack_into(">i", rec, 88, ammo_quantity)
    struct.pack_into(">i", rec, 92, ammo_type_pid)
    return bytes(rec)


def build_ammo(obj_id: int, proto_pid: int, frm: int, quantity: int) -> bytes:
    """A loose ammo stack. `quantity` is the item's own round count (offset
    +88); the wrapper qty that precedes this record in the parent's
    inventory list should be 1 (one stack object), matching real vanilla
    data (Raiders2.map: wrapper qty=1, item quantity=50)."""
    rec = build_item_common(obj_id, proto_pid, frm) + bytearray(4)
    struct.pack_into(">i", rec, 88, quantity)
    return bytes(rec)


def build_drug(obj_id: int, proto_pid: int, frm: int) -> bytes:
    """A drug (Stimpak, Super Stimpak, etc). No extra fields -- the stack
    count lives entirely in the wrapper qty that precedes this record in
    the parent's inventory list, not in the item itself."""
    return bytes(build_item_common(obj_id, proto_pid, frm))


def inventory_blob(entries: list[tuple[int, bytes]]) -> bytes:
    """entries: list of (wrapper_qty, item_record_bytes). Returns the
    concatenated bytes ready to splice immediately after a parent object's
    own record (see map-geometry.md for the splice recipe). Remember to
    also set the parent's own inv_count (offset +72) to len(entries), AND
    max_slots (offset +76) to at least len(entries) and at least the
    highest ammo_quantity among any weapons included -- both BIS Mapper and
    the live game crash if max_slots is left at its default 0 while
    inv_count is nonzero (confirmed: this alone caused a mapper crash on
    every critter this was tried on)."""
    blob = bytearray()
    for qty, item_bytes in entries:
        blob += struct.pack(">I", qty)
        blob += item_bytes
    return bytes(blob)
