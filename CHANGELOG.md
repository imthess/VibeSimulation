# Changelog

Version numbers: **every release that adds a feature raises the third digit** (1.5.0, 1.5.1, 1.5.2 ...); fixing a problem does not change it. The second digit stays until a new minor version (1.6.0) is announced.

## 1.6.5

**Safer and lighter, a Mathematics tab sorted into six areas with auto-detection, a Python library manager, full settings, and optional automatic activity reports.**

- **Fixes after the first CI run.** The `tests` workflow failed only because `security_test` expected more than three installed libraries, and a clean CI environment has just pip, pillow and this project; it now checks for pip and pillow. The packaged app (`packaging/build.py`) crashed at start-up with `No module named 'PIL._tkinter_finder'` (Pillow loads it by name, so PyInstaller did not include it); it is now a hidden import, and the built app was started to confirm it runs. The Windows app build failed with “The filename or extension is too long” because the build script passed one `--hidden-import` option per module (525 of them) and the command line passed Windows' 32,767-character limit; the module list now goes through a PyInstaller hook file instead, and the Linux build was checked to contain all 525 modules.
- **Memory safety (the "uses all my RAM" problem).** I measured the app first (about 120-200 MB in normal use, no leak found). The real ways to exhaust 8 GB were a huge Lab array (`zeros(1e5,1e5)`, `repmat`, `linspace`...) and runaway user Python code. Lab arrays are now limited to 20 million elements (Settings > Mathematics) and fail with a clear "Out of memory" message; the Python engine can be given a memory cap (Linux), a run-time limit, and its output is capped so a print loop cannot flood the window. Nothing else was removed or restructured.
- **Security.** The engine's token is no longer passed on the command line and is compared in constant time; XML files (Logisim imports, file browser) go through a size and entity-bomb guard (`common/safexml.py`); MD5 uses are marked non-security. Bandit was re-run on the changes.
- **Mathematics tab in six areas** (Linear Algebra; Multivariable Calculus and Optimization; Probability and Information Theory; Classical Machine Learning; Deep Learning Architectures; Generative AI, Multimodal Models and Post-Training), each with its sub-topics. Six new machine-learning topics and 16 Lab starter scripts fill the new leaves; the older topics are kept under "Foundations".
- **Auto-detection.** Type or paste a problem ("derivative of x^3 - 3x", "2 1 5; 1 -1 1", "k-means clustering") and the tab works out what kind of maths it is, opens the right topic, Lab script or Python code with the numbers filled in, and tells you why. It can open directly or only suggest, and the Calculator shows a "Looks like..." hint as you type.
- **Settings for Mathematics and Python** (49 new settings): plotting detail, grid, line thickness, angle unit, digits, Lab limits and number format, editor font/indent/line numbers/wrapping, linting, completion, run timeout, clear-before-run, working folder, environment variables, memory cap, history length, how converted code is inserted (banner, standard-library only, switch tab).
- **Python libraries (like VS Code).** Settings > Python Libraries lists a catalogue by category, shows what is installed, and installs, upgrades or removes libraries with pip. "Check compatibility" runs `pip install --dry-run` first and each entry shows whether it fits your Python version. Backend in `workspaces/pybridge/pkgmanager.py`, panel in `libpanel.py`.
- **Automatic activity reports (OFF by default).** Settings > Activity: save the report to a folder you choose when you quit or at an interval, as Markdown or text, keeping the newest N files; "Save now" writes one immediately. Nothing is written unless you turn it on and pick a folder.
- **Second review round (fixes).** (1) The XML guard looked for a DOCTYPE only in the first 200 000 characters, so padding the file with comments got past it; it now searches the whole file, in any spelling, and UTF-16 files too. (2) A library name starting with `-` (for example `--index-url=...`) could have been read by pip as an option; names are now refused if they look like options and pip gets `--` before them. (3) A pip that hangs without printing is now stopped after its time limit. (4) Two lines used Python 3.12-only f-string syntax although the app supports Python 3.9+; rewritten (the app now parses on 3.11, 3.12 and 3.13; 3.9 and 3.10 were not available to test). (5) Release notes moved to `docs/release-notes/`; scratch `.circ` files removed from `dev/`.
- **Third review round (fixes).** (1) The "Auto" memory limit of the Python engine used an address-space cap, which libraries like PyTorch can exceed while using little real memory; "Auto" now watches the engine's real memory (Linux) and stops it with a message when it passes half of the computer's memory, and only a number you type becomes a hard limit. (2) A script folder that no longer exists no longer stops the engine from starting. (3) The engine's environment setting can no longer overwrite its security token. (4) Arrays or lists over 5 million numbers are refused with a clear message instead of being turned into gigabytes of JSON. (5) A timed-out request no longer leaves its waiter behind. (6) Bandit and pip-audit re-run: no high-severity findings, no known vulnerabilities in Pillow; the remaining medium notes are the Python engine running your code (by design) and fixed https addresses.
- **Clean-up round.** Removed dead code that only looked alive: about 40 conditions that could never be true or false (`... and False`, `... if False else ...`, `... or True`) were replaced by the branch that always ran, so behaviour is unchanged; 106 unused imports and 28 never-called helper functions were removed (checked by name across the whole source, tests and manual; calls by name from a string, such as the drag handlers, were kept). The shared JSON code box moved from the Logisim folder to `ui/views/json_box.py` because Multisim uses it too. Five old one-off scratch scripts in `dev/` (`geo1.py`, `geo2.py`, `geo3.py`, `rend.py`, `s.circ`) were deleted. Imports that register things when loaded (the SystemVerilog feature list, the Multisim parts, the Lab functions) were kept even though they look unused; removing the SystemVerilog one broke the tests until it was put back. Not touched: about 30 unused local variables and the re-export imports in `__init__.py` files.
- **Multisim fix (found by building logic circuits from transistors).** The wiring check treated a transistor's channel wrongly (it read the drain-source link as the node names "0" and "2"), so any net that touched only MOSFET or JFET channels, such as the output of one CMOS gate feeding the next, was refused with "no DC path to ground" and the circuit would not load in the app. It now follows the real drain and source. A CMOS XOR (NOT, AND, OR) and a JK flip-flop from four NAND gates now load, solve to the right logic levels and agree with ngspice to within 5 mV. New test `dev/cmos_logic_test.py`; five older Multisim checks (`analogtest`, `analogtest3`, `actest3`, `spicetest2`, `multisim_audit`) now run in `run_all.py`, which no longer counts a line "FAILURES: 0" as a failure.
- **Multisim re-check (every part type against ngspice, plus junk input).** A new test (`dev/ngparts_test.py`, 73 checks, skipped when ngspice is missing) compares the operating point of every kind of part, AC and transient results with ngspice 42, and reads our SPICE export back. It found: (1) the P-channel JFET was exported and imported with the wrong threshold sign, so exported circuits did not conduct in other simulators (fixed both ways); (2) the op-amp, switch, ammeter and voltmeter exports put a trailing `* comment` on a part line, which ngspice rejects (now `;`); (3) the IGBT solver cycled and refused common circuits such as 20 V, 10 ohm load, 8 V gate (the forward-drop knee needs smaller Newton steps; now converges). The IGBT's forward drop `vf` is still not exported to SPICE (noted in the export). Junk input: netlists with a missing or wrong-length `nodes` list now give a clear message instead of a crash. New limits against running out of memory: at most 20,000 AC / noise / sweep points, and a transient may store at most 20 million samples (steps x nets and parts). New test `dev/multisim_fuzz_test.py` (400 mutated netlists, 300 junk SPICE decks, size limits, PJFET round trip, IGBT convergence); `analogtest2`, `actest`, `spicetest` and both ngspice scripts now report failure through their exit code and the first three run in `run_all.py`.
- **Activity-report fix: `KeyError: 'popdown'` and `KeyError: '__tk_choosedir'`.** Tk's own widgets (the drop-down list of a combo box, the system folder chooser behind "Choose folder…") are not in Python's widget tree, so asking Tk which widget has the focus raised a KeyError whenever the program did that while one of them was open (clicking a combo box, choosing a folder in Settings). Nothing was lost, but each one was logged as an internal error. All eight focus lookups now go through `ui/focus.py`, which treats such a widget as "unknown". New test `dev/guitest73.py`.
- **Multisim against real NI Multisim screenshots.** Thirteen circuits from your screenshots (diode, half-wave and bridge rectifier, three zener circuits, series clipper, diode clamp, two BJT bias circuits, MOSFET at 15 V and 20 V, MOSFET amplifier) were rebuilt as files in `dev/multisim_screens/` and compared with the numbers Multisim printed (`dev/multisim_screens_test.py`, 29 checks). Resistor-only results match to 5 digits; zener circuits to 0.1 % once the zener is set to 5.07 V; BJT bias to 1-2 % with beta 120; rectifier and clamp levels within 0.1 V. Known differences: the 1N4007 here has no series resistance (forward drop 36 mV higher than Multisim's at 9 mA), and a level-1 MOSFET cannot copy the IRF540 model's nearly constant on-resistance (see the report).
- Tests: new `dev/mathtree_test.py`, `dev/security_test.py` and `dev/guitest72.py`.

**Honest limits.** I could not reproduce a multi-gigabyte blow-up in normal use, so the fixes target the paths that can do it. The memory cap uses RLIMIT_AS and works on Linux only. All testing was on Linux; timing figures were taken without bytecode caching and overstate startup. `dev/perf_baseline.py` repeats the measurements.

## 1.6.4

**New: one "Mathematics" tab for everything mathematical, with Python one click away in both directions.**

- **Topics, Calculator and Lab are now one thing.** The topic list has the Calculator, equations, graphs, 3-D, statistics ... and, as the entry _Lab · MATLAB-style_ under "Workspace", the MATLAB-style Lab (it opens in the same tab; **◂ Topics** goes back). Along the top there are only two sides now: **Mathematics** (Ctrl+7) and **Python** (Ctrl+8); Ctrl+9 opens the Lab.
- **Mathematics → Python.** **Python code ▸** writes the Python for the problem on screen into the Python editor, under a banner `# ---- from Mathematics: <title> ----`, without touching your existing code. It works for the Calculator (expressions, `diff`, `integrate`, `solve`, `limit`, `sum`), for the plotter, derivative, area, Newton, quadratic, Taylor, ODE, normal distribution, regression, matrix, linear systems, parametric/polar curves, 3-D surfaces, complex numbers, units and number theory (other topics get their inputs as variables), and for a Lab script (simple lines become Python, anything else runs through `lab.eval`). The code uses only the standard library; NumPy, Matplotlib and SymPy are used when installed.
- **Python → Mathematics.** **◂ Math from code** reads the Python code (or just the selection) and lists the maths in it: functions that return a formula (`def f(x): return x**3 - 3*x`), lambdas, expressions, constants, equations (`assert x**2 - 2 == 0`) and matrices. Pick one and open it as a plot, derivative, area, equation solution, in the Calculator, or in the Lab (`f = @(x) x.^3 - 3.*x`). Nothing in your code is run to do this.
- This conversion is plain text work in its own module (`workspaces/pybridge/mathcode.py`), so other tabs (Verilog, SystemVerilog, Logisim, Multisim) can reuse it later.
- The previous release is now numbered 1.6.3 (it was announced as 1.7.0).
- Tests: new `dev/mathcode_test.py` (104 checks: round trips, every topic's generated code compiles and runs) and `dev/guitest71.py`.

## 1.6.3

**New: the Mathematics tab now has three sides, switched along the top: Topics & Calculator, Lab (a MATLAB-style workspace) and Python (editor and engine), linked both ways.** Ctrl+7 / Ctrl+8 / Ctrl+9 jump to each side. The Python backend lives in its own package (`workspaces/pybridge`), separate from the Mathematics and Lab code.

**Lab (MATLAB-style)**

- **Own language engine in Python** (no MATLAB, no NumPy needed): matrices first, `A(2,:)`, `end`, ranges, logical masks, `A\b`, `.*`, complex numbers, structs, cells, tables, function handles, `if/for/while/switch/try`, scripts and functions (`function [a,b] = f(x)`), `varargin`, recursion. About 330 built-in functions.
- **Command window** with history (Up/Down), Tab completion, MATLAB-style display of results, plain-language errors with the line and call stack ("Did you mean 'sin'?").
- **Script editor**: syntax colours, line numbers, auto-indent, `Ctrl+/` comments, autocomplete (Ctrl+Space), `%%` sections you can run one at a time (live-notebook style), error lines marked.
- **Debugger**: click the margin for a breakpoint; Run stops there; Debug, Step, Into, Out, Go on, Stop; call stack; variables of any stack frame; type commands while paused.
- **Variable inspector**: size, class, value, edit and apply, delete, clear, save and load the whole workspace.
- **Figures**: `plot`, `scatter`, `bar`, `hist`, `stem`, `area`, `fplot`, `contour`, `quiver`, `surf`/`mesh` (turnable 3-D), `subplot`/`tiledlayout`, `hold`, `grid`, labels, legend, `axis`, `xlim`/`ylim`; figures redraw while a loop runs (`drawnow`); pan, zoom, save as SVG.
- **Numerics**: `det inv eig svd qr lu chol rank norm expm`, `polyfit polyval roots conv interp1 (linear, spline) trapz integral integral2 fzero fminsearch fminbnd fsolve lsqcurvefit`, `ode45 ode23` and the stiff solver `ode15s`, `fft ifft filter`, `normpdf normcdf norminv ttest ttest2 prctile cov corrcoef`, sorting, sets, cumulative sums, text functions, `sprintf`/`fprintf`.
- **Files**: CSV, text, Markdown tables, JSON, MAT-files (level 5: numbers, text, logical, structs, cells), `readtable`/`writetable`, `fopen`/`fprintf`/`fgetl`, `save`/`load`.
- **Report**: runs the script and writes an HTML or Markdown report with the code, the output of each section and the figures (SVG).

**Python**

- Editor with colours, autocomplete (names, and members of modules such as `math.` or `np.` using the running engine), a built-in linter (syntax errors, undefined names, unused imports), run file / run line or selection / one-line console, traceback with the error line marked.
- Runs in a **separate Python process**, so a crash or an endless loop never takes the app down; Stop restarts it. Choose **any interpreter or virtual environment** (this app's Python, `.venv` folders it finds, anything on the PATH, Browse…, or create a new venv); the **Packages** window lists, installs, upgrades and removes packages with pip. NumPy, SciPy, Pandas and Matplotlib work as soon as they are installed in that environment.

**The bridge (both ways)**

- From Python: `lab.get('A')`, `lab.set('A', [[1,2],[3,4]])`, `lab.eval('B = A*2')`, `lab.call('det', A)`, `lab.run('script.m')`.
- From the Lab: `py.eval('...')`, `py.exec('...')`, `py.call('math.sqrt', 2)`, `py.run('file.py')`, `py.set('x', v)`, `py.get('x')`.
- Numbers, vectors, matrices (NumPy arrays when NumPy is installed, nested lists otherwise), complex numbers, text, structs (dicts), cells (lists), tables (pandas DataFrames when pandas is installed) all cross unchanged. Buttons "Send to Lab" and "Get from Lab" do the same by hand. Printed output of Python code started from a Lab script appears in the Lab's command window.

**What is and is not in this release**

| Tier         | Delivered                                                                                                                                                                                                    | Not yet                                                                                                                                                                                           |
| ------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Basic        | all of the list: arithmetic, complex, matrices, scripts, functions, debugger, workspace management, 2-D plots, import/export, root finding, integration, differentiation, curve fitting                      | HDF5 files (use `h5py` from the Python side)                                                                                                                                                      |
| Intermediate | 3-D surface/mesh, contour, quiver, subplots, live plot updates, pan/zoom, ODE solvers incl. stiff, FFT, filtering, convolution, interpolation, least squares, distributions, t-tests, descriptive statistics | block-diagram / Simulink-style simulation, constrained optimisation (`fmincon`), many more tests                                                                                                  |
| Advanced     | the Python side gives you any package (SciPy, GPU libraries ...)                                                                                                                                             | PDE and FEM tools, control-systems toolbox (Bode, root locus, PID design), sparse solvers, JIT/threads/GPU inside the Lab language, batch parameter-study runner, standalone executable packaging |

Planned next: the rest of Intermediate (block diagrams, `fmincon`), then the Advanced tier.

**Honest limits**

- The Lab engine is pure Python: fine for hundreds of rows, slow for million-element loops (move heavy work to NumPy on the Python side).
- Struct arrays (`s(2).a`) and N-dimensional arrays are not supported (use cells of structs, and 2-D matrices). Strings are text rows, not char matrices; log-scale axes are not drawn yet.
- Tested on Linux only (virtual display); Windows and macOS behaviour is untested.

## 1.6.2

**New: a Calculator (inspired by Qalculate!) and five calculator tools in the Mathematics tab** (31 topics now; the Calculator opens first).

- **Calculator**: one box with a live preview, a keypad, a clickable history (kept between sessions), variables (`a := 5`, and `ans`) and a Plot button for formulas in x. It works with **exact fractions** (`1/3 + 1/6`, `0.1 + 0.2 = 0.3`), **units** (`5 km to mi`, `5 km/h to m/s`, `3 h + 20 min to s`, `72 °F to °C`, about 150 units with SI prefixes, GiB/MiB …), **percent** (`200 + 10%`, `15% of 80`), **number bases** (`255 to hex`, `0xFF + 0b101`, `to bin`, `to oct`, `to roman`, `to fraction`, `to sci`), **complex numbers** (`sqrt(-4)`, `e^(i*pi)`), **equations** (`2x + 1 = 7`, `x^2 - 5x + 6 = 0`, `solve(x + y = 3, x - y = 1)`; quadratics come out exactly, e.g. `(-1 ± √5) / 2`), and **calculus and sums** (`diff(x^3, x)`, `integrate(x^2, x, 0, 3)`, `integrate(sin(x), x)`, `sum(k^2, k, 1, 10)`, `limit(sin(x)/x, x, 0)`), plus `factor(360)`, `isprime`, `gcd`, `lcm`, `binomial`, `mean`, `median`, `stdev` and more. Angles can be radians, degrees or gradians; digits 6 to 20.
- **Unit conversion**: value, from, to; a table of the same quantity in every common unit and a log-scale bar chart.
- **Number bases & floating point**: the 64 bits of a double (sign, exponent, mantissa) and of a 32-bit float, the exact stored value, hex, octal and binary. Shows why 0.1 is not exact.
- **Equation solver**: both sides drawn as curves, solutions at the crossings, exact answers for linear and quadratic equations.
- **Integrals**: symbolic antiderivative for common cases (powers, sums, exp, sin, cos, 1/x, 1/(1+x²), sqrt, linear insides) and the definite integral as a shaded area, with the antiderivative drawn.
- **Number theory & primes**: factorisation (also big numbers), divisors, totient, gcd/lcm and the prime sieve as a grid.
- The topic list now scrolls. Written from scratch in Python; Qalculate! (GPL) was used only as a feature and layout reference, and none of its code is included.
- Limits: arithmetic is exact for whole numbers and fractions, and uses 15-digit floating point for irrational results (sqrt(2), sin, ln ...); there is no arbitrary-precision mode and no live currency rates.
- Tests: `dev/maths_test.py` now checks about 70 calculator results against known answers, number theory and every new topic; `dev/guitest69.py` drives the calculator (preview, history, keypad, variables, angle modes, plot).

## 1.6.1

**Mathematics grows: complex numbers, limits and 3D surfaces** (8 new topics; 25 in all).

- **Complex numbers**: _Complex arithmetic_ draws z as arrows on the Argand diagram: add, subtract, multiply (lengths multiply, angles add), divide, powers (a spiral of dots) and n-th roots (a regular polygon), with modulus, argument, conjugate and polar form. _Complex functions_ colours the plane by what f(z) does (domain colouring), so zeros and poles show up as knots. _Mandelbrot & Julia sets_ can be zoomed and dragged, and the number of steps grows as you zoom. Formulas may use `i`, `z`, `conj`, `re`, `im`, `arg` and the usual functions.
- **Limits & convergence**: _Limit of a function_ finds the limit from both sides (or at ±∞), says plainly when it does not exist (jump, both sides to ±∞, oscillation), shows the hole, a table of approach values and the ε–δ picture: slide ε and the largest δ that works is drawn. _Sequences & series_ plots terms or partial sums one by one and says whether they settle down (π²/6, ln 2, e, the harmonic series that does not).
- **3D & several variables**: _3D surface_ z = f(x, y) is a shaded, height-coloured landscape you turn with the mouse (or with the _rotate_ slider and Play). _Parametric surfaces_ (torus, sphere, Möbius band, helicoid, cone, vase) keep true proportions. _Level curves & gradient_ is the flat map of a surface: contour lines, the exact partial derivatives, the gradient arrow pointing uphill, and an optional gradient field.
- Pictures made of pixels (the colour maps) are recomputed when you stop dragging or zooming; **Save picture** includes them in the .svg when your Tk can export PNG, and the 3-D pictures save as .svg too.
- Short list names: "Complex functions", "Parametric surfaces", "Differential equations".
- Tests: `dev/maths_test.py` now has 153 topic examples plus checks of complex arithmetic, limits (including ε–δ), sequences, contour lines, torus and sphere points and gradients; `dev/guitest69.py` covers the 3-D viewer, the rotate slider, colour maps and the error messages.

## 1.6.0

**New: the Mathematics tab (∑ icon, Ctrl+7).** Solve maths problems and see them: every topic draws a graph or picture and writes the working-out under it.

Topics (17, each with examples, a slider and, for many, a Play button that animates it):

- **Functions & calculus**: function plotter (up to three curves, constants a, b, c), derivative and tangent line (with the symbolic derivative), area under a curve (left / right / midpoint / trapezoid pieces against the accurate value), Newton's method, quadratic and its roots.
- **Geometry & algebra**: unit circle with sine and cosine waves, parametric curves, polar curves, a 2x2 matrix as a transformation (grid, unit square, determinant, eigen-directions, inverse), linear equations by elimination with every step (2 to 4 unknowns; two unknowns are drawn as lines).
- **Probability & data**: normal distribution with a shaded range, binomial and Poisson bars with the bell curve laid over, best-fit line through your points, estimating pi with random darts.
- **Series & equations**: Taylor polynomials, Fourier series (square, sawtooth, triangle), differential equations as a slope field with Euler and RK4 paths.

How it works: type a formula such as `2x^2 - 3sin(x)` (implicit multiplication, `^`, pi, e and the usual functions work). The graph redraws a moment after you stop typing; drag to pan, turn the wheel to zoom, double-click to reset. A mistake shows a plain message under the graph and keeps the last good picture. **Save picture** writes an .svg, **Copy results** copies the written answer.

Under the hood: formulas are parsed by hand (nothing is evaluated as code), derivatives are exact, and the maths uses only Python's standard library, so nothing new has to be installed.

- Tests: `dev/maths_test.py` (88 topic examples plus the formula, calculus, algebra, statistics and ODE checks against known answers) and `dev/guitest69.py` (the page itself).

## 1.5.8

**Interaction recording (off by default) and an Activity settings page.**

- **Activity > Interactions**: a new tab that lists, in order, what you do in the program: the buttons, menu items, tabs and list rows you click, the options you change (switches, tick boxes, sliders, dials, lists) with the value chosen, keyboard shortcuts (with the command they ran), when you leave the program and come back (and how long you were away), minimise, restore or close it, the pages, messages and file dialogs that open, and the files you choose. Tools: **Interactions .csv** saves the list as a spreadsheet file, _Download .md / .pdf_ include an "Interactions" section, **Clear** on this tab clears the recording, and **Activity settings** opens the settings.
- **Off by default.** While it is off nothing is recorded, and the tab explains how to turn it on. While it is on the record is kept in memory only: nothing is written to disk or sent anywhere, and it is gone when the program closes. Typed text, file contents and API keys are never recorded; a file is recorded by its name only; plain typing is never recorded as a key.
- **Settings > Activity** (new category): _Record my interactions_ (the master switch), one switch per kind (clicks, options changed, keyboard shortcuts, leaving and returning, pages and dialogs, files chosen), _Interactions to keep_ (500 / 2000 / 5000), _Recorded interactions: Clear now_, and _Self-checks_ (the 1.5.7 window self-check can now be switched off). Turning recording on or off is written to the Activity log.
- **Docs**: the MANUAL now describes 1.5.7 (it had been missed) and 1.5.8.

## 1.5.7

**Fixes and new features from the first round of Windows testing** (the activity report came from Windows 11, Python 3.15, Tk 9.0).

- **AI button**: the prompt box sized itself with `Text.count`, whose answer differs between Python/Tk versions; on yours it failed silently, so the box stayed at Tk's huge default height and the bar did not work properly. The sizing now asks Tk directly and accepts every answer, the box starts at one line, and after any failure while applying an answer the button is ready for the next prompt (it used to stay "busy").
- **Activity log finds problems by itself**: crashes of window code and of background threads are written to the log (they went to a console nobody sees), and every 4 seconds the program checks its own window (AI button on screen, prompt bar a sane size, AI box a sane size, a stuck "waiting" state, a page with no size) and logs what is wrong when it starts and again when it is fixed. Findings lists them under "Self-check" and "internal error". The first line of the log now names the Python and Tk versions.
- **IC view pins and wires**: inputs and outputs are rounded plates with a round connector, and every wire starts exactly on the connector (the 10-unit gap is gone). Chip pins are rounded metal legs and the wires start at the tip of the leg. Lanes, buses and pin spacing sit on Logisim's 10-unit grid, wider apart, and the name of each signal is written above the pin that drives it, so a wire can be followed by name.
- **Scrolling when zoomed**: the Gate view, IC view, X-ray view, library views, the Logisim circuit and the Multisim schematic have scrollbars (shown only when needed); the wheel scrolls up/down, Shift+wheel left/right, Ctrl+wheel zooms (as in Logisim). The Chips tab no longer shows a blank band after the content shrinks and scrolls sideways too.
- **IC library**: numbered list (#), a search box (chip number, words of the description, pins), "only chips this circuit uses", a count ("12 of 118 chips"), and clicking a chip shows its IC view and X-ray view right there.
- **File dialog**: the places rail follows Windows Explorer: Home, Gallery; Desktop, Downloads, Documents, Pictures, Music, Videos (their real places, also when moved to OneDrive) and your starred folders; This PC with the drives named like Explorer ("Windows-SSD (C:)", click This PC for the free space); Network; then Recent, Starred and Trash.

## 1.5.6

**Live Verilog while you build.** The Logisim workspace has a new **Verilog** pane that writes the Verilog of your circuit as you place parts and wire them (View > Verilog switches it on; it starts hidden, and the four panes then sit in a 2x2 grid).

- Read only, with syntax colours; a broken circuit keeps the last good Verilog and says what is wrong.
- **Save .v** downloads it, **Open in Verilog** carries the project to the Verilog workspace, and the copy button copies it.
- Every circuit of the project is included (a module before the modules that use it), with the same header as the download about `vs_` library cells.
- The Verilog is written only while the pane is shown, so it costs nothing when hidden.
- **Fix**: writing Verilog from Logisim no longer leaves the subcircuit lookup pointing at a temporary copy.

## 1.5.5

**Logisim <-> Verilog interchange.** The same circuits now move freely between the Logisim and the Verilog workspaces.

- **Verilog -> Logisim**: _File > Open this project in the Logisim workspace_ (Verilog page), or the command palette. Every module becomes a circuit of the Logisim project. _Export > Logisim circuit (.circ)_ writes a file Logisim opens; _Export > Logisim project (.json)_ writes a project this app's Logisim page opens.
- **Logisim -> Verilog**: _File > Open this project in the Verilog workspace_, or _Download Verilog (.v)_ (Logisim page). Every circuit becomes a module (a module before the modules that use it).
- Circuits with more than 150 parts are now written as `.circ` too: each pin gets a short stub and a Tunnel carrying the net name, instead of drawn wires.
- What is lost on the way: the drawn layout (parts are placed automatically again) and library `vs_` cells, which other tools need their own models for.
- Checked by `dev/interchange_test.py`: all built-in examples and 23 extra designs go both ways and the outputs match for 60 random input vectors (81 round trips, clocked circuits included).
- **Fix**: opening Verilog with parameter overrides (`add_W8` style names) no longer raises a KeyError.

## 1.5.4

**Tooling and checks.**

- **Open in GTKWave**: when `gtkwave` (or `surfer`) is installed, the Waveform tab shows an **Open in GTKWave** button that writes the run as a VCD file and starts the viewer on it. Nothing is bundled; without a viewer there is no button. `VIBE_GTKWAVE=<path>` names a viewer that is not on the PATH.
- **More Icarus comparison cases**: 120 programs (state machines, counters with and without reset, register files, instances with parameters, generate chains, signed arithmetic, tasks with delays, formatting, events ...). `dev/bake_icarus.py` saves Icarus's answers to `dev/verilog_baked.json` and `dev/verilog_baked_test.py` replays them, so the comparison runs without Icarus. 118 of them print what Icarus prints; one (`assign #delay`) differs by design (a warning says the delay is ignored) and one is rejected by Icarus itself.
- **Release checks**: `python dev/release_check.py` (no screen needed) runs the version check (pyproject, `__version__`, README, CHANGELOG, release notes), the IC datasheet check, the Multisim audit, the baked Icarus answers, the language and x/z tests, the four-value soundness test and, when Icarus is installed, the live comparison. `dev/version_check.py` is also part of the full suite.
- **Fixes found by the new cases**: a `wire` that reads a memory written by the testbench (`wire [7:0] rd = mem[ra];`) works; `%8b`, `%-8b`, `%8h` keep the leading zeros like Icarus.

## 1.5.3

**Verilog (VLSI) testbenches - four-value logic (0, 1, x, z).** 99 of 100 comparison programs print exactly what Icarus Verilog 12 prints (`dev/iverilog_diff.py`); `dev/verilog_xz_test.py` has the Icarus answers baked in.

- **Variables start as x**: `reg`, `integer`, `time`, memory words and the flip-flops of the circuit under test are x until something writes them (so a counter without a reset stays x, as in real Verilog). Undriven wires are z. **Simulation settings > "Variables and flip-flops start as x"** turns this off (they start at 0); explicit `x` / `z` values still work.
- **x/z in expressions**: bitwise operators work bit by bit (`0 & x = 0`, `1 | x = 1`), arithmetic, relational operators and variable shift amounts give all x, `==` / `!=` give x only when no known bit already decides, `===` / `!==` compare x and z exactly, `&&` `||` `!`, reductions, `?:` with an unknown condition keeps the bits both branches agree on, `if` / `while` treat x as false, `$isunknown`.
- **`case`, `casez`, `casex`** match bit for bit (casez ignores z / `?`, casex ignores x and z).
- **Output**: `%b` shows `0 1 x z`; `%h` `%o` show `x z X Z`; `%d` shows `x z X Z`.
- **x/z where Verilog gives them**: division and modulo by zero, a select outside a vector, an unknown index, an unwritten or out-of-range memory word, `posedge` / `negedge` on 0->x, x->1, 1->x, x->0.
- **Tri-state and multi-driver nets** of a testbench (`assign bus = en ? d : 4'bz;`, two `assign`s to one wire) are resolved bit by bit: z gives way, equal values stay, different values give x.
- **The circuit under test with unknown inputs** (`dev/sim4_soundness.py`, about 25,000 output bits checked against the two-value engine): gates work bit by bit, multiplexers / selectors / splitters / combiners pass the bits through, everything else gives x if an input bit is unknown. A flip-flop or register is unknown until a clock edge (or a clear) loads a known value. This is how a gate-level simulator behaves: an `if` built as a multiplexer with an unknown select gives x where a behavioural simulator takes the else branch.
- **Waveform and VCD** show unknown values (a red band in the Waveform tab; `x` / `z` characters in the VCD file, read back by the same writer's parser).
- Limits: tri-state / multi-driver nets _inside_ a module under test are still OR-ed together (a bus nobody drives reads 0), `wand` / `wor` are not resolved, functions that get an x argument return all x, `real` values have no x, `assign #delay` still ignores the delay (with a warning).

## 1.5.2

**Verilog (VLSI) testbenches - language gaps closed.** Every new feature below prints exactly what Icarus Verilog 12 prints (`dev/iverilog_diff.py`; `dev/verilog_lang_test.py` has the Icarus answers baked in).

- **`fork ... join`, `join_any`, `join_none`**, also nested; `disable fork` is refused with a message.
- **Named events**: `event e;`, `-> e;`, `@(e)`. Events do not appear in the waveform.
- **`real` / `realtime`** variables and literals (`3.5`, `1e-3`), arithmetic, comparisons, `$itor`, `$rtoi`, `$realtobits`, `$bitstoreal`, `$sqrt`, `$pow`, `$exp`, `$ln`, `$log10`, `$sin`..`$tanh`, `$atan2`, `$floor`, `$ceil`, `$hypot`, `$realtime`, and `%f %e %g` output. A real used as an integer is rounded the Verilog way. Reals are testbench-only (a circuit with a real is refused).
- **`+=  -=  *=  /=  %=  &=  |=  ^=  <<=  >>=  <<<=  >>>=`, `++`, `--`** as statements and in `for` loops.
- **Recursive functions and tasks** in testbenches (they always behave like `automatic` ones: every call has its own variables). Still refused inside a circuit, where recursion cannot be built.
- **Text strings as values**: `reg [23:0] s; s = "abc";`, compares, `case` on strings, concatenation, `%s`.

## 1.5.1

### Fixes (no version change)

- A `generate` block directly inside a testbench no longer loses its continuous assigns.
- `assign #N` now warns that the delay is ignored (a circuit has no wire delays).
- New `dev/iverilog_diff.py`: runs 65 Verilog cases in the app and in real Icarus Verilog and compares `$display` output. Set `VIBE_IVERILOG=<folder holding usr/bin/iverilog>`; without Icarus it prints "not run" and passes. Differences that are by design (two-value logic, no fork/join, no real, no events) are listed in `KNOWN`.

**Logisim - IC view and X-ray view**

- **Tidier wiring**: chips are stacked in the order that makes wires cross least (barycentre sweeps), empty columns are gone, wires that cross several columns run on buses above _or_ below the chips (the high nets above, the low nets below) instead of all over the top, and bus lines and lanes are ordered by a crossing-minimising search. A 4-bit adder is about 27 % narrower and far easier to follow.
- **One colour for several wires**: Shift/Ctrl+click wires to select several, then **Wire colour…** (or right-click) colours them all at once; in the **Wiring** tab select several rows and press **Colour selected wires…**.
- **Download**: a **Download…** menu in the IC window (everything as one `.zip`, IC view, X-ray view, chip diagrams, build guide, parts list, wiring list, circuit parts), plus **Download picture** on both views. The pictures keep your colours and the chip positions you dragged.
- **Single-chip view**: click a chip in the **Chips** tab, or press **Show IC view and X-ray view…** (or double-click) in the **IC library**, to open that chip alone: its IC view next to its X-ray view with every pin named, plus a pin table (pin, name, type, which gate and role, signal) you can download. For a chip of your circuit it shows your signals; from the library it shows the datasheet names.

**Multisim**

- **DC and AC demo with a switch**: Multisim opens with the DC resistor ladder and has a **DC circuit / AC circuit** switch above the panes. The AC demo is a series R-L-C circuit (10 V, 1 kHz) and opens with its phasors already solved. Each side keeps your edits while you switch, and opening a file or example moves the switch to the right side.
- **Engine audit** (`dev/multisim_audit.py`, 155 checks): resistor networks, bridge, sources, potentiometer, dependent sources, op-amps (inverting, non-inverting, follower, summing, difference, integrator, saturation), diodes / LED / Zener, BJT (NPN, PNP, saturation, cut-off, divider bias), MOSFET / JFET, transformer, transient (RC, RL, LC / RLC), AC phasors, Bode, power factor, noise (4kTR and kT/C), sweeps, Monte Carlo, Thevenin, temperature, meters, all built-in examples, SPICE round trips and 250 random networks against an independent solver. Every value is compared with a formula that does not use the solver. All 155 agree; the audit now runs with the tests.

## 1.5.0

- **IC pinout audit**: every mapped chip was compared pin by pin with manufacturer datasheets. One real error was found and fixed: the **74266 / 747266** XNOR chips used the 7400 pin order, but the datasheets (TI SN74HC266 / CD74HC7266, Renesas HD74LS266) are `1A 1B 1Y 2Y 2A 2B GND 3A 3B 3Y 4Y 4A 4B`, so gates 2 to 4 would have been wired to the wrong pins on a real chip. All other mapped chips matched. New `dev/ic_datasheet_check.py` keeps the reference tables (typed from datasheets, independent of the catalogue) and runs with the tests.
- **Colour-coded wiring (IC view and X-ray view only)**: right-click a wire (or select it and use **Wire colour…**) to give the whole wire one colour: red, orange, yellow, green, blue, violet, brown, cyan, pink, grey, black or white. Nothing changes by default. A colour belongs to the signal name, so it survives rewiring and **Arrange**, and the breadboard layout and wiring list use the same colour, which makes it easier to follow when building the real circuit. **Clear all colours** resets it. Colours are a view setting for the session; they are not saved in the circuit or JSON, and the circuit text is never touched.
- **Hover trace**: with the **Hover trace** switch on (default), pointing at a wire shows its whole path and greys out the rest; pointing at a pin traces that pin's wire. Turn it off from the same toolbar button; the choice is remembered.
- **Lighter on every OS**: idle CPU about 2.5-5 % -> about 0.5 %; memory after visiting every page about 598 MB -> about 176 MB; window ready about 1.3 s -> about 0.9 s (measured under Xvfb on Linux; Windows and macOS not measured). Home tile animation now runs as one cancelable job, the glass backdrop copies only the region it needs, pictures for hidden pages are released, the system watcher polls every 30 s and only while the window is focused, and the sample designs load the first time you open a workspace (a file, example or recovered session you load first is never overwritten).

## 1.4.0

- **Sharp on Windows / any display**: the app now opts in to per-monitor DPI awareness before the window is created (no more blurry, bitmap-stretched text), scales its default window size, side bar, rail, Home tiles and file dialog with the display scale, and clamps the window to the screen. Set `VIBE_UI_SCALE=1.5` (0.75–3) to force a scale.
- **Text files are always UTF-8**: settings, saved keys and Trash info are read/written as UTF-8, so names with accents or non-Latin characters no longer fail on Windows code pages.
- macOS note: keyboard shortcuts use Control (not Command).
  **IC window, second round (from your annotated screenshots)**
- **X-ray look**: chips are taller (more rectangular), the inside of unused gates is drawn in white and no longer says "unused", the blue tie lines are gone (a pin held high or low is just tinted), and the chip name and "n/m gates used" are bigger and darker.
- **The IC view is editable like the circuit box**: click an input to flip it, drag chips and terminals anywhere (wires re-route; **Arrange** puts them back), click a pin and **Rewire pin…** (or double-click it) to make its gate read another signal, **Change IC…** (or right-click) turns a chip's gates into another type (7410 -> 7411 ...). These edits are written to the circuit, so the Gate view, the JSON and the truth table update at once, and edits made there rebuild the chips. The X-ray view can be dragged too, but its rewiring still never changes the circuit.
- Removed **Reuse spare gates** and **74283 adder**: they could change the logic. Chips are always built one-to-one with the gates.
- **Summary** now lists only the Logisim parts of the circuit and the chips that replace each (no breadboard, resistors or jumper wires).
- **Logisim files with several circuits**: a circuit that holds separate, unconnected circuits side by side (a gate version and a chip version) is split into tabs ('main', 'main (2)'), In4 / Out2 style names restart at 1 in each. Logisim **TTL gate chips** (7400, 7402, 7404, 7408, 7410, 7411, 7420 ...) are read as gates; the pin positions are not stored in the file, so they are found from where wires end on the chip (check the result; send the .circ if a chip is misread).
- **Download .circ / Save JSON ask which circuits (tabs) to include**: all, one, or any selection (circuits a chosen circuit uses are added automatically).
- AI import: the OpenRouter model list used a wrong address (HTTP 404 in the activity log), so the live list never loaded; fixed. A thinking model that spends all its tokens reasoning (finish_reason "length", empty answer) now gets one retry with a bigger limit, and a clear message otherwise.

**IC view (Logisim): three views of one circuit, chips drawn like Logisim's TTL parts**

- The **IC** button of the circuit box opens the IC window (Logisim tab only; it hides while another workspace is shown). Tabs: **Summary** (Logisim only), **Gate view**, **IC view**, **X-ray**, Chips, Wiring, IC library. The Breadboard tab is gone.
- **Gate view**: your circuit as gates, live, as in the Logisim tab. **IC view**: the same circuit with chips instead of gates (the chip count is worked out automatically and every wire is routed by itself). **X-ray**: the same circuit and the same wires, with each chip opened up so the gates inside it and the pin each one uses are drawn. All three follow the circuit and its JSON at once, and show live values (click an input to flip it; truth-table play runs the gates and the chips together: `chips ✓`).
- **Chips look like Logisim-evolution's**: dark body, notch at the top, a square on every pin, the part number turned on its side, and a tiny VCC / GND mark beside the two power pins.
- **One VCC and one GND per chip** (fixed): every unused input that must be held high or low is wired (red = +5 V, blue = GND) to the chip's own VCC or GND pin instead of showing a GND / +5V label on many pins. A test checks every chip of the library has exactly one of each and that every tie wire ends on it.
- **X-ray editing**: click a pin to follow its signal, double-click (or right-click) to rewire it to another signal, GND, +5 V or nothing. Rewiring changes only the chip version, never the gate circuit or its JSON; gate or JSON changes rebuild the IC and X-ray views and keep your rewiring where it still fits. Chips can be dragged up or down in the IC and X-ray views (view only).
- 65 chips of Logisim-evolution's TTL library plus the 7483 are in the library; gates of any width, flip-flops, registers, counters, shift registers, multiplexers, decoders, adders, comparators and hex displays map to chips; parts without a chip are drawn as yellow blocks, never dropped silently.
- **Circuit tabs (Logisim)**: a tab strip above the panes keeps several circuits open (click to edit, x to close, + for a new circuit, right-click to rename / close / delete).
- Export: build guide, IC view / X-ray view / chip diagram pictures, parts list and wiring list. Tests: `dev/ic_test.py`, `dev/ic_catalog_check.py`, `dev/guitest57.py`.

**Verified: Verilog / SystemVerilog input and output** (`dev/hdliotest.py`, `dev/guitest56.py`): 24 Verilog and 16 SystemVerilog designs (gates, mux, adders, decoders, encoders, shifts, functions, generate, hierarchy, counters, FSMs, LFSR, enum / struct / package / inside / compound operators): the ports the program shows equal the source, every output equals iverilog's for random inputs, and .v / .sv files open, save and reopen with the same inputs and outputs. Not supported, and refused with a line number: variable part select `w[i*4 +: 4]`, non-zero reset values, bit chosen by a variable on the left, `'{...}` inside an expression, `pkg::type` in a port.

**Activity page (the </> icon above Settings)**

- A live log of what happens in the background: pictures loaded, scan results, every request sent (service, model, size, options), "still waiting" lines with the seconds, the answer, tokens, key checks and errors. Keys are never shown.
- Views: **Log**, **Tokens** (the token history moved here from Settings), **Findings** (plain-words diagnosis and what to try) and **Details** (system, AI settings, the last request and answer, long text shortened).
- **Download .md / .pdf**, Copy all, Clear, Follow new lines, Problems only. Tools: **Test connection** and **Test model** (time the service and the model without a picture).
- The Import page stops a conversion that goes on far longer than the service's time limit (watchdog), and the time limit now really works with OpenRouter's keep-alive messages (the cause of the endless "processing").

**Fixes after first use**

- **+ / - buttons for scan contrast and line strength** next to Adjust crop on the Import page.
- **The API key is remembered**: saved as soon as it is accepted (not only when you press Convert). Without the optional `keyring` package it goes to a private file (`~/.vibesimulation-keys`, owner-only, lightly scrambled, not encrypted).
- **A conversion can no longer run for ever**: the Convert button becomes **Stop** while the AI works, a cloud request is given up after 3 minutes with a clear message, and the model list check waits 25 s instead of 8 s.
- The Settings rows no longer repeat the category name (it is shown only in search results and Commonly Used).

**Import & AI: fewer tokens, a cleaner picture (all options in Settings > AI & Import)**

- **Scan on import**: every picture is cropped to the circuit, shadows are flattened, the paper becomes white and the lines dark, and the size is limited to about 1200 px, like a document scanner. A **Scanned / Original** switch under the picture shows exactly what is sent and turns the scan off. **Adjust crop** opens a frame you drag (move, corners, edges; Automatic; Whole picture). Settings: scan on/off, look (black & white, grey, colour), contrast, line strength, size, crop on/off and margin, flatten shadows.
- **Real token usage**: the number of tokens the service reports is shown after each conversion (in, out, hidden thinking) and kept in a history (Settings > AI & Import > Token usage and history, with a list, totals and Clear; recording can be turned off).
- **Limit the AI's hidden thinking** (on by default): Gemini gets a small thinking budget, OpenRouter and OpenAI o-series/GPT-5 are told to think "low". If a service refuses the option the request is repeated without it.
- **OpenRouter model choice**: the best free picture model by default; "Free router" only when you choose it (it was the default before and could pick a slow thinking model).
- **Short answer format** (on by default): the AI writes a few short lines instead of JSON (about 40% fewer answer tokens). JSON answers still work.
- **Convert pictures to**: choose the tab yourself in Settings instead of "Auto", which costs a longer instruction.
- **A different AI for the AI button**: e.g. a local Ollama model for the button and a cloud model for pictures (Settings > AI & Import > Use a different AI for the AI button; its key is stored apart from the picture key).

**Import & AI: paste a key and nothing else**

- The provider is detected from the key (now also Google's newer `AQ.` keys); if the key's shape is unknown, the provider you chose is used. A key is never sent to a service it does not belong to.
- The key is checked against the service and its **live model list** is loaded, so only models that exist today are offered, and the best picture-capable one is chosen for you (for Gemini: the newest stable Flash). A model you pick yourself is kept.
- If a chosen model has been retired, Convert and the AI button retry once with the best live model and show which one was used.
- A key the service rejects is reported in plain words. Works the same for Gemini, OpenAI, Claude, Groq and OpenRouter; Ollama still lists what is installed.

**Drag and drop**

- Dropping a part from the explorer onto the circuit now picks the dragged part itself instead of depending on the row being selected, so a drop always places the part.

**Each tab owns its code (no behaviour change)**

- Logisim now contains its own `core/`, `components/`, `layout/`, `export/` and `imports/`; Multisim has `core/`, `analysis/`, `components/`, `layout/`, `export/` and `imports/`; Verilog and SystemVerilog have `core/` (the language) and Verilog has `export/`; Import & AI has `core/` and `imports/`.
- The few generic pieces several tabs really share (drawing interface, wire routing, PDF/PNG writers) are in `common/`; the PDF and PNG reports are split so each tab owns its own.
- Verilog/SystemVerilog import the Logisim circuit model explicitly, so nothing is copied.

**Project reorganised (no behaviour change)**

- Every tab now has its own folder under `workspaces/`: Home, Logisim, Multisim, Verilog, SystemVerilog, Import & AI and Settings.
- Settings: each setting is its own folder (`workspaces/settings/<category>/<setting>/`), listed in order in `registry.py`.
- The window shell `ui/` is sorted into `window/`, `navigation/`, `look/`, `controls/`, `panels/`, `views/` and `assistant/`; the About box, gallery and recovery code are together in `product/`.
- The 570-line assistant file is split into `controller`, `fab`, `bar` and `backdrop`; imports are now absolute everywhere.
- Removed an unused leftover function in the Logisim truth table.

**Smoother floating button and prompt bar**

- One outline per area: the prompt bar no longer draws its own border ring next to the text box's outline (the soft shadow remains), and the focus outline is a single thin line.
- The bar and the round button no longer overlap; there is a clear gap between them.
- The picture behind the button and bar is now painted exactly (layer by layer) instead of sampled coarsely, so no rectangular patches show around them.
- Round and pill buttons (including the send button) use anti-aliased edges instead of jagged polygons.

**Import & AI: a built-in prompt for every tab, and your own prompt**

- The picture prompt now exists for each workspace: **Logisim** (logic JSON), **Multisim** (analog JSON), **Verilog** and **SystemVerilog** (code), plus **Auto**, which decides between Logisim and Multisim as before. Pick the target in **Convert to** under the picture; the button reads "Convert picture to code" for the two code tabs.
- **Prompt: Built-in | My own.** Built-in sends the prompt written for that tab. My own shows that tab's instruction in an editable box so you can describe your picture in your own words ("this is a hand-drawn half adder, call the inputs a and b"); **Reset text** brings the built-in back. The output-format rules are always added, so the answer can still be opened. Each tab remembers its own text.
- Verilog / SystemVerilog answers are compiled before they are used; if they do not compile they go back to the AI with the compiler's messages (up to two tries). Still broken: the code is put into the editor with the faulty lines marked.
- Four result buttons (Logisim, Multisim, Verilog, SystemVerilog) open what the AI made. New test `guitest52`.
  **AI assistant button (every page except Import & AI)**
- The button is now a transparent, frosted-glass circle; only the star has colour. It is not shown on Import & AI, which has its own prompt options.
- A round glass button with the Import & AI star floats at the bottom right of every page except Import & AI (Settings > Appearance > AI assistant button turns it off; **Ctrl+J** opens and closes it). Click it and a wide prompt bar opens next to it, like the prompt box of an AI chat site.
- Describe the change in your own words and it is applied to what you are working on: the **Logisim circuit** (its JSON, drawing and truth table follow), the **Multisim circuit**, the **Verilog** or **SystemVerilog** code (the circuit follows), or the **testbench** when the Test tab is shown. The target follows the page; the chip in the bar changes it, also from Home, Import or Settings.
- **Edit** changes the document (one Undo step, **Undo** button in the bar); **Ask** only answers questions about the circuit or code. Text you selected in the editor, or parts you selected in the drawing, tell the AI where you mean.
- Answers are checked before they are used. A circuit that does not validate or code that does not compile is sent back to the AI with the problems, up to three tries, so mistakes usually repair themselves.
- Uses the provider, model and key of the Import & AI page (gear button in the bar shows them).
- The button and the bar are drawn smoothly over whatever is behind them (no square corners on any page). New test `guitest51`.
  **Glass look (whole app, light and dark)**
- A soft gradient backdrop behind the window, frosted floating panels with a lit rim and soft shadow, a floating glass icon rail with a cream highlight on the current page, a pill-shaped menu bar and status bar, pill buttons, and the Import & AI page, Home page and Settings in the same style. Default accent is now "Sand" (cream in dark mode, charcoal in light).
- **Background you can change:** Settings > Appearance > Background: presets (Aurora, Sky, Lilac, Sunset, Mint, Rose, Slate), any colour you pick, or your own picture (blurred behind the panels), with an Intensity slider.
- Smaller gaps between panes; pane titles stand alone (the small hint text is gone); the bottom status bar is off by default; the line under a drawing only appears for warnings.
- All rounded shapes and round buttons are drawn anti-aliased (smooth edges); panel contents match the panel colour, so corners stay clean.
- Settings > Appearance > **Glass look** turns it off for flat panels. It needs Pillow, which the app already requires.
- New test `guitest50`.
  **Logisim editor**
- **Tools like Logisim:** arrow (select / move / wire from a wire), pencil (wire) and hand (poke inputs, drag pans) buttons beside undo / redo. In the arrow tool a click on an input no longer flips it; use the hand.
- **Arrange button (▦):** tidily re-arranges the whole circuit and keeps every connection.
- **Pin dots:** inputs and outputs show a coloured dot; drag from it to start a wire.
- **Loose output pins:** a dropped output pin stays unconnected until you wire it (no auto-wiring). It is ignored by the truth table and other tabs until connected.
- **Moving parts:** a part you move stays where you put it when another part is added or moved; dragging a gate in a finished circuit keeps its connections and only re-routes the wires (no stray branches). Wiring from the middle of a wire works like Logisim (branch).
- **Selection box** now selects parts, input / output pins and wires (select all and Delete too).
  **Multisim**
- Drag from the list like Logisim (double-click no longer adds); a ghost shows where the part lands and it is nudged off any part it would overlap.
- Fit, + and - buttons; **Show results for** takes several parts; labels never block placement.
- Transistors, op-amps and other multi-terminal parts are fully wired and stay wired when moved; symbols sit on the grid and are drawn cleaner.
  **Both**
- **Properties panel** at the bottom of the left side bar (label, number of inputs, value, waveform, ... changes apply at once).
  **Earlier in 1.4.0**
- Drag a part from the explorer onto the canvas; Logisim-style rubber band, pan (middle button / Space) and wheel zoom; Multisim wheel zoom, pan, Home to fit, Ctrl+Z / Ctrl+Y.
- Verilog testbenches accept `reg [7:0] a = 8'hA5` and `localparam` in a module header.
- **Import & AI tab:** new soft-card look with a large picture preview (double-click to enlarge, zoom and drag in a viewer window), tidier buttons, and **automatic provider detection**: paste an API key and the provider (Gemini, Claude, OpenAI, OpenRouter, Groq) is chosen for you.
- **Multisim "Show results for":** pick the parts and nets you care about (for example only R2) and every analysis follows: DC table, AC phasors, Bode, transient, DC / parameter / temperature sweeps, Monte Carlo and noise.
- **Verilog and SystemVerilog, simulator-style tools:** a simulation settings window (top module, language standard, `-D` defines, `-I` include folders, timescale, time limit, generated-testbench options, warnings to switch off) that also shows the equivalent Icarus Verilog, Verilator and Vivado xsim command lines; one shared preprocessor (`` `define ``, `` `ifdef ``, `` `include ``, macros with arguments); a waveform viewer with radix choice, cursors A / B with distance, a signal list and **Save VCD** (opens in GTKWave and Surfer); Verilator-style warning codes such as `[WIDTH]` and `[UNUSED]`. These are our own implementations of the features, not those tools.
- **New folder layout:** `src/vibesimulation/workspaces/` has one folder per workspace (`logisim`, `multisim`, `verilog`, `systemverilog`, `ai_import`), each split by role (`circuit`, `json_view`, `truth_table`, `engine`, ...). Shared code (`core`, `components`, `layout`, `export`, `imports`, `product`, `ui`) stays where it was. Imports changed accordingly; nothing else did.
- **Tests:** `python dev/run_all.py` runs everything and prints one table; new `keytest`, `simsettingstest`, `guitest45`, `guitest46`. `guitest33` was updated for the duty-cycle field of the source form.

## 1.3.1

- **AI import:** the API key can be remembered in the operating system's keychain (optional `pip install keyring`; never written to the settings file).
- **PNG export:** `export/png.py` draws a digital or analog circuit as a picture with Pillow.
- **Accuracy tools** in `dev/finetune/`: a generator of training pictures with exact answers, a scorer, an evaluator for Ollama models, and a QLoRA training script (training script not yet run). See its README.
- **Release workflow:** pushing a `v*` tag builds the Windows, macOS and Linux apps on GitHub and attaches them to the release (first run not yet seen).

## 1.3.0

- **SystemVerilog tab** (Ctrl+6): lowered to Verilog and drawn as a circuit. `logic`, `always_ff` / `always_comb`, `enum`, packed `struct`, `typedef`, packages and `import`, typed parameters, `for (int ...)`, `++` and `+=` as statements, `inside`, casts, `'0` / `'1`, functions with `return`, immediate `assert`, `$error` / `$fatal`, `.name` and `.*`, `` `define `` / `` `ifdef ``. One file per feature in `systemverilog/features/`.
- Four SystemVerilog examples, `.sv` files, autosave and recovery for the new section.
- Tests: `dev/svtest.py` (about 40 checks, many against Icarus Verilog), `dev/guitest43.py`.

## 1.2.0

- **Instruments** in Multisim: function generator (sine, square with duty, triangle, sawtooth), oscilloscope (4 channels, triggers, measurements), multimeter (DC / AC RMS, current, resistance).
- **New analyses**: parameter sweep, temperature sweep (with `tc1` / `tc2` and a thermal model for diodes and transistors), Monte Carlo (tolerances, yield, histogram), noise (thermal, shot and channel noise).
- Source dialog gains a duty setting and a sawtooth wave.

## 1.1.0

- Verilog: loops, generate, functions, memories, 64-bit values, tri-state, a testbench simulator, a bottom panel (Problems, Output, Waveform), line to part highlighting.
- Logisim `.circ` files open with a compatibility report; potentiometer and real diode models in Multisim.
- About box and optional update check, examples gallery, autosave and crash recovery, large-circuit performance work, installer files (untested on Windows / macOS).

## 1.0.0

- First release: Logisim-style editor, Multisim-style analog simulation, VLSI page, AI image import.
