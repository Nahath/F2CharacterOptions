import sys, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = sys.argv[:1]
import stats
I = lambda b, o: struct.unpack_from(">i", b, o)[0]
_lst = stats.load("proto\items\items.lst")[0].decode("latin-1").splitlines()
def item(pid):
    b, src = stats.load("proto\items\\" + _lst[pid - 1].strip())
    assert I(b, 0) == pid, (pid, I(b, 0))
    return b, src
def weapon(n):
    b, src = item(n)
    assert I(b, 32) == 3, (n, I(b, 32))
    return dict(n=n, src=src, min=I(b,61), max=I(b,65), dtype=I(b,69), r1=I(b,73), r2=I(b,77), minst=I(b,85),
                ap1=I(b,89), ap2=I(b,93), perk=I(b,101), burst=I(b,105), cal=I(b,109), ammo=I(b,113), mag=I(b,117))
def ammo(n):
    b, src = item(n)
    assert I(b, 32) == 4, (n, I(b, 32))
    return dict(n=n, src=src, cal=I(b,57), qty=I(b,61), acmod=I(b,65), drmod=I(b,69), mult=I(b,73), div=I(b,77))
def armor(n):
    b, src = item(n)
    assert I(b, 32) == 0
    return dict(n=n, src=src, ac=I(b,57), dr=[I(b,61+4*i) for i in range(7)], dt=[I(b,89+4*i) for i in range(7)], perk=I(b,117))
if __name__ == "__main__":
    for w in [8, 15, 233, 397, 28, 118, 401, 350, 389, 12, 392, 13, 11, 400, 143, 23, 354, 268, 355, 395]:
        print(weapon(w))
    for a in [14, 32, 382, 33, 34, 35, 36, 38, 39, 95, 358, 363]:
        print(ammo(a))
    for a in [1, 2, 17, 381, 239, 3, 232, 348, 349, 240]:
        print(armor(a))
