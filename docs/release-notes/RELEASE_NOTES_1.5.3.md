# VibeSimulation 1.5.3

**Verilog (VLSI) testbenches - four-value logic (0, 1, x, z).** 99 of 100 comparison programs print exactly what Icarus Verilog 12 prints (`dev/iverilog_diff.py`); `dev/verilog_xz_test.py` has the Icarus answers baked in.
- **Variables start as x**: `reg`, `integer`, `time`, memory words and the flip-flops of the circuit under test are x until something writes them (so a counter without a reset stays x, as in real Verilog). Undriven wires are z. **Simulation settings > "Variables and flip-flops start as x"** turns this off (they start at 0); explicit `x` / `z` values still work.
- **x/z in expressions**: bitwise operators work bit by bit (`0 & x = 0`, `1 | x = 1`), arithmetic, relational operators and variable shift amounts give all x, `==` / `!=` give x only when no known bit already decides, `===` / `!==` compare x and z exactly, `&&` `||` `!`, reductions, `?:` with an unknown condition keeps the bits both branches agree on, `if` / `while` treat x as false, `$isunknown`.
- **`case`, `casez`, `casex`** match bit for bit (casez ignores z / `?`, casex ignores x and z).
- **Output**: `%b` shows `0 1 x z`; `%h` `%o` show `x z X Z`; `%d` shows `x z X Z`.
- **x/z where Verilog gives them**: division and modulo by zero, a select outside a vector, an unknown index, an unwritten or out-of-range memory word, `posedge` / `negedge` on 0->x, x->1, 1->x, x->0.
- **Tri-state and multi-driver nets** of a testbench (`assign bus = en ? d : 4'bz;`, two `assign`s to one wire) are resolved bit by bit: z gives way, equal values stay, different values give x.
- **The circuit under test with unknown inputs** (`dev/sim4_soundness.py`, about 25,000 output bits checked against the two-value engine): gates work bit by bit, multiplexers / selectors / splitters / combiners pass the bits through, everything else gives x if an input bit is unknown. A flip-flop or register is unknown until a clock edge (or a clear) loads a known value. This is how a gate-level simulator behaves: an `if` built as a multiplexer with an unknown select gives x where a behavioural simulator takes the else branch.
- **Waveform and VCD** show unknown values (a red band in the Waveform tab; `x` / `z` characters in the VCD file, read back by the same writer's parser).
- Limits: tri-state / multi-driver nets *inside* a module under test are still OR-ed together (a bus nobody drives reads 0), `wand` / `wor` are not resolved, functions that get an x argument return all x, `real` values have no x, `assign #delay` still ignores the delay (with a warning).

