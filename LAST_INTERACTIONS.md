# Last Interactions

---
**User:** What are the options for accessing Claude remotely. i.e. this Claude is working from my home PC. Is there a way to see output and give commands from another device while still doing the work on this machine?

**Assistant:** Yes — Claude Code's built-in Remote Control: run `/remote-control` in the current session (keeps conversation history), or start a new session with `claude remote-control` (URL + QR code) / `claude --remote-control` (interactive). Connect from another device via the session URL, the QR code, or Claude app > Code tab. Work stays on the home PC (files, tools, MCP servers); the PC must stay on and reconnects after sleep. Requires claude.ai login (/login), not an API key or Bedrock; disabled if CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC or DISABLE_GROWTHBOOK is set. Not the same as --teleport (pulls a cloud session down). Generic alternatives: remote desktop (Chrome Remote Desktop, RDP, etc.) or SSH into the PC and run claude in a terminal. Source: https://code.claude.com/docs/en/remote-control

---
**User:** Going to get back to the fallout 2 mod. For now, I'm going to shelve the extra map stuff, though I want to get back to it. Since it's been a while, I would like two things: 1. A list of all changes made. 2. A list of issues or intended changes I've said I want to do but haven't been imlemented

**Assistant:** Gave (1) changes list: power armor ST cap 14, Goris robes, Dynamite MKII item, companion implants (3 doctors, robots excluded), custom steal formula + NPC steal table, Thief-perk steal-only items for 24 NPCs, perks (Fast Reload, Mass Lobber, Tactician, Brute Force, buffed Bonus HtH/Ranged, Pyromaniac), Sargeant key card door, Mutant Overlord critter (uncommitted), mantis stub, installer rewrite to f2mod.dat; plus tooling/map work. (2) Open items: Dynamite MKII has no vendor (Golden Gecko sale removed with Klamath patch), Mutant Overlords on MBASE12/MBCLOSE need ECGenMut.int, Brute Force debug messages still in, uncommitted work, Change 2 (steal equipped weapons) removed; shelved map items listed separately. Noted transcripts before 2026-09-09 no longer exist.
