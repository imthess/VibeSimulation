# VibeSimulation 1.6.3

**New: the Mathematics tab now has three sides, switched along the top: Topics & Calculator, Lab (a MATLAB-style workspace) and Python (editor and engine), linked both ways.** Ctrl+7 / Ctrl+8 / Ctrl+9 jump to each side. The Python backend lives in its own package (`workspaces/pybridge`), separate from the Mathematics and Lab code.

### Lab (MATLAB-style)
- **Own language engine in Python** (no MATLAB, no NumPy needed): matrices first, `A(2,:)`, `end`, ranges, logical masks, `A\b`, `.*`, complex numbers, structs, cells, tables, function handles, `if/for/while/switch/try`, scripts and functions (`function [a,b] = f(x)`), `varargin`, recursion. About 330 built-in functions.
- **Command window** with history (Up/Down), Tab completion, MATLAB-style display of results, plain-language errors with the line and call stack ("Did you mean 'sin'?").
- **Script editor**: syntax colours, line numbers, auto-indent, `Ctrl+/` comments, autocomplete (Ctrl+Space), `%%` sections you can run one at a time (live-notebook style), error lines marked.
- **Debugger**: click the margin for a breakpoint; Run stops there; Debug, Step, Into, Out, Go on, Stop; call stack; variables of any stack frame; type commands while paused.
- **Variable inspector**: size, class, value, edit and apply, delete, clear, save and load the whole workspace.
- **Figures**: `plot`, `scatter`, `bar`, `hist`, `stem`, `area`, `fplot`, `contour`, `quiver`, `surf`/`mesh` (turnable 3-D), `subplot`/`tiledlayout`, `hold`, `grid`, labels, legend, `axis`, `xlim`/`ylim`; figures redraw while a loop runs (`drawnow`); pan, zoom, save as SVG.
- **Numerics**: `det inv eig svd qr lu chol rank norm expm`, `polyfit polyval roots conv interp1 (linear, spline) trapz integral integral2 fzero fminsearch fminbnd fsolve lsqcurvefit`, `ode45 ode23` and the stiff solver `ode15s`, `fft ifft filter`, `normpdf normcdf norminv ttest ttest2 prctile cov corrcoef`, sorting, sets, cumulative sums, text functions, `sprintf`/`fprintf`.
- **Files**: CSV, text, Markdown tables, JSON, MAT-files (level 5: numbers, text, logical, structs, cells), `readtable`/`writetable`, `fopen`/`fprintf`/`fgetl`, `save`/`load`.
- **Report**: runs the script and writes an HTML or Markdown report with the code, the output of each section and the figures (SVG).

### Python
- Editor with colours, autocomplete (names, and members of modules such as `math.` or `np.` using the running engine), a built-in linter (syntax errors, undefined names, unused imports), run file / run line or selection / one-line console, traceback with the error line marked.
- Runs in a **separate Python process**, so a crash or an endless loop never takes the app down; Stop restarts it. Choose **any interpreter or virtual environment** (this app's Python, `.venv` folders it finds, anything on the PATH, Browse…, or create a new venv); the **Packages** window lists, installs, upgrades and removes packages with pip. NumPy, SciPy, Pandas and Matplotlib work as soon as they are installed in that environment.

### The bridge (both ways)
- From Python: `lab.get('A')`, `lab.set('A', [[1,2],[3,4]])`, `lab.eval('B = A*2')`, `lab.call('det', A)`, `lab.run('script.m')`.
- From the Lab: `py.eval('...')`, `py.exec('...')`, `py.call('math.sqrt', 2)`, `py.run('file.py')`, `py.set('x', v)`, `py.get('x')`.
- Numbers, vectors, matrices (NumPy arrays when NumPy is installed, nested lists otherwise), complex numbers, text, structs (dicts), cells (lists), tables (pandas DataFrames when pandas is installed) all cross unchanged. Buttons "Send to Lab" and "Get from Lab" do the same by hand. Printed output of Python code started from a Lab script appears in the Lab's command window.

### What is and is not in this release
| Tier | Delivered | Not yet |
|---|---|---|
| Basic | all of the list: arithmetic, complex, matrices, scripts, functions, debugger, workspace management, 2-D plots, import/export, root finding, integration, differentiation, curve fitting | HDF5 files (use `h5py` from the Python side) |
| Intermediate | 3-D surface/mesh, contour, quiver, subplots, live plot updates, pan/zoom, ODE solvers incl. stiff, FFT, filtering, convolution, interpolation, least squares, distributions, t-tests, descriptive statistics | block-diagram / Simulink-style simulation, constrained optimisation (`fmincon`), many more tests |
| Advanced | the Python side gives you any package (SciPy, GPU libraries ...) | PDE and FEM tools, control-systems toolbox (Bode, root locus, PID design), sparse solvers, JIT/threads/GPU inside the Lab language, batch parameter-study runner, standalone executable packaging |
Planned next: the rest of Intermediate (block diagrams, `fmincon`), then the Advanced tier.

### Honest limits
- The Lab engine is pure Python: fine for hundreds of rows, slow for million-element loops (move heavy work to NumPy on the Python side).
- Struct arrays (`s(2).a`) and N-dimensional arrays are not supported (use cells of structs, and 2-D matrices). Strings are text rows, not char matrices; log-scale axes are not drawn yet.
- Tested on Linux only (virtual display); Windows and macOS behaviour is untested.
