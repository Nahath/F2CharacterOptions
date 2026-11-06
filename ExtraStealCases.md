# Summary

There are two kinds of things I want to enable if the player has taken the thief perk.
The first is items that can only be obtained by stealing when you have the thief perk. These should not be available any other way, even if you kill and loot the NPC. Those are in the first section.

The second section is items that are already carried by the NPC but cannot be stolen (you have to kill and loot them). These items become stealable only if the player has the thief perk.

## npcs with items that can only be gained by the thief perk

| NPC | Location | Script (index) | Items (PID) |
|-----|----------|----------------|-------------|
| Mr. Salvatore | New Reno | ncSalvat.int (442) | Alien Blaster (120) |
| Doc Andrew | Vault City | VCAndy.int (92) | 2x Super Stimpak (144) |
| Metzger | The Den | dcMetzge.int (45) | 3x Stimpak (40) |
| Sgt. Dornan | Navarro | Ccdrill.int (717) | Adv. Power Armor MkII (349) |
| Jo | Modoc | mcJo.int (101) | 10mm SMG (9), 2x 10mm JHP (29) |
| Mayor Ascorti | Redding | RCAscort.int (809) | 1500 caps (PID 41, via item_caps_adjust) |
| Marge LeBarge | Redding | RCMarge.int (693) | 3x Micro Fusion Cell (39) |
| Dan McGrew | Redding | RCMcGrew.int (806) | Sniper Rifle (143) |
| First Citizen Lynette | Vault City | VCLynett.int (127) | Plasma Pistol Ext. Cap. (406) |
| Valerie (Vic's daughter) | Vault City | VCMainWk.int (971) | Super Tool Kit (308) |
| Festus | Gecko | GCFestus.int (130) | Holy Hand Grenade (421) |
| Rose | Modoc | mcRose.int (107) | Cattle Prod (160) |
| Liz | Broken Hills | hcLiz.int (596) | 2x Dean's Electronics (76), 2x Guns and Bullets (102) |
| Intelligent Radscorpion | Broken Hills | hcScorp.int (1172) | Electronic Lockpick MkII (411) |
| Brian (Power Technician) | Broken Hills | hcBrian.int (1131) | 2x RadAway (48) |
| Doc Jubilee | NCR | SCDocJub.int (462) | Fuzzy Painting / "Velvet Elvii" (78) — see note |
| Fergus (Congress House receptionist) | NCR | SCFergus.int (520) | 2x 2mm EC (358), 2x 4.7mm Caseless (359) |
| Westin | NCR | SCWestin.int (470) | Bozar (350) |
| Raul | Navarro | CcRaul.int (1052) | HK P90c (296) |
| Ken Lee | San Francisco | FCKenLee.int (855) | Vindicator Minigun (395), 2x 4.7mm Caseless (359) |
| Big Jesus Mordino | New Reno | ncBigJes.int (455) | H&K G11E (391), 1x 4.7mm Caseless (359) |
| John Bishop | New Reno | ncBishop.int (419) | Pancor Jackhammer (354) |
| Orville Wright | New Reno | ncOrvill.int (438) | Red Ryder LE BB Gun (162), 1x BB's (163) |

### Doc Jubilee painting note
The painting is PID 78 ("Fuzzy Painting" / in-game "Velvet Elvii"). The proto has ScriptID=-1 but
Doc Jubilee's script attaches SIpaint.int (scripts.lst index 953) to the object at runtime. That
script marks Vault 13 on the world map when the player examines the painting. The stolen painting
is created with create_object_sid(78, 0, 0, 953) so it carries the same script and will reveal
Vault 13 when examined — no separate trigger needed on steal.

## npcs that already have items that currently aren't stealable but should be made stealable with the thief perk

| NPC | Location | Script (index) | Item (PID) | Notes |
|-----|----------|----------------|------------|-------|
| President Richardson | Enclave | qhPrzRch.int (802) | Presidential Access Key (495) | Inject a copy (target=2 total); original stays on body and is lootable on death |
