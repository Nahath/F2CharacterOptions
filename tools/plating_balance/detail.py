import sys
ARGV = list(sys.argv)
from timeline import *
import sys
SC = [("enc", ENCLAVE, 200), ("broad", BROAD, 200), ("broad120", BROAD, 120)]
def plate(dt, dr): return [dt]*5 + [0, dt], [dr]*5 + [0, dr]
def surv(name, pl, sc, dt=0, dr=0, ac=0, armor=None):
    pdt, pdr = plate(dt, dr)
    d = defender(stage(name, pl), pdt, pdr, armor=armor); d["ac"] += ac
    return survival(d, SC[sc][1], SC[sc][2])
if __name__ == "__main__":
    dt, dr, ac = map(int, ARGV[1:4])
    for pl in WINDOW:
        print(pl, " ".join("%s %.3f" % (SC[sc][0], surv("Skynet", pl, sc, dt, dr, ac) / surv("Cassidy", pl, sc, armor=349)) for sc in range(3)))
