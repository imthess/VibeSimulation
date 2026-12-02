"""Units for the calculator: a table of about 150 units, SI prefixes, and quantities that carry their dimensions (metre, kilogram, second, ampere, kelvin, mole, candela, bit).
A Quantity stores its value in base units; adding needs equal dimensions, multiplying and dividing combine them, and `to` converts. Temperatures in °C / °F are handled as the affine units they are."""
from fractions import Fraction as F
import math

DIM = ("m", "kg", "s", "A", "K", "mol", "cd", "bit")
def d(**k): return tuple(k.get(n, 0) for n in DIM)
NONE = d()
L, M, T, I, K, N, J, B = d(m=1), d(kg=1), d(s=1), d(A=1), d(K=1), d(mol=1), d(cd=1), d(bit=1)
def mul(a, b): return tuple(x + y for x, y in zip(a, b))
def div(a, b): return tuple(x - y for x, y in zip(a, b))
def pw(a, n): return tuple(x * n for x in a)

# name -> (factor to base units, dimensions, offset, prefixable)   offset: temperature scales (K = (x + offset) * factor)
U = {}
def u(names, factor, dims, prefixable=False, offset=0):
    for n in names.split(): U[n] = (F(factor) if not isinstance(factor, float) else factor, dims, offset, prefixable)
u("m metre meter metres meters", 1, L, True); u("inch inches", F(254, 10000), L); u("ft foot feet", F(3048, 10000), L); u("yd yard yards", F(9144, 10000), L); u("mi mile miles", 1609344 * F(1, 1000), L)
u("nmi", 1852, L); u("au", 149597870700, L); u("ly", 9460730472580800, L); u("pc parsec", 3.0856775814913673e16, L); u("angstrom", F(1, 10 ** 10), L); u("thou mil", F(254, 10 ** 7), L); u("fathom", F(18288, 10000), L)
u("g gram grams", F(1, 1000), M, True); u("lb lbs pound pounds", F(45359237, 100000000), M); u("oz ounce ounces", F(45359237, 1600000000), M); u("tonne", 1000, M); u("stone", F(45359237 * 14, 100000000), M); u("ton", F(45359237 * 2000, 100000000), M); u("carat", F(2, 10000), M); u("amu dalton", 1.66053906660e-27, M)
u("s sec second seconds", 1, T, True); u("min minute minutes", 60, T); u("h hr hour hours", 3600, T); u("day days", 86400, T); u("week weeks", 604800, T); u("yr year years", 31557600, T); u("fortnight", 1209600, T)
u("A amp ampere", 1, I, True); u("K kelvin", 1, K, True); u("mol", 1, N, True); u("cd candela", 1, J, True)
u("degC celsius", 1, K, False, F(27315, 100)); u("degF fahrenheit", F(5, 9), K, False, F(45967, 100)); u("rankine", F(5, 9), K)
u("bit bits", 1, B, True); u("B byte bytes", 8, B, True)
u("Hz hertz", 1, d(s=-1), True); u("N newton", 1, d(kg=1, m=1, s=-2), True); u("Pa pascal", 1, d(kg=1, m=-1, s=-2), True); u("J joule", 1, d(kg=1, m=2, s=-2), True); u("W watt", 1, d(kg=1, m=2, s=-3), True)
u("C coulomb", 1, d(A=1, s=1), True); u("V volt", 1, d(kg=1, m=2, s=-3, A=-1), True); u("ohm Ω", 1, d(kg=1, m=2, s=-3, A=-2), True); u("S siemens", 1, d(kg=-1, m=-2, s=3, A=2), True)
u("F farad", 1, d(kg=-1, m=-2, s=4, A=2), True); u("H henry", 1, d(kg=1, m=2, s=-2, A=-2), True); u("T tesla", 1, d(kg=1, s=-2, A=-1), True); u("Wb weber", 1, d(kg=1, m=2, s=-2, A=-1), True)
u("L l liter litre liters litres", F(1, 1000), d(m=3), True); u("gal gallon gallons", F(3785411784, 10 ** 12), d(m=3)); u("qt quart", F(946352946, 10 ** 12), d(m=3)); u("pint", F(473176473, 10 ** 12), d(m=3)); u("cup", F(2365882365, 10 ** 13), d(m=3))
u("floz", F(29573529563, 10 ** 15), d(m=3)); u("tbsp", F(14786764782, 10 ** 15), d(m=3)); u("tsp", F(4928921594, 10 ** 15), d(m=3)); u("ha hectare", 10000, d(m=2)); u("acre acres", F(40468564224, 10 ** 7), d(m=2))
u("cal calorie", F(4184, 1000), d(kg=1, m=2, s=-2), True); u("eV", 1.602176634e-19, d(kg=1, m=2, s=-2), True); u("Wh", 3600, d(kg=1, m=2, s=-2), True); u("BTU", 1055.05585262, d(kg=1, m=2, s=-2)); u("erg", F(1, 10 ** 7), d(kg=1, m=2, s=-2))
u("hp horsepower", 745.69987158227022, d(kg=1, m=2, s=-3)); u("bar", 100000, d(kg=1, m=-1, s=-2), True); u("atm", 101325, d(kg=1, m=-1, s=-2)); u("psi", 6894.757293168, d(kg=1, m=-1, s=-2)); u("mmHg torr", 133.322387415, d(kg=1, m=-1, s=-2))
u("lbf", 4.4482216152605, d(kg=1, m=1, s=-2)); u("kgf", 9.80665, d(kg=1, m=1, s=-2)); u("dyn", F(1, 100000), d(kg=1, m=1, s=-2))
u("knot knots kn", F(1852, 3600), d(m=1, s=-1)); u("mph", F(1609344, 1000 * 3600), d(m=1, s=-1)); u("kph", F(1000, 3600), d(m=1, s=-1))
u("rad radian", 1, NONE); u("deg degree degrees °", math.pi / 180, NONE); u("grad gon", math.pi / 200, NONE); u("turn rev", math.tau, NONE); u("arcmin", math.pi / 10800, NONE); u("arcsec", math.pi / 648000, NONE); u("percent", F(1, 100), NONE)
PREFIX = {"Y": 24, "Z": 21, "E": 18, "P": 15, "T": 12, "G": 9, "M": 6, "k": 3, "h": 2, "da": 1, "d": -1, "c": -2, "m": -3, "u": -6, "µ": -6, "n": -9, "p": -12, "f": -15, "a": -18, "z": -21, "y": -24}
BINARY = {"Ki": 10, "Mi": 20, "Gi": 30, "Ti": 40, "Pi": 50}
NOPREFIX = {"min", "mi", "ha", "ft", "cd", "mol", "ly", "au", "pc", "pint", "cup", "h", "hr", "day", "yr", "mil", "kn"}      # names that merely start like a prefixed unit
SPECIAL_DERIVED = (("N", d(kg=1, m=1, s=-2)), ("J", d(kg=1, m=2, s=-2)), ("W", d(kg=1, m=2, s=-3)), ("Pa", d(kg=1, m=-1, s=-2)), ("Hz", d(s=-1)), ("V", d(kg=1, m=2, s=-3, A=-1)), ("ohm", d(kg=1, m=2, s=-3, A=-2)),
                   ("C", d(A=1, s=1)), ("F", d(kg=-1, m=-2, s=4, A=2)), ("H", d(kg=1, m=2, s=-2, A=-2)), ("T", d(kg=1, s=-2, A=-1)), ("S", d(kg=-1, m=-2, s=3, A=2)))
