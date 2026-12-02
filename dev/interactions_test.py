"""The interaction recorder (no window): off by default, kinds, limits, privacy of the csv."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.common.interactions import Recorder, KINDS
ok = True
def chk(n, c):
    global ok; print(("ok  " if c else "FAIL"), n); ok = ok and bool(c)
r = Recorder()
chk("off by default: nothing is recorded", r.record("click", "x") is None and not r.all() and not r.on)
r.configure({"rec_on": True}); chk("on: records", r.record("click", "clicked button “A”", "logisim") is not None and len(r.all()) == 1)
r.configure({"rec_on": True, "rec_click": False}); chk("a kind can be switched off", r.record("click", "y") is None and r.record("key", "pressed Ctrl+S") is not None)
chk("every kind is on unless switched off", {k for k, _ in KINDS} == set(Recorder().kinds))
r.configure({"rec_on": True, "rec_keep": 500}); [r.record("page", f"p{i}") for i in range(700)]; chk("keeps only the newest N", len(r.all()) == 500 and r.all()[-1].what == "p699")
r.configure({"rec_on": True, "rec_keep": 7}); chk("an unknown size falls back to 2000", r._items.maxlen == 2000)
r.configure({"rec_on": False}); chk("off again: stops recording, keeps what was recorded", r.record("page", "z") is None and len(r.all()) > 0)
r.clear(); chk("clear", not r.all())
r.configure({"rec_on": True}); r.record("file", 'chose the file a,"b".v', "vlsi"); t = r.csv().splitlines()
chk("csv has a header and quotes properly", t[0] == "time,kind,where,what" and '"chose the file a,""b"".v"' in t[1])
chk("text is cut at 200 characters", len(r.record("click", "x" * 500).what) == 200)
print("ALL OK" if ok else "FAILURES"); sys.exit(0 if ok else 1)
