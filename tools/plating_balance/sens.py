import detail, model
from detail import *
PICK = {"Skynet": (3, 5, 15), "Cyberdog": (18, 30, 25), "K9": (12, 15, 30)}
def summary(a, b, armor_b=None):
    rs = [surv(a, pl, sc, *PICK[a]) / (surv(b, pl, sc, armor=349) if b == "Cassidy" else surv(b, pl, sc, *PICK[b])) for pl in WINDOW for sc in range(3)]
    return "min %.3f mean %.3f max %.3f" % (min(rs), sum(rs) / len(rs), max(rs))
for crit in (0, 7, 15):
    model.survival.__defaults__ = (200, crit)
    detail.survival = model.survival
    print("enemy crit stat", crit, "| Skynet/Cassidy", summary("Skynet", "Cassidy"), "| Cyberdog/Skynet", summary("Cyberdog", "Skynet"), "| K9/Skynet", summary("K9", "Skynet"))
