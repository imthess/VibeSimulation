"""One chip on its own: its IC view (the package, pin numbers, the signal on every pin) next to its X-ray view (the gates inside and which
pin each one uses), plus a pin table.  Opened from the Chips and IC library tabs so a chip can be checked against its datasheet.

For a chip of the circuit the signals are the circuit's; for a chip taken from the library every pin simply shows its datasheet name."""
import io
import tkinter as tk
from tkinter import ttk

from vibesimulation.ui.controls.widgets import Btn
from vibesimulation.ui.look.theme import auto
from vibesimulation.workspaces.logisim.ic import catalog as K, report, schematic as S, xray as X
from vibesimulation.workspaces.logisim.ic.mapper import GND, ICPlan, VCC, Cell, ChipInst

LABEL_W = 150                       # room for the pin names left and right of the package


def library_chip(part):
    """A chip of the library with nothing wired: every unit is drawn as in use, and every pin carries its datasheet name as its signal."""
    cat = K.chip(part)
    names = {}; pins = {}
    for p in range(1, cat.pins + 1):
        k = cat.pin_kind(p)
        if k == "vcc": pins[p] = VCC
        elif k == "gnd": pins[p] = GND
        elif k == "nc": pins[p] = None
        else: pins[p] = f"pin{p}"; names[f"pin{p}"] = cat.pin_name(p)
    inst = ChipInst("U1", part, [Cell(part, {}) for _ in cat.units], {}, pins)
    return ICPlan([inst], [], names, [], [], {}), inst


def pin_roles(cat):
    """pin -> what the pin does inside the package (gate number and input / output, or the shared control)."""
    out = {}
    gate = X.is_gate_chip(cat)
    for i, u in enumerate(cat.units):
        for role, pin in u.pins:
            for q in (pin if isinstance(pin, tuple) else (pin,)):
                if gate: out[q] = f"gate {i + 1} {'output' if role == 'out' else 'input'}"
                else: out[q] = (f"unit {i + 1} " if len(cat.units) > 1 else "") + role
    for role, pin in cat.common: out[pin] = f"all units: {role}"
    return out


def mini(plan, inst, xray):
    """A one-chip Schematic (the same drawing code as the IC and X-ray tabs) and its node."""
    n = S._chip_node(inst, xray)
    n.x, n.y = LABEL_W + 10, 30
    sch = S.Schematic(plan, [n], [], {}, n.w + 2 * LABEL_W + 20, n.y + n.h + 50, {}, xray)
    return sch, n


def draw_mini(r, sch, n, value=None, hot=None):
    S._chip(r, sch, n, value or (lambda net: None), hot)
    plan, ch = sch.plan, n.chip; cat = ch.chip
    x0, x1 = n.x, n.x + n.w
    for p in n.pins:
        pn = int(p.key); y = n.y + p.dy
        net = ch.pins.get(pn); kind = cat.pin_kind(pn)
        sig = "" if kind == "nc" else "–" if net is None else "+5 V" if net == VCC else "GND" if net == GND else plan.name(net)
        name = cat.pin_name(pn)
        if not n.xray: r.text(x0 + 8 if p.side == "L" else x1 - 8, y, p.key, 6.5, "#e5e7eb", True, "w" if p.side == "L" else "e")
        col = "#b91c1c" if net == VCC else "#1d4ed8" if net == GND else "#0f766e" if kind in ("out", "io") else "#111827"
        if p.side == "L":
            r.text(x0 - 12, y, f"{sig}   {name}" if sig and sig != name else name, 8, col, True, "e")
        else:
            r.text(x1 + 12, y, f"{name}   {sig}" if sig and sig != name else name, 8, col, True, "w")


def to_png(plan, inst, value=None, scale=1.6):
    """IC view and X-ray view of the chip side by side, with a caption each."""
    from PIL import Image, ImageDraw
    from vibesimulation.common.png_writer import LIGHT, PilRenderer, canvas
    ims = []
    for xray in (False, True):
        sch, n = mini(plan, inst, xray)
        im, d, tf = canvas((0, 0, sch.width, sch.height), scale, 8, "#ffffff")
        draw_mini(PilRenderer(d, tf, scale, LIGHT), sch, n, value)
        ims.append(im)
    cap = 34
    out = Image.new("RGB", (sum(i.width for i in ims), max(i.height for i in ims) + cap), "#ffffff")
    d = ImageDraw.Draw(out); x = 0
    for title, im in zip(("IC view", "X-ray view"), ims):
        out.paste(im, (x, cap)); d.text((x + 12, 10), f"{inst.ref}  {inst.part}  -  {inst.chip.title}  ({title})", fill="#111827"); x += im.width
    return out


