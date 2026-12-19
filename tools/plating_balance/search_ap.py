from timeline import *
import itertools
gor = {pl: melee_output(stage("Goris", pl)) for pl in WINDOW}
for dog in ("Cyberdog", "K9"):
    print("==", dog)
    print(" per PL, no AP / full AP:", " ".join("%d:%.2f/%.2f" % (pl, melee_output(stage(dog, pl)) / gor[pl], melee_output(stage(dog, pl), 1.0, 100) / gor[pl]) for pl in WINDOW))
    res = []
    for a, b in itertools.product([x / 10 for x in range(0, 11)], range(0, 61, 5)):
        rs = [melee_output(stage(dog, pl), a, b) / gor[pl] for pl in WINDOW]
        res.append((abs(sum(rs) / len(rs) - 0.93) + (9 if max(rs) > 1.10 else 0), a, b, min(rs), sum(rs) / len(rs), max(rs)))
    res.sort()
    for r in res[:8]: print("  DT-%d%% DR-%d  min %.3f mean %.3f max %.3f" % (r[1] * 100, r[2], r[3], r[4], r[5]))
