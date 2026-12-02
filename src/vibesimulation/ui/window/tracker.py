"""Watches the window for the interaction recorder (common/interactions.py). The bindings are installed once; every handler returns at once
while recording is off, so it costs nothing by default. Typed characters are never looked at."""
from vibesimulation.ui.focus import app_has_focus
import time
import tkinter as tk

from vibesimulation.common.interactions import REC

KEYS_OK = {"Escape": "Esc", "Delete": "Delete", "Insert": "Insert", "Home": "Home", "End": "End", "Prior": "PageUp", "Next": "PageDown"}
PLAIN = {"Control_L", "Control_R", "Alt_L", "Alt_R", "Shift_L", "Shift_R", "Meta_L", "Meta_R", "Super_L", "Super_R", "Caps_Lock", "ISO_Level3_Shift"}
LEAVE_DELAY = 250                      # ms: focus moving to a dialog of this program is not "leaving"


def _texts(c, e=None):
    """The words written on a canvas control; the one under the pointer first."""
    out = []
    try:
        ids = list(c.find_overlapping(e.x - 2, e.y - 2, e.x + 2, e.y + 2)) if e is not None else []
        ids += [i for i in c.find_all() if i not in ids]
        for i in ids:
            if c.type(i) == "text":
                t = str(c.itemcget(i, "text")).strip()
                if t and t not in out: out.append(t)
            if len(out) >= 3: break
    except tk.TclError: pass
    return out


def describe(w, e=None):
    """A short name for the widget that was clicked, or None when it should not be recorded (the program's own pop-up menus are recorded by the menu)."""
    p = w
    while p is not None:
        if getattr(p, "_vs_popup", False): return None
        p = getattr(p, "master", None)
    cls = w.winfo_class(); text = ""
    try:
        if cls in ("Button", "Label", "Checkbutton", "Radiobutton", "TButton", "TCheckbutton", "TRadiobutton", "TLabel", "Menubutton", "TMenubutton"): text = str(w.cget("text")).strip()
    except tk.TclError: pass
    if text: return f"{_kind(cls)} “{text[:60]}”"
    if hasattr(w, "opts") and hasattr(w, "_at") and e is not None:                          # the program's segmented control: which segment
        i = w._at(e.x)
        if i is not None and i < len(w.opts): return f"tab “{w.opts[i][0]}”"
    t = getattr(w, "text", None)
    if isinstance(t, str) and t.strip(): return f"button “{t.strip()[:60]}”"
    if cls == "Canvas":
        tx = _texts(w, e)
        if hasattr(w, "var") and hasattr(w, "flip"): return "a switch"
        if tx: return f"“{tx[0][:60]}”"
        return "the drawing area" if w.winfo_width() > 120 else "a control"
    if cls == "Treeview":
        try:
            row = w.identify_row(e.y) if e is not None else ""
            if w.identify_region(e.x, e.y) == "heading": return f"column heading “{w.heading(w.identify_column(e.x), 'text')}”"
            if row: return "list row “" + (str(w.item(row, "text")).strip() or " ".join(str(v) for v in w.item(row, "values")[:2]))[:60] + "”"
        except (tk.TclError, IndexError): pass
        return "a list"
    if cls in ("Entry", "TEntry", "TCombobox", "Spinbox", "TSpinbox"): return "a text field"
    if cls == "Text": return "a text area"
    if cls in ("Listbox",): return "a list"
    if cls in ("TNotebook",): return "a tab"
    if cls in ("TScale", "Scale"): return "a slider"
    if cls in ("TScrollbar", "Scrollbar"): return None
    return None


def _kind(cls):
    return {"Checkbutton": "tick box", "TCheckbutton": "tick box", "Radiobutton": "choice", "TRadiobutton": "choice"}.get(cls, "button")


def key_name(e):
    """'Ctrl+Shift+T', 'F5', 'Esc' ... or None for ordinary typing."""
    ks = e.keysym
    if ks in PLAIN: return None
    ctrl, alt, shift = bool(e.state & 0x4), bool(e.state & 0x8) or bool(e.state & 0x20000), bool(e.state & 0x1)
    name = KEYS_OK.get(ks) or (ks if (ks.startswith("F") and ks[1:].isdigit()) else None)
    if name is None and (ctrl or alt): name = ks.upper() if len(ks) == 1 else ks
    if name is None: return None
    return "+".join(([m for m, f in (("Ctrl", ctrl), ("Alt", alt), ("Shift", shift)) if f]) + [name])


