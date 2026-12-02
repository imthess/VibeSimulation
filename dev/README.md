# dev/

Tests and comparison scripts (see ../CONTRIBUTING.md for what each needs).

`logisim.jar` is **not** in the repository. The few scripts that compare against real Logisim (`geotest.py`, `semtest.py`, `randtest.py`, `gen_defaults.py`, and the Java helpers in `jsrc/`) need Logisim 2.7.1 saved here as `dev/logisim.jar`, plus a Java runtime.

`docshots.py` regenerates the screenshots in `docs/images` (needs a display, e.g. `xvfb-run -a -s "-screen 0 1500x950x24" python3 dev/docshots.py`).

## What is in here

- `*test*.py`, `guitest<N>.py`, `*_test.py`: tests. `run_all.py` runs them all (see its header); `release_check.py` runs the release routine; `version_check.py` checks that the version number agrees in six places.
- `perf_baseline.py`, `perf.py`, `perftest.py`: speed and memory measurements (`perf_baseline.py` writes a JSON you can compare before and after a change).
- `geo.py` (used by `geotest.py` and `impseqtest.py`), `bigshot.py`, `docshots.py`, `bake_icarus.py`, `gen_defaults.py`: helper tools, not tests. Most need Logisim, Icarus or a display.
- `finetune/`: scripts for training a model on the app's circuits. `jsrc/`: Java helpers for Logisim comparisons.
- The `.circ` files some tests write here (`gt.circ`, `h.circ`, `rt.circ`) are scratch files and are ignored by git.
- Multisim tests: `ngparts_test.py` (every part type against ngspice, skipped without ngspice), `multisim_screens_test.py` (13 circuits from NI Multisim screenshots, data in `multisim_screens/`), `multisim_fuzz_test.py` (junk input, size limits, round trips), `cmos_logic_test.py` (CMOS gates and latch).
