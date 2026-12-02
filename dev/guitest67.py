"""1.5.7: the file dialog's side rail is laid out like Windows Explorer."""
import os, sys, time, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tkinter as tk
from pathlib import Path
from vibesimulation.ui.window.main_window import MainWindow
from vibesimulation.ui.navigation import file_browser as FB
ok = True
def chk(n, c):
    global ok; print(("ok  " if c else "FAIL"), n); ok = ok and bool(c)
home = tempfile.mkdtemp()
for d in ("Desktop", "Downloads", "Documents", "Pictures", "Music", "Videos", "Visa"): os.makedirs(os.path.join(home, d))
os.environ["HOME"] = home; os.environ["USERPROFILE"] = home
Path.home = classmethod(lambda cls: Path(home))
root = tk.Tk(); root.geometry("1300x820"); w = MainWindow(root); w.ctx.cfg.clear(); w.ctx.cfg["starred"] = [os.path.join(home, "Visa")]
def pump(n=6):
    for _ in range(n): root.update(); time.sleep(0.02)
d = FB.FileDialog(w.ctx, "open", "Open", [".v"], home); pump()
labels = [l.cget("text").strip() for l, loc in d.side_items]
txt = [t.split("  ", 1)[-1].strip() for t in labels]
chk("rail order: Home, Gallery, Desktop, Downloads, Documents, Pictures, Music, Videos", txt[:8] == ["Home", "Gallery", "Desktop", "Downloads", "Documents", "Pictures", "Music", "Videos"])
chk("a starred folder is pinned under them", "Visa" in txt[8:9])
chk("This PC, then Network, then the extras", "This PC" in txt or "Computer" in txt)
i_pc = next(i for i, t in enumerate(txt) if t in ("This PC", "Computer")); i_net = txt.index("Network")
chk("Network comes after the drives", i_net > i_pc and txt[i_net + 1:i_net + 3] == ["Recent", "Starred"])
# clicking This PC lists the drives with free space
pc = next(l for l, loc in d.side_items if loc == ("pc",)); pc.event_generate("<Button-1>"); pump()
chk("This PC lists the drives", d.loc == ("pc",) and len(d.entries) >= 1 and all(e.where for e in d.entries))
# Gallery opens Pictures in icon view
g = next(l for l, loc in d.side_items if loc == ("gallery",)); g.event_generate("<Button-1>"); pump()
chk("Gallery opens Pictures in icon view", d.loc == ("dir", Path(home) / "Pictures") and d.view.get() == "grid")
# a folder in the rail opens
dl = next(l for l, loc in d.side_items if loc == ("dir", Path(home) / "Downloads")); dl.event_generate("<Button-1>"); pump()
chk("Downloads opens", d.loc == ("dir", Path(home) / "Downloads"))
chk("the path bar names it", "Downloads" in [w_.cget("text") for w_ in d.bar.winfo_children() if isinstance(w_, tk.Label)])
d.destroy()
print("ALL OK" if ok else "FAILURES"); sys.exit(0 if ok else 1)
