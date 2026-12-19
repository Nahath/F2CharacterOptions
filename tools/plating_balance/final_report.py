from detail import *
PICK = {"Skynet": (3, 5, 15), "Cyberdog": (18, 30, 25), "K9": (12, 15, 30)}
BITE = {"Cyberdog": (0.70, 40), "K9": (0.30, 0)}
print("Survival index (hits absorbed) per player level; columns Enclave / Broad / Broad-at-120-to-hit")
print("PL | Cassidy+APA2 | Skynet raw -> plated | Cyberdog raw -> plated | K9 raw -> plated")
for pl in WINDOW:
    c = [surv("Cassidy", pl, sc, armor=349) for sc in range(3)]
    row = ["%2d" % pl, "/".join("%.1f" % x for x in c)]
    for n in ("Skynet", "Cyberdog", "K9"):
        raw = [surv(n, pl, sc) for sc in range(3)]
        pla = [surv(n, pl, sc, *PICK[n]) for sc in range(3)]
        row.append("%s -> %s" % ("/".join("%.1f" % x for x in raw), "/".join("%.1f" % x for x in pla)))
    print(" | ".join(row))
print()
print("Ratios: Skynet/Cassidy, Cyberdog/Skynet(plated), K9/Skynet(plated) - min/mean/max over PL 18-30 x 3 scenarios")
def rat(a, b, bp=None):
    rs = []
    for pl in WINDOW:
        for sc in range(3):
            den = surv(b, pl, sc, armor=349) if b == "Cassidy" else surv(b, pl, sc, *PICK[b])
            rs.append(surv(a, pl, sc, *PICK[a]) / den)
    return "%.3f / %.3f / %.3f" % (min(rs), sum(rs) / len(rs), max(rs))
print(" Skynet/Cassidy  ", rat("Skynet", "Cassidy")); print(" Cyberdog/Skynet ", rat("Cyberdog", "Skynet")); print(" K9/Skynet       ", rat("K9", "Skynet"))
print()
print("Melee damage per turn vs late-game targets, dog / Goris ratio per PL (raw -> with bite AP)")
gor = {pl: melee_output(stage("Goris", pl)) for pl in WINDOW}
for n in ("Cyberdog", "K9"):
    a, b = BITE[n]
    raw = [melee_output(stage(n, pl)) / gor[pl] for pl in WINDOW]
    ap = [melee_output(stage(n, pl), a, b) / gor[pl] for pl in WINDOW]
    print(" %-8s" % n, " ".join("%d:%.2f->%.2f" % (pl, r, x) for pl, r, x in zip(WINDOW, raw, ap)))
    print("          mean %.3f -> %.3f, max %.3f" % (sum(raw) / len(raw), sum(ap) / len(ap), max(ap)))
print(" Goris per-turn damage:", " ".join("%d:%.1f" % (pl, gor[pl]) for pl in WINDOW))
