from detail import *
import itertools
SKY = (3, 5, 15)
sky = {(pl, sc): surv("Skynet", pl, sc, *SKY) for pl in WINDOW for sc in range(3)}
res = []
for dt, dr, ac in itertools.product(range(0, 26), range(0, 51, 5), range(0, 41, 5)):
    out = []
    for dog in ("Cyberdog", "K9"):
        rs = [surv(dog, pl, sc, dt, dr, ac) / sky[(pl, sc)] for pl in WINDOW for sc in range(3)]
        out.append((min(rs), sum(rs) / len(rs), max(rs)))
    mn = min(o[0] for o in out); mx = max(o[2] for o in out)
    res.append(((mx if mn >= 1.02 else 9 + 1.02 - mn), dt, dr, ac, out))
res.sort(key=lambda r: r[0])
for r in res[:10]: print("max %.3f DT+%d DR+%d AC+%d" % r[:4], " ".join("[%.3f %.3f %.3f]" % o for o in r[4]))