class ChipView(tk.Toplevel):
    def __init__(self, win, plan, inst, live=True):
        super().__init__(win)
        ctx = win.ctx; self.ctx, self.plan, self.inst, self.win = ctx, plan, inst, win
        self.value = win.sess.value if live else None
        cat = inst.chip; P = ctx.P
        self.title(f"{inst.part} - IC view and X-ray view"); self.geometry("1180x760"); self.minsize(760, 480)
        self.configure(bg=P["card"]); self.columnconfigure(0, weight=1); self.columnconfigure(1, weight=1); self.rowconfigure(2, weight=1); self.rowconfigure(4, weight=1)
        tk.Label(self, text=f"{inst.ref}  {inst.part}  -  {cat.title}", font=ctx.f_bold, bg=P["card"], fg=P["text"], anchor="w").grid(row=0, column=0, columnspan=2, sticky="ew", padx=12, pady=(10, 0))
        note = f"{cat.pins}-pin DIP, pin 1 at the notch, pins numbered anticlockwise.  " + (cat.notes or "") if cat.pins else ""
        tk.Label(self, text=note, font=ctx.f_small, bg=P["card"], fg=P["muted"], anchor="w", justify="left", wraplength=1100).grid(row=1, column=0, columnspan=2, sticky="ew", padx=12)
        from vibesimulation.workspaces.logisim.ic.view import Zoom
        self.zooms = []
        for col, xray in enumerate((False, True)):
            sch, n = mini(plan, inst, xray)
            z = Zoom(ctx, self, (lambda s=sch: (0, 0, s.width, s.height)), (lambda r, s=sch, n=n: draw_mini(r, s, n, self.value)))
            z.c.configure(bg=P["canvas"]); z.c.grid(row=2, column=col, sticky="nsew", padx=(12, 4) if col == 0 else (4, 12), pady=(8, 4)); self.zooms.append(z)
        for col, t in enumerate(("IC view: the package as it appears in the IC view", "X-ray view: the gates inside, and the pin each one uses")):
            tk.Label(self, text=t, font=ctx.f_small, bg=P["card"], fg=P["muted"], anchor="w").grid(row=3, column=col, sticky="w", padx=14)
        cols = (("pin", "Pin", 46), ("name", "Name", 80), ("kind", "Type", 70), ("role", "Inside the chip", 170), ("sig", "Signal", 160))
        self.tree = ttk.Treeview(self, columns=[c[0] for c in cols], show="headings", selectmode="browse", style="Modern.Treeview", height=8)
        for c, t, w in cols: self.tree.heading(c, text=t); self.tree.column(c, width=w, minwidth=40, anchor="center" if c == "pin" else "w", stretch=c == "sig")
        sy = ttk.Scrollbar(self, command=self.tree.yview, style="Thin.Vertical.TScrollbar"); self.tree.configure(yscrollcommand=auto(sy))
        self.tree.grid(row=4, column=0, columnspan=2, sticky="nsew", padx=(12, 12), pady=(4, 0)); sy.grid(row=4, column=1, sticky="nse", padx=(0, 12), pady=(4, 0))
        roles = pin_roles(cat); kinds = {"in": "input", "out": "output", "io": "in/out", "vcc": "power +5 V", "gnd": "ground", "nc": "not connected"}
        for p in range(1, cat.pins + 1):
            net = inst.pins.get(p); k = cat.pin_kind(p)
            sig = "NC" if k == "nc" else "-" if net is None else "+5 V" if net == VCC else "GND" if net == GND else plan.name(net)
            self.tree.insert("", "end", iid=str(p), values=(p, cat.pin_name(p), kinds[k], roles.get(p, "power" if k in ("vcc", "gnd") else ""), sig), tags=("odd",) if p % 2 else ())
        self.tree.tag_configure("odd", background=P["field"])
        bar = tk.Frame(self, bg=P["card"]); bar.grid(row=5, column=0, columnspan=2, sticky="ew", padx=12, pady=10)
        Btn(ctx, bar, "Download picture", self.save_png, "secondary", pady=4).tip("Both views of this chip as one .png").pack(side="left")
        Btn(ctx, bar, "Download pin table", self.save_csv, "ghost", pady=4).tip("The pin table as a .csv file").pack(side="left", padx=6)
        Btn(ctx, bar, "Close", self.destroy, "ghost", pady=4).pack(side="right")
        self.bind("<Escape>", lambda e: self.destroy())
        self.after(50, lambda: [z.fit() for z in self.zooms])

    def _save(self, title, ext, name, data, binary):
        p = self.ctx.choose_file("save", title, [ext], name)
        if not p: return
        if not p.lower().endswith(ext): p += ext
        try:
            with open(p, "wb" if binary else "w", **({} if binary else {"encoding": "utf-8", "newline": ""})) as f: f.write(data)
        except Exception as e:                                           # noqa: BLE001
            self.ctx.say(title, str(e), self); return
        self.ctx.say("Saved", p, self)

    def save_png(self):
        buf = io.BytesIO(); to_png(self.plan, self.inst, self.value).save(buf, "PNG")
        self._save("Save chip picture", ".png", f"{self.inst.part}.png", buf.getvalue(), True)

    def save_csv(self):
        rows = [self.tree.item(i, "values") for i in self.tree.get_children()]
        self._save("Save pin table", ".csv", f"{self.inst.part}_pins.csv", report.to_csv(rows, ("Pin", "Name", "Type", "Inside the chip", "Signal")), False)
