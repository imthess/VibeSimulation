# VibeSimulation 1.5.2

**Verilog (VLSI) testbenches - language gaps closed.** Every new feature below prints exactly what Icarus Verilog 12 prints (`dev/iverilog_diff.py`; `dev/verilog_lang_test.py` has the Icarus answers baked in).
- **`fork ... join`, `join_any`, `join_none`**, also nested; `disable fork` is refused with a message.
- **Named events**: `event e;`, `-> e;`, `@(e)`. Events do not appear in the waveform.
- **`real` / `realtime`** variables and literals (`3.5`, `1e-3`), arithmetic, comparisons, `$itor`, `$rtoi`, `$realtobits`, `$bitstoreal`, `$sqrt`, `$pow`, `$exp`, `$ln`, `$log10`, `$sin`..`$tanh`, `$atan2`, `$floor`, `$ceil`, `$hypot`, `$realtime`, and `%f %e %g` output. A real used as an integer is rounded the Verilog way. Reals are testbench-only (a circuit with a real is refused).
- **`+=  -=  *=  /=  %=  &=  |=  ^=  <<=  >>=  <<<=  >>>=`, `++`, `--`** as statements and in `for` loops.
- **Recursive functions and tasks** in testbenches (they always behave like `automatic` ones: every call has its own variables). Still refused inside a circuit, where recursion cannot be built.
- **Text strings as values**: `reg [23:0] s; s = "abc";`, compares, `case` on strings, concatenation, `%s`.

