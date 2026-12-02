"""Writes dev/verilog_baked.json: every iverilog_diff.py case together with what real Icarus Verilog prints for it, for the cases where the app
prints the same.  verilog_baked_test.py replays that file, so the whole comparison runs on a computer without Icarus.
Needs Icarus (see iverilog_diff.py).      python dev/bake_icarus.py"""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import iverilog_diff as D
from vibesimulation.workspaces.verilog.core.tb import run_testbench

found = D.find()
if found is None: print("Icarus Verilog was not found: nothing written"); sys.exit(1)
out = {}
for name, src in D.CASES.items():
    want, err = D.icarus(src, *found)
    if want is None: continue
    r = run_testbench(src, top="tb"); got = [l for l in r.lines if l.strip()]
    if r.error is None and got == want: out[name] = [src, want]
with open(os.path.join(os.path.dirname(__file__), "verilog_baked.json"), "w") as f: json.dump(out, f, indent=0)
print(f"{len(out)} cases written")
