# Last Interactions

---
**User:** OK, there must have been a reason you chose 2. We don't have access to your exact reasoning, but take a deeper look to see if you can find a reason you may have thought this or some side effect we may have just created.

**Assistant:** No sourced reason found: the original hs_steal (5f5bd16) documented 1=success, 2=fail silently; the c96ad76 rewrite notes assert '2=success (item transferred)' with no source and it was pending test. Likely a misreading of the sfall doc line. Side effects of 1 (from fallout2-ce inventory.cc): items move, Thief-perk injected items now really obtainable (cleanup still correct), XP only at window close if never caught, capped 300-Steal, none from party members; over-weight success shows our 'You steal' plus the weight message, item stays, session penalty still +1 (flagged). Docs updated; no code changed.

---
**User:** Yes, I would like the script to check before rolling.

**Assistant:** Done (installed, not tested in game). hs_steal.ssl now checks weight before the roll with the engine's exact test (inventory weight via has_trait 669 + item_weight(item) * quantity > STAT_carry_amt). Over the limit: shows the engine's message 'You cannot pick that up. You are at your maximum weight capacity.', returns 2 (window stays open, nothing moves, no XP), no roll, no session penalty. Docs and notes updated.

---
**User:** OK, steal fix works. Update any docs needed. I haven't verified the max weight capacity functionality, though.

**Assistant:** Docs updated. debugging-facts.md HOOK_STEAL section: success = 1 marked confirmed in game 2026-12-18; weight check marked not yet tested in game (formula from fallout2-ce source only). sfall-hookscripts.md already listed the correct return values, no change. Both CURRENT_SESSION.md files updated with the confirmation and the pending weight test. Nothing committed.
