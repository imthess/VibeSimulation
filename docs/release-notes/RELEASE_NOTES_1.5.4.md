# VibeSimulation 1.5.4

**Tooling and checks.**
- **Open in GTKWave**: when `gtkwave` (or `surfer`) is installed, the Waveform tab shows an **Open in GTKWave** button that writes the run as a VCD file and starts the viewer on it. Nothing is bundled; without a viewer there is no button. `VIBE_GTKWAVE=<path>` names a viewer that is not on the PATH.
- **More Icarus comparison cases**: 120 programs (state machines, counters with and without reset, register files, instances with parameters, generate chains, signed arithmetic, tasks with delays, formatting, events ...). `dev/bake_icarus.py` saves Icarus's answers to `dev/verilog_baked.json` and `dev/verilog_baked_test.py` replays them, so the comparison runs without Icarus. 118 of them print what Icarus prints; one (`assign #delay`) differs by design (a warning says the delay is ignored) and one is rejected by Icarus itself.
- **Release checks**: `python dev/release_check.py` (no screen needed) runs the version check (pyproject, `__version__`, README, CHANGELOG, release notes), the IC datasheet check, the Multisim audit, the baked Icarus answers, the language and x/z tests, the four-value soundness test and, when Icarus is installed, the live comparison. `dev/version_check.py` is also part of the full suite.
- **Fixes found by the new cases**: a `wire` that reads a memory written by the testbench (`wire [7:0] rd = mem[ra];`) works; `%8b`, `%-8b`, `%8h` keep the leading zeros like Icarus.

