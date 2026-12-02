"""Replays dev/verilog_baked.json (made by bake_icarus.py): every case must still print exactly what Icarus Verilog printed. Needs no Icarus."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.verilog.core.tb import run_testbench

cases = json.load(open(os.path.join(os.path.dirname(__file__), "verilog_baked.json")))
bad = 0
for name, (src, want) in cases.items():
    r = run_testbench(src, top="tb"); got = [l for l in r.lines if l.strip()]
    if r.error is not None or got != want: bad += 1; print("FAIL", name, r.error or "", "\n  want", want, "\n  got ", got)
print(f"verilog_baked_test: {len(cases) - bad} of {len(cases)} cases print what Icarus printed")
sys.exit(1 if bad or len(cases) < 100 else 0)
