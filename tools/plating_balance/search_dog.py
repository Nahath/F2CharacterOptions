import sys
ARGV = list(sys.argv)
from detail import *
import itertools
SKY = (3, 5, 15)
dog = ARGV[1]
sky = {(pl, sc): surv("Skynet", pl, sc, *SKY) for pl in WINDOW for sc in range(3)}
res = []
for dt, dr, ac in itertools.product(range(0, 21), range(0, 51, 5), range(0, 31, 5)):
    rs = [surv(dog, pl, sc, dt, dr, ac) / sky[(pl, sc)] for pl in WINDOW for sc in range(3)]
    res.append(((max(rs) if min(rs) >= 1.02 else 9 + 1.02 - min(rs)), dt, dr, ac, min(rs), sum(rs) / len(rs), max(rs)))
res.sort()
for r in res[:12]: print("dev %.3f  DT+%d DR+%d AC+%d  min %.3f mean %.3f max %.3f" % r)