CONSTANTS = {"light": (299792458, d(m=1, s=-1)), "planck": (6.62607015e-34, d(kg=1, m=2, s=-1)), "boltzmann": (1.380649e-23, d(kg=1, m=2, s=-2, K=-1)), "avogadro": (6.02214076e23, d(mol=-1)),
             "gravity": (F(980665, 100000), d(m=1, s=-2)), "G_grav": (6.6743e-11, d(m=3, kg=-1, s=-2)), "e_charge": (1.602176634e-19, d(A=1, s=1)), "me": (9.1093837015e-31, M), "mp": (1.67262192369e-27, M),
             "epsilon0": (8.8541878128e-12, d(kg=-1, m=-3, s=4, A=2)), "mu0": (1.25663706212e-6, d(kg=1, m=1, s=-2, A=-2)), "gas_constant": (8.314462618, d(kg=1, m=2, s=-2, K=-1, mol=-1))}


def lookup(name):
    """name -> (factor, dims, offset) or None. Understands SI prefixes (km, mA, GHz, µs) and binary ones (KiB, MiB)."""
    if name in U: f, dm, off, _ = U[name]; return f, dm, off
    if name in NOPREFIX: return None
    for p, e in BINARY.items():
        if name.startswith(p) and name[len(p):] in ("B", "bit", "byte"): f, dm, off, _ = U[name[len(p):]]; return f * 2 ** e, dm, off
    for p, e in sorted(PREFIX.items(), key=lambda kv: -len(kv[0])):
        if name.startswith(p) and len(name) > len(p):
            base = name[len(p):]
            if base in U and U[base][3]: f, dm, off, _ = U[base]; return f * (F(10) ** e if isinstance(f, F) else 10.0 ** e), dm, off
    return None


class Quantity:
    """A number with dimensions, in base units. `show` remembers the unit the person wrote so the answer comes back in it (5 km + 300 m is shown in km)."""
    def __init__(self, v, dims, show=None): self.v, self.dims, self.show = v, tuple(dims), show
    def __repr__(self): return f"Quantity({self.v}, {self.dims}, {self.show})"
    @property
    def scalar(self): return all(x == 0 for x in self.dims)


def base_text(dims):
    num = [(n, e) for n, e in zip(DIM, dims) if e > 0]; den = [(n, -e) for n, e in zip(DIM, dims) if e < 0]
    f = lambda xs: "·".join(n if e == 1 else f"{n}^{e}" for n, e in xs)
    return (f(num) or "1") + ("/" + (f(den) if len(den) == 1 and den[0][1] == 1 else "(" + f(den) + ")") if den else "") if (num or den) else ""


def natural_unit(dims):
    for name, dm in SPECIAL_DERIVED:
        if dm == dims: return name
    return None


def convert(q, target):
    """Quantity -> (value in the target unit, label). `target` is a Quantity made from a unit expression (value 1 per unit) or a plain unit name."""
    if isinstance(target, str):
        t = lookup(target)
        if t is None: raise ValueError(f"unknown unit “{target}”")
        f, dm, off = t; label = target
    else: f, dm, off, label = target.v, target.dims, 0, target.show or base_text(target.dims)
    if dm != q.dims: raise ValueError(f"cannot convert {base_text(q.dims) or 'a plain number'} to {label} ({base_text(dm) or 'a plain number'}): the dimensions differ")
    return q.v / f - off, label
