"""A small code editor on a Tk Text: line numbers, a breakpoint gutter, syntax colours (Lab or Python), auto-indent, comment toggle,
autocomplete (Ctrl+Space or after a dot), current-line and error markers."""
import keyword
import re
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

LAB_KW = "if elseif else end for while function return break continue switch case otherwise try catch global persistent".split()
PY_KW = keyword.kwlist
PY_BUILTINS = [n for n in dir(__builtins__ if isinstance(__builtins__, dict) is False else __import__("builtins")) if not n.startswith("_")]


def rx_lab():
    return re.compile(r"(?P<comment>%[^\n]*)|(?P<string>\"[^\"\n]*\"|(?<![\w\)\]\}'.])'[^'\n]*')|(?P<kw>\b(?:" + "|".join(LAB_KW) + r")\b)|(?P<number>\b\d+\.?\d*(?:[eE][+-]?\d+)?[ij]?\b)|(?P<func>\b[A-Za-z_]\w*(?=\())")


def rx_py():
    return re.compile(r"(?P<comment>#[^\n]*)|(?P<string>[rbfRBF]{0,2}(?:\"\"\"[\s\S]*?\"\"\"|'''[\s\S]*?'''|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'))|(?P<deco>^[ \t]*@[\w.]+)|(?P<kw>\b(?:%s)\b)|(?P<number>\b\d+\.?\d*(?:[eE][+-]?\d+)?j?\b)|(?P<defn>(?<=def )\w+|(?<=class )\w+)|(?P<builtin>\b(?:%s)\b(?=\())" % ("|".join(PY_KW), "|".join(PY_BUILTINS)), re.M)


