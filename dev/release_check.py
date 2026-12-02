"""Run before every release, on any computer (no screen needed):  python dev/release_check.py
  * the version number agrees everywhere
  * IC datasheet pinouts, the Multisim engine audit (155 checks)
  * Verilog: the baked Icarus answers, the 1.5.2 language tests, the x/z tests, the four-value circuit soundness test
  * Verilog against real Icarus Verilog, when it is installed (VIBE_IVERILOG=<folder with usr/bin/iverilog> or iverilog on the PATH)
The full suite (`python dev/run_all.py`, with a display) covers the windows as well."""
import os, subprocess, sys, time
here = os.path.dirname(os.path.abspath(__file__))
STEPS = ["version_check", "ic_datasheet_check", "multisim_audit", "verilog_baked_test", "verilog_lang_test", "verilog_xz_test", "sim4_soundness", "iverilog_diff", "interchange_test", "interactions_test", "maths_test", "lab_test"]
failed = []; t0 = time.time()
for s in STEPS:
    t = time.time(); p = subprocess.run([sys.executable, os.path.join(here, s + ".py")], capture_output=True, text=True, timeout=900)
    last = (p.stdout.strip().split("\n") or [""])[-1]
    print(("ok  " if p.returncode == 0 else "FAIL"), f"{s:22} {time.time() - t:5.1f}s  {last[:100]}")
    if p.returncode: failed.append(s); print(p.stdout[-1500:], p.stderr[-800:])
print(f"release_check: {len(STEPS) - len(failed)} of {len(STEPS)} steps passed in {time.time() - t0:.0f}s" + (f"; failed: {', '.join(failed)}" if failed else ""))
sys.exit(1 if failed else 0)
