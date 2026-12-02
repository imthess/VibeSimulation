"""Multisim (analog) workspace: schematic, JSON and DC results panes."""
import tkinter as tk

from vibesimulation.ui.controls.widgets import Segmented
from vibesimulation.ui.window.pane_workspace import PaneWorkspace
from vibesimulation.workspaces.multisim import demos
from vibesimulation.workspaces.multisim.json_view.json_box import AnalogJsonView
from vibesimulation.workspaces.multisim.results.results_view import ResultsView
from vibesimulation.workspaces.multisim.schematic.schematic_view import SchematicView
class MultisimPage(PaneWorkspace):
    KEY = "multisim"
    NAMES = {"schematic": "Schematic", "json": "Circuit JSON", "results": "DC results"}
    DEFAULT = ["schematic", "json", "results"]

    def make_views(self, ctx, doc):
        return {"schematic": SchematicView(ctx, doc, self), "json": AnalogJsonView(ctx, doc, self), "results": ResultsView(ctx, doc, self)}

    def make_header(self, ctx, doc):
        """The DC / AC switch above the panes."""
        self.demo, self._saved, self._busy = "dc", {}, False
        strip = tk.Frame(self, bd=0); self.strip_lab = tk.Label(strip, text="Circuit", font=ctx.f_small)
        self.strip_lab.pack(side="left", padx=(4, 8))
        self.switch = Segmented(ctx, strip, [(demos.DEMOS[k][0], k) for k in ("dc", "ac")], "dc", self.pick_demo)
        self.switch.pack(side="left")
        self.strip_hint = tk.Label(strip, text=demos.HINT["dc"], font=ctx.f_small, anchor="w"); self.strip_hint.pack(side="left", padx=12)
        def paint():
            P = ctx.P
            for w in (strip, self.strip_lab, self.strip_hint): w.configure(bg=P["bg"])
            self.strip_lab.configure(fg=P["muted"]); self.strip_hint.configure(fg=P["muted"])
        ctx.themed.append(paint); paint()
        doc.subscribe(self._doc_changed)
        return strip

    def __init__(self, ctx, master, shell):
        super().__init__(ctx, master, shell, shell.adoc)
        self.views["results"].page = self; self._hid = False

    # ---- DC / AC demo switch
    def pick_demo(self, key):
        """Switch to the DC or the AC circuit: what you have now is kept for when you come back, and the results box shows what suits the circuit."""
        if key == self.demo: return
        doc = self.shell.adoc
        self._saved[self.demo] = (doc.text, dict(doc.state))
        self._busy = True
        try:
            if key in self._saved: text, state = self._saved[key]; doc.set_text(text, state=state)
            else: doc.load_text(demos.text_of(key))
        finally: self._busy = False
        self.demo = key; self.strip_hint.configure(text=demos.HINT[key])
        self.switch.set(key)
        rv = self.views["results"]; mode = demos.DEMOS[key][2]
        if rv.mode != mode: rv.set_mode(mode)
        if mode == "ph": rv.panels["ph"].run()                         # the phasors are there at once, no need to press Solve

    def _doc_changed(self, kind="changed"):
        """A circuit opened from a file or an example: the switch shows whether it is a DC or an AC circuit."""
        if self._busy or kind != "changed": return
        nl = self.shell.adoc.netlist
        if nl is None: return
        k = demos.kind_of(nl)
        if k != self.demo: self.demo = k; self.switch.set(k); self.strip_hint.configure(text=demos.HINT[k])

    def give_room(self, on):
        """Plots need space: while an analysis other than the operating point is shown, the JSON pane steps aside (View menu brings it back)."""
        if on and "json" not in self.hidden: self._hid = True; self.hidden.add("json"); self.layout()
        elif not on and self._hid: self._hid = False; self.hidden.discard("json"); self.layout()