class Tracker:
    def __init__(self, sh):
        self.sh = sh; root = sh.root; self.away_since = None; self._job = None; self.page = ""
        root.bind_all("<ButtonRelease-1>", self.on_click, add="+")
        root.bind_all("<<ComboboxSelected>>", self.on_combo, add="+")
        root.bind_all("<KeyPress>", self.on_key, add="+")
        for ev in ("<<Increment>>", "<<Decrement>>"): root.bind_all(ev, self.on_spin, add="+")
        root.bind("<FocusOut>", self.on_focus_out, add="+"); root.bind("<FocusIn>", self.on_focus_in, add="+")
        root.bind("<Unmap>", lambda e: self.on_map(e, False), add="+"); root.bind("<Map>", lambda e: self.on_map(e, True), add="+")

    def where(self, w=None):
        try:
            top = w.winfo_toplevel() if w is not None else self.sh.root
            if top is not self.sh.root:
                t = str(top.title()).strip()
                return ("dialog “" + t[:40] + "”") if t else "a dialog"
        except tk.TclError: pass
        return str(getattr(self.sh, "current", "") or "")

    # ---- clicks and options
    def on_click(self, e):
        if not REC.on: return
        w = e.widget
        if not isinstance(w, tk.Misc): return
        try: cls = w.winfo_class()
        except tk.TclError: return
        if cls in ("TScale", "Scale"):
            try: REC.record("option", f"moved a slider to {round(float(w.get()), 2)}", self.where(w))
            except (tk.TclError, ValueError): pass
            return
        what = describe(w, e)
        if what is None: return
        where = self.where(w)
        if cls in ("Checkbutton", "TCheckbutton", "Radiobutton", "TRadiobutton"):
            self._after(lambda: self._state(w), what, "option", where); return
        if hasattr(w, "var") and hasattr(w, "flip"):                                     # the program's own switch
            self._after(lambda: bool(w.var.get()), what, "option", where, label=self._row_label(w)); return
        REC.record("click", "clicked " + what, where)

    @staticmethod
    def _state(w):
        try:
            if w.winfo_class().startswith("T"): return "on" if w.instate(["selected"]) else "off"
            var = w.cget("variable"); return str(w.getvar(var)) if var else ""
        except tk.TclError: return ""

    @staticmethod
    def _row_label(w):
        """The label beside a switch on the Settings page (the first label in the same row)."""
        try:
            for sib in w.master.winfo_children():
                for ch in ([sib] + sib.winfo_children()):
                    if ch.winfo_class() == "Label" and str(ch.cget("font")).find("bold") >= 0 and ch.cget("text"): return ch.cget("text")
        except tk.TclError: pass
        return ""

    def _after(self, read, what, kind, where, label=""):
        """Record the new state once the control has changed (Tk's own class bindings run after ours)."""
        def go():
            try: v = read()
            except Exception: v = ""                                                      # noqa: BLE001
            v = {True: "on", False: "off"}.get(v, v)
            REC.record(kind, f"set {label or what} to {v}" if v != "" else f"changed {label or what}", where)
        self.sh.root.after(30, go)

    def on_combo(self, e):
        if not REC.on or not isinstance(e.widget, tk.Misc): return
        try: REC.record("option", f"chose “{str(e.widget.get())[:60]}” in a list", self.where(e.widget))
        except tk.TclError: pass

    def on_spin(self, e):
        if not REC.on or not isinstance(e.widget, tk.Misc): return
        w = e.widget; self.sh.root.after(30, lambda: REC.record("option", f"turned a dial to {w.get()}", self.where(w)) if w.winfo_exists() else None)

    def on_key(self, e):
        if not REC.wants("key"): return
        k = key_name(e)
        if k: REC.record("key", f"pressed {k}", self.where(e.widget if isinstance(e.widget, tk.Misc) else None))

    # ---- leaving and returning
    def on_focus_out(self, e):
        if e.widget is not self.sh.root or not REC.wants("focus"): return
        if self._job: self.sh.root.after_cancel(self._job)
        self._job = self.sh.root.after(LEAVE_DELAY, self._check_left)

    def _check_left(self):
        self._job = None
        try:
            if not app_has_focus(self.sh.root) and self.away_since is None:
                self.away_since = time.time(); REC.record("focus", "left the program (switched to another window or application)", self.where())
        except tk.TclError: pass

    def on_focus_in(self, e):
        if self.away_since is None or not REC.wants("focus"):
            if e.widget is self.sh.root and REC.on is False: self.away_since = None
            return
        if e.widget is not self.sh.root and not isinstance(e.widget, tk.Misc): return
        secs = time.time() - self.away_since; self.away_since = None
        REC.record("focus", f"came back to the program after {_dur(secs)}", self.where())

    def on_map(self, e, shown):
        if e.widget is not self.sh.root or not REC.wants("focus"): return
        REC.record("focus", "restored the window" if shown else "minimised the window", self.where())


def _dur(s):
    s = int(s)
    return f"{s} s" if s < 60 else f"{s // 60} min {s % 60} s" if s < 3600 else f"{s // 3600} h {(s % 3600) // 60} min"
