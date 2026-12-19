from timeline import *
import itertools, functools
SC = [("enc", ENCLAVE, 200), ("broad", BROAD, 200), ("broad120", BROAD, 120)]
@functools.lru_cache(None)
def cass(pl, sc):
    name, mix, th = SC[sc]
    return survival(defender(stage("Cassidy", pl), armor=349), mix, th)
def plate(dt, dr):
    return [dt, dt, dt, dt, dt, 0, dt], [dr, dr, dr, dr, dr, 0, dr]
def sky(pl, sc, dt, dr, ac):
    name, mix, th = SC[sc]
    pdt, pdr = plate(dt, dr)
    d = defender(stage("Skynet", pl), pdt, pdr); d["ac"] += ac
    return survival(d, mix, th)
res = []
for dt, dr, ac in itertools.product(range(0, 13), range(0, 31, 5), (0, 5, 10, 15)):
    rs = [sky(pl, sc, dt, dr, ac) / cass(pl, sc) for pl in WINDOW for sc in range(3)]
    res.append((max(abs(r - 1.07) for r in rs), dt, dr, ac, min(rs), sum(rs) / len(rs), max(rs)))
res.sort()
for r in res[:15]: print("dev %.3f  DT+%d DR+%d AC+%d  min %.3f mean %.3f max %.3f" % r)
