import sys, os, struct
sys.argv = sys.argv[:1]
import stats
def crit(num):
    b, src = stats.load("proto\critters\%08d.pro" % num)
    base = [struct.unpack_from(">i", b, 48 + 4*i)[0] for i in range(35)]
    bon = [struct.unpack_from(">i", b, 188 + 4*i)[0] for i in range(35)]
    sk = [struct.unpack_from(">i", b, 328 + 4*i)[0] for i in range(18)]
    e = [base[i] + bon[i] for i in range(35)]
    return dict(num=num, src=src, kill=struct.unpack_from(">i", b, 408)[0], e=e, sk=sk,
                hp=e[7], ap=e[8], ac=e[9], md=e[11], crit=e[15], bc=e[16], dt=e[17:24], dr=e[24:31],
                ST=e[0], PE=e[1], AG=e[5])
if __name__ == "__main__":
    for n in [79,353,136,337,471,475,89,341,152,324, 7,8,245,119,120,256,246,247,248,249,250,251,291,75,238,254,261,258,242,243]:
        c = crit(n)
        print(n, c["src"], "kill", c["kill"], "HP", c["hp"], "AP", c["ap"], "AC", c["ac"], "MD", c["md"], "Crit", c["crit"], "BC", c["bc"],
              "ST/PE/AG", c["ST"], c["PE"], c["AG"], "DT", c["dt"], "DR", c["dr"], "sk(sg,bg,en,un,me)", c["sk"][:5])
