"""Focus lookups survive widgets that Tk creates itself (Combobox drop-down "popdown", the system folder chooser "__tk_choosedir"):
plain focus_get() raises KeyError for them (seen in an activity report), the program's focus_widget() / app_has_focus() must not."""
import sys, os, tkinter as tk
from tkinter import ttk
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.ui.focus import focus_widget, app_has_focus
fails = []
def check(ok, what):
    print("ok  " if ok else "FAIL", what)
    if not ok: fails.append(what)
root = tk.Tk(); root.geometry("300x200+10+10"); cb = ttk.Combobox(root, values=["a", "b"]); cb.pack(); root.update()
root.tk.call("toplevel", ".__tk_choosedir"); root.update(); root.tk.call("focus", "-force", ".__tk_choosedir"); root.update()
raised = False
try: root.focus_get()
except KeyError: raised = True
check(raised, "plain focus_get() raises KeyError for a Tk-made window (the bug as reported)")
check(focus_widget(root) is None, "focus_widget() returns None instead")
check(app_has_focus(root) is True, "app_has_focus() is True while a Tk-made window has the focus")
root.tk.call("focus", "-force", str(cb)); root.update()
check(focus_widget(root) is cb, "focus_widget() still finds a normal widget")
root.destroy()
print("guitest73:", "ALL OK" if not fails else f"{len(fails)} failed"); sys.exit(1 if fails else 0)
