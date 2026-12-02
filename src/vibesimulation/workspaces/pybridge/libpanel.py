"""Settings > Python Libraries: a VS Code-style library manager. A catalogue of common libraries with what is installed in the chosen interpreter, whether each fits it,
install / upgrade / uninstall, a dry-run compatibility check with the libraries already there, a PyPI lookup for any name, and requirements.txt in and out.
The work (pip, PyPI) is in pkgmanager.py and runs on a background thread; results come back through the Python page's ui() queue."""
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from vibesimulation.ui.controls.widgets import Btn
from vibesimulation.workspaces.pybridge import pkgmanager as PM
from vibesimulation.workspaces.pybridge.service import find_interpreters

OK, NO = "✓", "✗"


class LibraryPanel:
    def __init__(self, ctx, parent, page):
        self.ctx, self.page, self.parent = ctx, page, parent; self.hub = page.shell.pages["maths"]; self.py = self.hub.python; self.busy = False; self.have = {}; self.rows = []
        P = ctx.P; self.box = page.frame(parent); self.box.pack(fill="both", expand=True, padx=4, pady=(14, 4))
        page.lab(self.box, "LIBRARIES", "muted", font=ctx.f_small, anchor="w").pack(fill="x")
        top = page.frame(self.box); top.pack(fill="x", pady=(4, 2))
        page.lab(top, "Interpreter", "muted", font=ctx.f_small).pack(side="left", padx=(0, 6))
        self.interps = find_interpreters(); labels = [l for l, p in self.interps]; cur = next((l for l, p in self.interps if p == self.py.svc.python), None)
        if cur is None and self.py.svc.python: labels.append(f"Chosen: {self.py.svc.python}"); self.interps.append((labels[-1], self.py.svc.python)); cur = labels[-1]
        self.iv = tk.StringVar(value=cur or (labels[0] if labels else "")); self.icombo = ttk.Combobox(top, textvariable=self.iv, values=labels, state="readonly", style="Modern.TCombobox", width=44); self.icombo.pack(side="left")
        self.icombo.bind("<<ComboboxSelected>>", self.pick_interpreter)
        self.status = page.lab(self.box, "", "muted", font=ctx.f_small, anchor="w", justify="left", wraplength=640); self.status.pack(fill="x", pady=(2, 6))
        bar = page.frame(self.box); bar.pack(fill="x")
        self.q = tk.StringVar(); e = ttk.Entry(bar, textvariable=self.q, width=22, style="Modern.TEntry"); e.pack(side="left", padx=(0, 6)); self.q.trace_add("write", lambda *a: self.fill())
        self.cat = tk.StringVar(value="All"); c = ttk.Combobox(bar, textvariable=self.cat, values=["All"] + list(PM.CATEGORIES), state="readonly", style="Modern.TCombobox", width=20); c.pack(side="left", padx=(0, 6)); c.bind("<<ComboboxSelected>>", lambda e: self.fill())
        self.only = tk.BooleanVar(value=False); ttk.Checkbutton(bar, text="Installed only", variable=self.only, command=self.fill).pack(side="left", padx=(4, 0))
        wrap = page.frame(self.box); wrap.pack(fill="both", expand=True, pady=(6, 0))
        self.tree = ttk.Treeview(wrap, columns=("ver", "fits", "desc"), show="headings", selectmode="extended", style="Lab.Treeview", height=11)
        for col, t, w in (("ver", "Installed", 80), ("fits", "Fits", 40), ("desc", "Library · what it does", 460)): self.tree.heading(col, text=t); self.tree.column(col, width=w, stretch=(col == "desc"), anchor="w")
        sb = ttk.Scrollbar(wrap, command=self.tree.yview, style="Thin.Vertical.TScrollbar"); self.tree.configure(yscrollcommand=sb.set); sb.pack(side="right", fill="y"); self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.on_select())
        btns = page.frame(self.box); btns.pack(fill="x", pady=(8, 0)); self.b = {}
        for key, text, tip, fn, kind in (("install", "Install", "Install the selected libraries", lambda: self.install(False), "primary"), ("upgrade", "Upgrade", "Install the newest version of the selected libraries", lambda: self.install(True), "secondary"),
                                         ("remove", "Uninstall", "Remove the selected libraries", self.uninstall, "secondary"), ("check", "Check compatibility", "Ask pip whether the selection fits this interpreter and the libraries already installed, without installing", self.check, "secondary"),
                                         ("outdated", "Check for updates", "List installed libraries with a newer version", self.updates, "ghost"), ("refresh", "Refresh", "Read the installed libraries again", self.refresh, "ghost")):
            bt = Btn(ctx, btns, text, fn, kind, pady=4, padx=10); bt.pack(side="left", padx=(0, 5)); bt.tip(tip); self.b[key] = bt
        any_ = page.frame(self.box); any_.pack(fill="x", pady=(10, 0))
        page.lab(any_, "Any library", "muted", font=ctx.f_small).pack(side="left", padx=(0, 6))
        self.name = tk.StringVar(); ne = ttk.Entry(any_, textvariable=self.name, width=26, style="Modern.TEntry"); ne.pack(side="left", padx=(0, 6)); ne.bind("<Return>", lambda e: self.lookup())
        for text, tip, fn in (("Look up", "Show the newest version on PyPI and whether it supports this Python", self.lookup), ("Install", "Install this name (you can add a version, e.g. numpy==1.26.4)", self.install_name)):
            bt = Btn(ctx, any_, text, fn, "secondary", pady=4, padx=10); bt.pack(side="left", padx=(0, 5)); bt.tip(tip)
        req = page.frame(self.box); req.pack(fill="x", pady=(6, 0))
        for text, tip, fn in (("Install requirements.txt…", "Install every library listed in a requirements.txt file", self.install_requirements), ("Save requirements…", "Write the installed libraries (pip freeze) to a file", self.save_requirements)):
            bt = Btn(ctx, req, text, fn, "ghost", pady=4, padx=10); bt.pack(side="left", padx=(0, 5)); bt.tip(tip)
        self.log = tk.Text(self.box, height=8, bd=0, wrap="word", font=self.py.mono(), bg=P["field"], fg=P["text"], insertbackground=P["text"], padx=8, pady=6); self.log.pack(fill="x", pady=(8, 0))
        ctx.themed.append(self._paint); self.refresh()

    def _paint(self):
        try: self.log.configure(bg=self.ctx.P["field"], fg=self.ctx.P["text"])
        except tk.TclError: pass

    # ---- helpers
    def python(self): return self.py.svc.python
    def settings(self): return self.ctx.cfg
    def say(self, s): self.log.insert("end", s); self.log.see("end")

    def bg(self, work, done=None):
        """Run work() on a thread; done(result, error) runs on the Tk thread."""
        if self.busy: self.ctx.toast("Wait for the running pip command to finish"); return
        self.busy = True
        def go():
            try: r, err = work(), None
            except PM.PkgError as e: r, err = None, str(e)
            except Exception as e: r, err = None, f"{type(e).__name__}: {e}"
            def fin():
                self.busy = False
                if done: done(r, err)
            self.py.ui(fin)
        threading.Thread(target=go, daemon=True).start()

    def live(self, s): self.py.ui(lambda: self.say(s))

    def selected(self): return [i for i in self.tree.selection()]

    def pick_interpreter(self, e=None):
        p = next((p for l, p in self.interps if l == self.iv.get()), None)
        if p: self.py.use_python(p); self.refresh()

    def on_select(self):
        pass

    # ---- listing
    def refresh(self):
        py = self.python()
        def work():
            info = PM.interpreter_info(py); return info, PM.installed(py)
        def done(r, err):
            if err: self.status.configure(text=f"{err}"); self.have = {}; self.fill(); return
            info, self.have = r; self.info = info
            self.status.configure(text=f"Python {PM.version_text(info['version'])} · pip {info['pip'] or 'not found'} · {len(self.have)} libraries installed. ✓ means the library supports this Python version; “Check compatibility” asks pip about the libraries already installed.")
            self.fill()
        self.bg(work, done)

    def fill(self):
        try: self.tree.delete(*self.tree.get_children())
        except tk.TclError: return
        info = getattr(self, "info", None)
        if info is None: return
        cat = "" if self.cat.get() == "All" else self.cat.get(); q = self.q.get().strip().lower(); shown = set()
        for e in PM.CATALOG:
            if cat and e[0] != cat: continue
            if q and q not in (e[1] + " " + e[2] + " " + e[0]).lower(): continue
            ver = self.have.get(PM.norm(e[1]), "")
            if self.only.get() and not ver: continue
            fits, why = PM.entry_fits(e, info["version"]); shown.add(PM.norm(e[1]))
            self.tree.insert("", "end", iid=e[1], values=(ver or "—", OK if fits == "ok" else NO, f"{e[1]} · {e[2]}" + (f"   ({why})" if why else "")))
        if self.only.get() or q:
            for n, v in sorted(self.have.items()):
                if n in shown or cat or (q and q not in n): continue
                self.tree.insert("", "end", iid=n, values=(v, "", f"{n} · (installed)"))

    # ---- actions
    def run_install(self, specs, upgrade=False):
        py = self.python()
        def work():
            if not self.confirm_threadsafe(specs, upgrade): return None
            self.live(f"$ pip install {'--upgrade ' if upgrade else ''}{' '.join(specs)}\n")
            code, out = PM.run_pip(py, PM.install_args(specs, upgrade), self.settings(), True, on_line=self.live)
            return code
        def done(r, err):
            if err: self.say(err + "\n")
            elif r is not None: self.say("Done.\n" if r == 0 else f"pip finished with errors (code {r}).\n")
            self.refresh_after()
        self.bg(work, done)

    def confirm_threadsafe(self, specs, upgrade):
        """The yes/no box must be on the Tk thread: run the dry run here, ask there."""
        if not self.ctx.cfg.get("pip_confirm", True): return True
        r = PM.dry_run(self.python(), specs, self.settings(), upgrade); ans = {}; ev = threading.Event()
        def ask():
            if r["ok"] is False: ans["v"] = messagebox.askyesno("pip reports a problem", r["message"] + "\n\nInstall anyway?", parent=self.ctx.root)
            else: ans["v"] = messagebox.askyesno("Install", "pip will install:\n" + (", ".join(f"{n} {v}" for n, v in r["plan"][:20]) or "nothing new") + f"\n\ninto {self.python()}\n\nContinue?", parent=self.ctx.root)
            ev.set()
        self.py.ui(ask); ev.wait(300); return ans.get("v", False)

    def refresh_after(self):
        self.busy = False; self.refresh()

    def install(self, upgrade):
        sel = self.selected()
        if not sel: self.ctx.toast("Select one or more libraries first"); return
        specs = [s for s in sel if s in {e[1] for e in PM.CATALOG}] or sel; self.run_install(specs, upgrade)

    def install_name(self):
        spec = self.name.get().strip()
        if spec and not any(c in spec for c in " ;|&$`"): self.run_install([spec])
        elif spec: self.ctx.toast("A library name has no spaces or symbols (use name==1.2.3 for a version)")

    def uninstall(self):
        sel = self.selected()
        if not sel: self.ctx.toast("Select the libraries to remove"); return
        if not messagebox.askyesno("Uninstall", "Remove " + ", ".join(sel) + f" from {self.python()}?", parent=self.ctx.root): return
        py = self.python()
        def work():
            self.live(f"$ pip uninstall -y {' '.join(sel)}\n"); return PM.run_pip(py, PM.uninstall_args(sel), None, False, on_line=self.live)[0]
        self.bg(work, lambda r, err: (self.say((err or "Done.") + "\n"), self.refresh_after()))

    def check(self):
        sel = self.selected()
        if not sel: self.ctx.toast("Select the libraries to check"); return
        py = self.python()
        def work(): return PM.dry_run(py, sel, self.settings())
        def done(r, err):
            if err: self.say(err + "\n"); return
            tag = {True: "Compatible: ", False: "NOT compatible: ", None: ""}[r["ok"]]; self.say(f"{tag}{r['message']}\n")
            if r["plan"]: self.say("  would install: " + ", ".join(f"{n} {v}" for n, v in r["plan"][:25]) + "\n")
        self.bg(work, done)

    def updates(self):
        py = self.python()
        def done(r, err):
            if err: self.say(err + "\n"); return
            self.say("Everything is up to date.\n" if not r else "Newer versions: " + ", ".join(f"{n} {a} → {b}" for n, (a, b) in sorted(r.items())) + "\n")
        self.bg(lambda: PM.outdated(py, self.settings()), done)

    def lookup(self):
        name = self.name.get().strip()
        if not name: return
        info = getattr(self, "info", None)
        def work():
            d = PM.pypi_info(name); fits, why = PM.check_online(name, info["version"] if info else PM.interpreter_info(self.python())["version"]); return d, fits, why
        def done(r, err):
            if err: self.say(err + "\n"); return
            d, fits, why = r; self.say(f"{d['name']} {d['version']}: {d['summary']}\n  {OK if fits == 'ok' else NO} {why}\n")
        self.bg(work, done)

    def install_requirements(self):
        p = self.ctx.choose_file("open", "Choose a requirements.txt", [".txt"])
        if not p: return
        try: specs = PM.parse_requirements(open(p, encoding="utf-8").read())
        except OSError as e: self.say(f"{e}\n"); return
        if not specs: self.say("No libraries are listed in that file.\n"); return
        self.run_install(specs)

    def save_requirements(self):
        p = self.ctx.choose_file("save", "Save the installed libraries as", [".txt"], "requirements.txt")
        if not p: return
        py = self.python()
        def done(r, err):
            if err: self.say(err + "\n"); return
            try: open(p, "w", encoding="utf-8").write(r); self.say(f"Saved {p}\n")
            except OSError as e: self.say(f"{e}\n")
        self.bg(lambda: PM.freeze_text(py), done)
