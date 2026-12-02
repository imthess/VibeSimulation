"""What every maths topic is made of: a few input fields, an optional slider, example presets and a compute() that returns a Result."""
import math
import re

from vibesimulation.workspaces.maths.core.expr import ExprError, Formula


class Field:
    def __init__(self, key, label, default, kind="text", choices=(), width=14, tip=""):
        self.key, self.label, self.default, self.kind, self.choices, self.width, self.tip = key, label, str(default), kind, tuple(choices), width, tip


class Slider:
    """Drives one field: the slider's 0..100 maps to lo..hi. integer=True rounds (counts of rectangles, terms ...)."""
    def __init__(self, key, lo, hi, label, integer=False): self.key, self.lo, self.hi, self.label, self.integer = key, lo, hi, label, integer

    def value(self, pos):
        v = self.lo + (self.hi - self.lo) * pos / 100; return str(round(v)) if self.integer else f"{v:.3g}"

    def pos(self, text):
        try: return max(0, min(100, round((float(text) - self.lo) / (self.hi - self.lo) * 100)))
        except (ValueError, ZeroDivisionError): return 0


class Topic:
    def __init__(self, key, group, title, blurb, fields, compute, slider=None, presets=(), play=False, view=None):
        self.key, self.group, self.title, self.blurb, self.fields, self.compute, self.slider, self.presets, self.play, self.view = key, group, title, blurb, fields, compute, slider, list(presets), play, view      # view="calc": the page shows the calculator instead of a graph

    def defaults(self): return {f.key: f.default for f in self.fields}


class Values:
    """The typed fields of a topic, read one by one; a bad entry raises an error that names the field."""
    def __init__(self, topic, vals): self.topic, self.vals = topic, vals

    def label(self, key): return next((f.label for f in self.topic.fields if f.key == key), key)
    def raw(self, key): return str(self.vals.get(key, "")).strip()

    def num(self, key, lo=None, hi=None):
        t = self.raw(key)
        try: v = Formula(t or "x", ()).__call__() if t else math.nan
        except ExprError: v = math.nan
        if not isinstance(v, (int, float)) or not math.isfinite(v): raise ExprError(f"{self.label(key)}: “{t}” is not a number")
        if lo is not None and v < lo: raise ExprError(f"{self.label(key)} must be at least {lo:g}")
        if hi is not None and v > hi: raise ExprError(f"{self.label(key)} must be at most {hi:g}")
        return v

    def limit(self, key):
        """Like num(), but ``inf`` / ``-inf`` / ``∞`` are allowed (for limits at infinity)."""
        t = self.raw(key).lower().replace("∞", "inf").replace(" ", "")
        if t in ("inf", "+inf", "infinity"): return math.inf
        if t in ("-inf", "-infinity"): return -math.inf
        return self.num(key)

    def cnum(self, key):
        """A complex number such as 3+2i, -i, 2e^(i*pi/3), sqrt(-4)."""
        from vibesimulation.workspaces.maths.core.cexpr import ComplexFormula
        t = self.raw(key)
        try: z = ComplexFormula(t, ())() if t else complex(math.nan)
        except ExprError as e: raise ExprError(f"{self.label(key)}: {e}")
        if not (math.isfinite(z.real) and math.isfinite(z.imag)): raise ExprError(f"{self.label(key)}: “{t}” is not a complex number")
        return z

    def cformula(self, key, names=("z",)):
        from vibesimulation.workspaces.maths.core.cexpr import ComplexFormula
        t = self.raw(key)
        if not t: raise ExprError(f"{self.label(key)} is empty")
        try: return ComplexFormula(t, names)
        except ExprError as e: raise ExprError(f"{self.label(key)}: {e}")

    def int(self, key, lo=None, hi=None): return int(round(self.num(key, lo, hi)))
    def text(self, key): return self.raw(key)
    def choice(self, key): return self.raw(key)

    def consts(self, *keys): return {k: self.num(k) for k in keys}

    def formula_text(self, text, names=("x",)):
        """A formula taken from a piece of text (one side of an equation)."""
        try: return Formula(text, names)
        except ExprError as e: raise ExprError(f"{text.strip()}: {e}")

    def formula(self, key, names=("x",), consts=None, optional=False, alias=None):
        t = self.raw(key)
        if not t:
            if optional: return None
            raise ExprError(f"{self.label(key)} is empty")
        if alias: t = re.sub(r"\b" + alias + r"\b", names[0], t)
        try: return Formula(t, names, **(consts or {}))
        except ExprError as e: raise ExprError(f"{self.label(key)}: {e}")
