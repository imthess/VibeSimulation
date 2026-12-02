"""Logisim box 4: the Verilog of the circuit, written live while you build (read only; hidden until it is switched on in View)."""
import re
import tkinter as tk
from tkinter import ttk

from vibesimulation.ui.controls.widgets import Btn, Notice
from vibesimulation.ui.look.theme import auto
from vibesimulation.ui.views.base import View
from vibesimulation.workspaces.logisim.export.verilog_live import project_verilog
from vibesimulation.workspaces.verilog.editor.highlight import VerilogHighlighter


def with_header(text):
    used = sorted(set(re.findall(r"\bvs_\w+", text)))
    head = "// Written by VibeSimulation.\n"
    if used: head += f"// Library parts used ({', '.join(used)}) are VibeSimulation cells with Logisim's behaviour; other tools need their own models for them.\n"
    return head + "\n" + text


class VerilogLiveView(View):
    number, title, hint = None, "Verilog", "written from the circuit"
    DELAY = 250

    def build(self):
        ctx = self.ctx; b = self.body; self.main = None; self._timer = None; self.text = ""; b.rowconfigure(0, weight=1); b.columnconfigure(0, weight=1)
        Btn(ctx, self.tools, "⧉", self.copy, "ghost", padx=9, pady=0, font=ctx.f_icon).tip("Copy Verilog").pack(side="right")
        Btn(ctx, self.tools, "Open in Verilog", lambda: self.main.to_verilog(), "ghost", padx=9, pady=0).tip("Open this project in the Verilog workspace").pack(side="right")
        Btn(ctx, self.tools, "Save .v", lambda: self.main.logisim_verilog_save(), "ghost", padx=9, pady=0).tip("Download Verilog (.v)").pack(side="right")
        box = tk.Frame(b, bd=0); box.grid(row=0, column=0, sticky="nsew"); box.columnconfigure(0, weight=1); box.rowconfigure(0, weight=1); self.box = box
        self.txt = tk.Text(box, wrap="none", undo=False, font=ctx.f_mono, height=6, bd=0, highlightthickness=0, padx=12, pady=10, relief="flat", state="disabled")
        sy = ttk.Scrollbar(box, command=self.txt.yview, style="Thin.Vertical.TScrollbar")
        sx = ttk.Scrollbar(box, orient="horizontal", command=self.txt.xview, style="Thin.Horizontal.TScrollbar")
        self.txt.configure(yscrollcommand=auto(sy), xscrollcommand=auto(sx))
        self.txt.grid(row=0, column=0, sticky="nsew"); sy.grid(row=0, column=1, sticky="ns"); sx.grid(row=1, column=0, sticky="ew")
        self.hl = VerilogHighlighter(self.txt)
        self.status = Notice(ctx, b, height=2); self.status.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        self.card.bind("<Map>", lambda e: self.refresh())
        ctx.themed.append(self._paint); self._paint()

    def _paint(self):
        P = self.ctx.P
        self.box.configure(bg=P["card"])
        self.txt.configure(bg=P["field"], fg=P["text"], insertbackground=P["text"], selectbackground=P["sel"], selectforeground=P["text"])
        self.hl.configure(P); self.hl.apply(); self.txt.tag_raise("sel")

    def on_doc(self, kind):
        if kind not in ("changed", "circuits"): return
        if self._timer: self.ctx.root.after_cancel(self._timer)
        self._timer = self.ctx.root.after(self.DELAY, self.refresh)

    def refresh(self):
        """Write the Verilog again (only while the pane is shown)."""
        self._timer = None
        try: shown = self.card.winfo_ismapped()
        except tk.TclError: return
        if not shown: return
        text, why = project_verilog(self.doc)
        if text is None:
            self.status.set("✘ " + why + ("  (showing the last good Verilog)" if self.text else ""), "bad"); return
        text = with_header(text)
        n = text.count("\nmodule ") + text.startswith("module ")
        self.status.set(f"✔ {n} module{'s' if n != 1 else ''}, {text.count(chr(10))} lines", "ok")
        if text == self.text: return
        self.text = text; top = self.txt.yview()[0]
        self.txt.configure(state="normal"); self.txt.delete("1.0", "end"); self.txt.insert("1.0", text); self.txt.configure(state="disabled")
        self.hl.apply(); self.txt.yview_moveto(top)

    def copy(self):
        self.ctx.root.clipboard_clear(); self.ctx.root.clipboard_append(self.text)
        self.status.set("Copied the Verilog.", "ok")
