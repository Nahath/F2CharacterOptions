import sys, struct, os
sys.path.insert(0, os.path.dirname(__file__))
from xmsg import read  # noqa  (xmsg prints nothing when given no argv)

ROOT = r"C:\git\f2Mod\F2Modding\Fallout 2"
DATS = [ROOT + r"\mods\f2mod.dat", ROOT + r"\patch000.dat", ROOT + r"\master.dat"]
SKILLS = ["SmallGuns", "BigGuns", "Energy", "Unarmed", "Melee", "Throwing", "FirstAid", "Doctor",
          "Sneak", "Lockpick", "Steal", "Traps", "Science", "Repair", "Speech", "Barter", "Gambling", "Outdoors"]
STATS = ["ST", "PE", "EN", "CH", "IN", "AG", "LK", "MaxHP", "MaxAP", "AC", "Unarmed", "MeleeDmg", "Carry",
         "Seq", "Heal", "Crit", "CritMod", "DTn", "DTl", "DTf", "DTp", "DTe", "DTemp", "DTx",
         "DRn", "DRl", "DRf", "DRp", "DRe", "DRemp", "DRx", "Rad", "Poi", "Age", "Gender"]


def load(path):
    loose = os.path.join(ROOT, "data", path)
    if os.path.exists(loose):
        return open(loose, "rb").read(), "loose"
    for d in DATS:
        b = read(d, path)
        if b:
            return b, os.path.basename(d)
    return None, None


def critter(num):
    b, src = load("proto\\critters\\%08d.pro" % num)
    if not b:
        print(num, "missing"); return
    base = [struct.unpack_from(">i", b, 48 + 4 * i)[0] for i in range(35)]
    bon = [struct.unpack_from(">i", b, 188 + 4 * i)[0] for i in range(35)]
    sk = [struct.unpack_from(">i", b, 328 + 4 * i)[0] for i in range(18)]
    print("critter %d (pid %d, %s): textid=%d" % (num, struct.unpack_from(">i", b, 0)[0], src,
                                                 struct.unpack_from(">i", b, 4)[0]))
    print("   eff: " + " ".join("%s=%d" % (STATS[i], base[i] + bon[i]) for i in range(33)
                                if base[i] + bon[i] or i < 10))
    print("   bonus nonzero: " + " ".join("%s=%d" % (STATS[i], bon[i]) for i in range(35) if bon[i]))
    print("   skills(raw pts): " + " ".join("%s=%d" % (SKILLS[i], sk[i]) for i in range(18) if sk[i]))


def armor(num):
    b, src = load("proto\\items\\%08d.pro" % num)
    if not b:
        print(num, "missing"); return
    ac = struct.unpack_from(">i", b, 57)[0]
    dr = [struct.unpack_from(">i", b, 61 + 4 * i)[0] for i in range(7)]
    dt = [struct.unpack_from(">i", b, 89 + 4 * i)[0] for i in range(7)]
    perk = struct.unpack_from(">i", b, 117)[0]
    print("armor %d (pid %d, %s type=%d weight=%d): AC=%d DT/DR n=%d/%d l=%d/%d f=%d/%d p=%d/%d e=%d/%d emp=%d/%d x=%d/%d perk=%d" % (
        num, struct.unpack_from(">i", b, 0)[0], src, struct.unpack_from(">i", b, 32)[0],
        struct.unpack_from(">i", b, 44)[0], ac,
        *[v for pair in zip(dt, dr) for v in pair], perk))


if __name__ == "__main__":
  for n in [161, 329, 330, 331, 332, 333, 89, 338, 339, 340, 341, 342, 121]:
      critter(n)
  for n in [14, 74, 232, 348, 349]:
      armor(n)
