from model import *
# party.txt: base pid, level_minimum, level_up_every, level_pids; engine uses level_pids[1..n-1]
PM = {"Skynet": (79, 10, 4, [349, 350, 351, 352, 353]), "Cassidy": (89, 10, 4, [338, 339, 340, 341]),
      "Goris": (152, 10, 4, [319, 320, 321, 322, 323, 324]), "Cyberdog": (136, 9, 4, [334, 335, 336, 337]),
      "K9": (471, 12, 4, [472, 473, 474, 475])}
def stage(name, pl):
    base, mn, ev, pids = PM[name]
    if pl < mn: return base
    lv = min((pl - mn + 1) // ev, len(pids) - 1)   # deterministic (no early rolls)
    return base if lv == 0 else pids[lv]
WINDOW = range(18, 31)
if __name__ == "__main__":
    for pl in WINDOW:
        print(pl, {n: stage(n, pl) for n in PM})