class CodeEditor(tk.Frame):
    def __init__(self, ctx, master, language="lab", completer=None, on_change=None):
        super().__init__(master, bd=0); self.ctx, self.language, self.completer, self.on_change = ctx, language, completer, on_change
        self.rx = rx_lab() if language == "lab" else rx_py(); self.breakpoints, self.marker_line, self.error_lines, self._job, self.pop = set(), None, {}, None, None
        self.mono = tkfont.nametofont("TkFixedFont").copy(); self.mono.configure(size=max(10, int(ctx.f_body.cget("size")) if hasattr(ctx.f_body, "cget") else 11))
        self.gutter = tk.Canvas(self, width=48, bd=0, highlightthickness=0); self.gutter.pack(side="left", fill="y")
        self.text = tk.Text(self, wrap="none", undo=True, maxundo=-1, bd=0, highlightthickness=0, padx=6, pady=4, font=self.mono, tabs=(self.mono.measure("    "),), exportselection=False)
        self.sb = ttk.Scrollbar(self, command=self._yview, style="Thin.Vertical.TScrollbar"); self.hs = None
        self.text.configure(yscrollcommand=self._yset); self.sb.pack(side="right", fill="y"); self.text.pack(side="left", fill="both", expand=True)
        t = self.text
        t.bind("<<Modified>>", self._modified); t.bind("<Return>", self._return); t.bind("<Tab>", self._tab); t.bind("<Shift-Tab>", self._untab); t.bind("<ISO_Left_Tab>", self._untab)
        t.bind("<Control-slash>", self._toggle_comment); t.bind("<Control-space>", lambda e: self.complete(True) or "break"); t.bind("<KeyRelease>", self._keyrelease)
        t.bind("<Escape>", lambda e: self.close_pop()); t.bind("<FocusOut>", lambda e: self.after(150, self.close_pop)); t.bind("<Control-a>", lambda e: (t.tag_add("sel", "1.0", "end-1c"), "break")[1])
        t.bind("<Up>", self._nav("up")); t.bind("<Down>", self._nav("down")); t.bind("<Configure>", lambda e: self.number())
        self.gutter.bind("<Button-1>", self._gutter_click); t.bind("<MouseWheel>", lambda e: self.after_idle(self.number)); t.bind("<Button-4>", lambda e: self.after_idle(self.number)); t.bind("<Button-5>", lambda e: self.after_idle(self.number))
        self.prefix = "lab_" if language == "lab" else "py_"; self.tab_width = 4; self.autoindent = True; self.show_numbers = True
        ctx.themed.append(self.paint); self.paint(); self.apply()

    def apply(self):
        """Read this editor's settings (Settings > Mathematics / Python): text size, indent width, line numbers, wrapping, auto-indent."""
        c = self.ctx.cfg; p = self.prefix
        try: size = int(c.get(p + "font", 0) or 0)
        except (TypeError, ValueError): size = 0
        auto = max(10, int(self.ctx.f_body.cget("size")) if hasattr(self.ctx.f_body, "cget") else 11)
        self.mono.configure(size=size if 6 <= size <= 40 else auto)
        try: self.tab_width = max(1, min(8, int(c.get(p + "tab", 4))))
        except (TypeError, ValueError): self.tab_width = 4
        self.text.configure(tabs=(self.mono.measure(" " * self.tab_width),), wrap="word" if c.get(p + "wrap", False) else "none")
        self.autoindent = bool(c.get(p + "autoindent", True)); self.show_numbers = bool(c.get(p + "numbers", True))
        self.gutter.configure(width=48 if self.show_numbers or self.language == "lab" else 14); self.number()

    # ---- text access
    def get(self): return self.text.get("1.0", "end-1c")
    def set(self, s):
        self.text.delete("1.0", "end"); self.text.insert("1.0", s); self.text.edit_reset(); self.text.edit_modified(False); self.highlight(); self.number()
    def insert(self, s): self.text.insert("insert", s)
    def goto(self, line): self.text.mark_set("insert", f"{int(line)}.0"); self.text.see(f"{int(line)}.0"); self.number()

    # ---- looks
    def paint(self):
        P = self.ctx.P; t = self.text; dark = P["bg"] < "#808080" if isinstance(P.get("bg"), str) else False
        t.configure(bg=P["field"], fg=P["text"], insertbackground=P["text"], selectbackground=P["sel"], selectforeground=P["text"]); self.gutter.configure(bg=P["card"]); self.configure(bg=P["card"])
        pal = {"comment": "#6a9955" if dark else "#5a8a3a", "string": "#ce9178" if dark else "#b5472f", "kw": "#c586c0" if dark else "#8e3aa6", "number": "#b5cea8" if dark else "#1f7a4d",
               "func": "#dcdcaa" if dark else "#7a5c00", "deco": "#dcdcaa" if dark else "#7a5c00", "builtin": "#4ec9b0" if dark else "#0a7a8a", "defn": "#4fc1ff" if dark else "#0b5cad"}
        for k, c in pal.items(): t.tag_configure(k, foreground=c)
        t.tag_configure("curline", background="#5a4a00" if dark else "#fff3b0"); t.tag_configure("errline", background="#5a1d1d" if dark else "#ffd9d9"); t.tag_raise("sel")
        self.number()

    def number(self):
        g = self.gutter; g.delete("all"); P = self.ctx.P; t = self.text; i = t.index("@0,0")
        while True:
            d = t.dlineinfo(i)
            if d is None: break
            ln = int(i.split(".")[0]); y = d[1] + d[3] // 2
            if ln in self.breakpoints: g.create_oval(6, y - 5, 16, y + 5, fill="#d64545", outline="")
            if ln == self.marker_line: g.create_polygon(30, y - 6, 42, y, 30, y + 6, fill="#e5a000", outline="")
            if ln in self.error_lines: g.create_text(4, y, text="!", fill="#d64545", anchor="w", font=self.mono)
            if self.show_numbers: g.create_text(44, y, text=str(ln), anchor="e", fill=P["muted"], font=self.mono)
            n = t.index(f"{i}+1line")
            if n == i: break
            i = n

    def _yview(self, *a): self.text.yview(*a); self.number()
    def _yset(self, a, b): self.sb.set(a, b); self.number()

    def _gutter_click(self, e):
        i = self.text.index(f"@0,{e.y}"); ln = int(i.split(".")[0])
        if ln in self.breakpoints: self.breakpoints.discard(ln)
        else: self.breakpoints.add(ln)
        self.number(); cb = getattr(self, "on_breakpoints", None)
        if cb: cb(set(self.breakpoints))

    def show_marker(self, line):
        t = self.text; t.tag_remove("curline", "1.0", "end"); self.marker_line = line
        if line: t.tag_add("curline", f"{line}.0", f"{line}.0 lineend+1c"); t.see(f"{line}.0")
        self.number()

    def mark_errors(self, lines):
        self.error_lines = dict(lines); t = self.text; t.tag_remove("errline", "1.0", "end")
        for ln in self.error_lines: t.tag_add("errline", f"{ln}.0", f"{ln}.0 lineend+1c")
        self.number()

    # ---- colouring
    def _modified(self, e=None):
        if not self.text.edit_modified(): return
        self.text.edit_modified(False)
        if self._job: self.after_cancel(self._job)
        self._job = self.after(120, self._changed)

    def _changed(self):
        self._job = None; self.highlight(); self.number()
        if self.on_change: self.on_change()

    def highlight(self):
        t = self.text; src = t.get("1.0", "end-1c")
        for k in ("comment", "string", "kw", "number", "func", "deco", "builtin", "defn"): t.tag_remove(k, "1.0", "end")
        for m in self.rx.finditer(src):
            k = m.lastgroup; a, b = m.span()
            if k: t.tag_add(k, f"1.0+{a}c", f"1.0+{b}c")

    # ---- editing helpers
    def _return(self, e):
        t = self.text; line = t.get("insert linestart", "insert"); ind = re.match(r"[ \t]*", line).group(0); more = ""
        s = line.strip()
        if self.language == "python" and s.endswith(":"): more = " " * self.tab_width
        elif self.language == "lab" and re.match(r"(if|for|while|switch|try|function|else|elseif|case|otherwise|catch)\b", s) and not re.search(r"\bend\s*;?$", s): more = " " * self.tab_width
        if not self.autoindent: ind = more = ""
        t.insert("insert", "\n" + ind + more); t.see("insert"); self.close_pop(); return "break"

    def _tab(self, e):
        t = self.text
        if self.pop: self.accept(); return "break"
        try: a, b = t.index("sel.first linestart"), t.index("sel.last")
        except tk.TclError: t.insert("insert", " " * self.tab_width); return "break"
        for ln in range(int(a.split(".")[0]), int(b.split(".")[0]) + 1): t.insert(f"{ln}.0", " " * self.tab_width)
        return "break"

    def _untab(self, e):
        t = self.text
        try: a, b = int(t.index("sel.first").split(".")[0]), int(t.index("sel.last").split(".")[0])
        except tk.TclError: a = b = int(t.index("insert").split(".")[0])
        for ln in range(a, b + 1):
            s = t.get(f"{ln}.0", f"{ln}.{self.tab_width}"); k = len(s) - len(s.lstrip(" "))
            if k: t.delete(f"{ln}.0", f"{ln}.{min(k, self.tab_width)}")
        return "break"

    def _toggle_comment(self, e=None):
        t = self.text; mark = "%" if self.language == "lab" else "#"
        try: a, b = int(t.index("sel.first").split(".")[0]), int(t.index("sel.last").split(".")[0])
        except tk.TclError: a = b = int(t.index("insert").split(".")[0])
        lines = [t.get(f"{ln}.0", f"{ln}.end") for ln in range(a, b + 1)]; all_c = all(l.lstrip().startswith(mark) or not l.strip() for l in lines)
        for ln, l in zip(range(a, b + 1), lines):
            if not l.strip(): continue
            if all_c: i = l.index(mark); n = 2 if l[i:i + 2] == mark + " " else 1; t.delete(f"{ln}.{i}", f"{ln}.{i + n}")
            else: ind = len(l) - len(l.lstrip()); t.insert(f"{ln}.{ind}", mark + " ")
        return "break"

    # ---- autocomplete
    def _word_before(self):
        line = self.text.get("insert linestart", "insert"); m = re.search(r"([A-Za-z_][\w]*(?:\.[\w]*)*|[A-Za-z_][\w]*\.)$", line); return m.group(1) if m else ""

    def _keyrelease(self, e):
        if e.keysym in ("Up", "Down", "Return", "Tab", "Escape", "Shift_L", "Shift_R", "Control_L", "Control_R", "Left", "Right"): return
        if e.keysym == "period" and self.language == "python": self.complete(True)
        elif self.pop: self.complete(False)

    def complete(self, force):
        if not self.completer: return
        w = self._word_before()
        if not w and not force: self.close_pop(); return
        items = self.completer(w, self.get()) or []
        if not items: self.close_pop(); return
        self.show_pop(w, items[:60])

    def show_pop(self, prefix, items):
        t = self.text; bbox = t.bbox("insert")
        if not bbox: return
        if not self.pop:
            self.pop = tk.Toplevel(self); self.pop.wm_overrideredirect(True); self.lb = tk.Listbox(self.pop, height=8, width=34, exportselection=False, font=self.mono, bd=1, activestyle="none"); self.lb.pack()
            self.lb.bind("<Double-Button-1>", lambda e: self.accept())
        P = self.ctx.P; self.lb.configure(bg=P["field"], fg=P["text"], selectbackground=P["accent"], selectforeground=P["accent_fg"])
        self.items = items; self.prefix = prefix; self.lb.delete(0, "end")
        for it in items: self.lb.insert("end", it)
        self.lb.configure(height=min(8, len(items))); self.lb.selection_set(0)
        x, y = t.winfo_rootx() + bbox[0], t.winfo_rooty() + bbox[1] + bbox[3]; self.pop.wm_geometry(f"+{x}+{y}")

    def _nav(self, d):
        def go(e):
            if not self.pop: return None
            cur = self.lb.curselection(); k = cur[0] if cur else 0; k = max(0, min(len(self.items) - 1, k + (1 if d == "down" else -1)))
            self.lb.selection_clear(0, "end"); self.lb.selection_set(k); self.lb.see(k); return "break"
        return go

    def accept(self):
        if not self.pop: return
        cur = self.lb.curselection(); item = self.items[cur[0] if cur else 0]; last = self.prefix.split(".")[-1]
        t = self.text
        if last: t.delete(f"insert-{len(last)}c", "insert")
        t.insert("insert", item); self.close_pop()

    def close_pop(self):
        if self.pop:
            try: self.pop.destroy()
            except tk.TclError: pass
            self.pop = None
