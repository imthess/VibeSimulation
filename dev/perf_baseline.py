"""Performance baseline: startup time, memory (RSS) after start and after visiting every page, thread count, and growth over repeated use (leak check).
    xvfb-run -a python dev/perf_baseline.py [out.json]
Prints a table and writes the numbers as JSON so a later run can be compared. Needs psutil."""
import gc, json, os, sys, threading, time, tracemalloc
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import psutil

proc = psutil.Process(); mb = lambda: proc.memory_info().rss / 1048576
R = {}; t0 = time.time(); R["rss_python_mb"] = round(mb(), 1)
import tkinter as tk
from vibesimulation.ui.window.main_window import MainWindow
root = tk.Tk(); root.geometry("1400x850"); sh = MainWindow(root)
def settle(n=3):
    for _ in range(n): root.update_idletasks(); root.update()
settle(); R["startup_s"] = round(time.time() - t0, 2); R["rss_after_start_mb"] = round(mb(), 1); R["threads_after_start"] = threading.active_count()
R["pages"] = {}
for key in list(sh.pages):
    before = mb(); t = time.time(); sh.show(key); settle(); R["pages"][key] = {"s": round(time.time() - t, 2), "rss_mb": round(mb(), 1), "delta_mb": round(mb() - before, 1)}
R["rss_all_pages_mb"] = round(mb(), 1)
# repeated use: cycle pages and open every maths topic several times
from vibesimulation.workspaces.maths.topics import TOPICS
hub = sh.pages["maths"]; mp = hub.topics; gc.collect(); tracemalloc.start(); base = mb(); cur0 = tracemalloc.get_traced_memory()[0]; series = []
t = time.time()
for rnd in range(6):
    for key in ("home", "logisim", "multisim", "vlsi", "systemverilog", "maths", "settings"): sh.show(key); settle(1)
    sh.show("maths")
    for tp in TOPICS:
        if tp.view == "lab": continue
        mp.open(tp.key); settle(1)
    hub.select("python"); settle(1); hub.select("maths"); settle(1)
    gc.collect(); series.append(round(mb() - base, 1))
R["cycle_s"] = round(time.time() - t, 1); R["rss_growth_per_round_mb"] = series; R["traced_growth_kb"] = round((tracemalloc.get_traced_memory()[0] - cur0) / 1024)
snap = tracemalloc.take_snapshot().statistics("lineno")[:8]; R["top_allocations"] = [f"{s.size // 1024} KB {s.traceback[0].filename.split('src/')[-1]}:{s.traceback[0].lineno}" for s in snap]
tracemalloc.stop()
# the Lab and the Python engine
lab = hub.lab; before = mb()
for _ in range(20): lab.cmd_var.set("A = rand(200); B = A*A; s = sum(B(:));"); lab.run_command(); settle(2); time.sleep(0.05)
settle(5); gc.collect(); R["lab_20_runs_delta_mb"] = round(mb() - before, 1)
R["threads_end"] = threading.active_count(); R["children"] = len(proc.children(recursive=True)); R["rss_end_mb"] = round(mb(), 1)
R["tk_after_jobs"] = len(root.tk.call("after", "info")) if True else 0
print(json.dumps(R, indent=1))
if len(sys.argv) > 1: open(sys.argv[1], "w").write(json.dumps(R, indent=1))
os._exit(0)
