"""Python library management without any window: a catalogue of common libraries, what is installed in a chosen interpreter, whether a library fits that
interpreter (Python version and the libraries already there) and the pip commands to install, upgrade or remove it. Used by Settings > Python Libraries.
Everything that needs the network (PyPI lookups, pip) is a separate function that raises PkgError with a plain message when it fails."""
import json
import re
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class PkgError(Exception): pass


# (category, pip name, one-line description, min Python, first Python it does NOT support or None)
# The version limits are the well-known ones of the latest releases; the real check is "Check compatibility" (pip's own dry run) and the PyPI "requires_python" lookup.
CATALOG = (
    ("Maths & science", "numpy", "Arrays and fast numerical maths", (3, 9), None),
    ("Maths & science", "scipy", "Scientific algorithms: integration, optimisation, signal, statistics", (3, 10), None),
    ("Maths & science", "sympy", "Symbolic maths: algebra, calculus, equation solving", (3, 9), None),
    ("Maths & science", "mpmath", "Arbitrary-precision numbers", (3, 8), None),
    ("Maths & science", "networkx", "Graphs and networks", (3, 10), None),
    ("Maths & science", "statsmodels", "Statistical models and tests", (3, 9), None),
    ("Data", "pandas", "Tables and time series", (3, 9), None),
    ("Data", "polars", "Fast data frames", (3, 9), None),
    ("Data", "openpyxl", "Read and write Excel files", (3, 8), None),
    ("Data", "h5py", "HDF5 files (MATLAB v7.3 .mat files too)", (3, 9), None),
    ("Plotting", "matplotlib", "Plots and figures", (3, 9), None),
    ("Plotting", "plotly", "Interactive charts", (3, 8), None),
    ("Plotting", "seaborn", "Statistical plots on top of matplotlib", (3, 9), None),
    ("Machine learning", "scikit-learn", "Classical machine learning", (3, 9), None),
    ("Machine learning", "torch", "PyTorch deep learning", (3, 9), (3, 14)),
    ("Machine learning", "tensorflow", "TensorFlow deep learning", (3, 9), (3, 13)),
    ("Machine learning", "keras", "High-level neural network API", (3, 9), None),
    ("Machine learning", "xgboost", "Gradient boosting", (3, 8), None),
    ("Machine learning", "jax", "Array maths with automatic differentiation", (3, 10), None),
    ("Engineering & hardware", "pyserial", "Talk to boards over a serial port", (3, 7), None),
    ("Engineering & hardware", "cocotb", "Test Verilog/VHDL designs from Python", (3, 7), None),
    ("Engineering & hardware", "control", "Control-systems analysis (transfer functions, Bode)", (3, 10), None),
    ("Engineering & hardware", "pyspice", "Circuit simulation with ngspice", (3, 8), None),
    ("Code quality", "pytest", "Testing", (3, 8), None),
    ("Code quality", "black", "Code formatter", (3, 8), None),
    ("Code quality", "ruff", "Very fast linter and formatter", (3, 7), None),
    ("Code quality", "mypy", "Static type checker", (3, 8), None),
    ("Code quality", "pylint", "Linter", (3, 9), None),
    ("Tools", "jupyterlab", "Notebooks in the browser", (3, 8), None),
    ("Tools", "requests", "HTTP requests", (3, 8), None),
    ("Tools", "pillow", "Images", (3, 8), None),
    ("Tools", "pyyaml", "YAML files", (3, 8), None),
    ("Tools", "rich", "Coloured, formatted terminal output", (3, 8), None),
)
CATEGORIES = tuple(dict.fromkeys(c[0] for c in CATALOG))


def norm(name): return re.sub(r"[-_.]+", "-", name.strip()).lower()


# ---------------------------------------------------------------- the interpreter
_INFO = {}


def interpreter_info(python):
    """{'version': (3, 12, 3), 'platform': 'linux', 'pip': '24.0' or ''} for an interpreter path (cached). Raises PkgError when it cannot be run."""
    if python in _INFO: return _INFO[python]
    code = "import sys,json\ntry:\n import pip; p=pip.__version__\nexcept Exception: p=''\nprint(json.dumps([list(sys.version_info[:3]), sys.platform, p]))"
    try: r = subprocess.run([python, "-c", code], capture_output=True, text=True, timeout=20, creationflags=NO_WINDOW)
    except (OSError, subprocess.SubprocessError) as e: raise PkgError(f"Cannot run {python}: {e}")
    try: v, plat, pip = json.loads(r.stdout.strip().split("\n")[-1])
    except (ValueError, IndexError): raise PkgError(f"{python} did not answer like Python: {(r.stderr or r.stdout)[-200:]}")
    _INFO[python] = {"version": tuple(v), "platform": plat, "pip": pip}; return _INFO[python]


def version_text(v): return ".".join(str(x) for x in v)


# ---------------------------------------------------------------- compatibility
def _vtuple(s):
    out = []
    for p in re.split(r"[.]", s.strip()):
        m = re.match(r"\d+", p)
        if not m: break
        out.append(int(m.group(0)))
    return tuple(out)


def python_allowed(requires, version):
    """Does a PyPI 'requires_python' string (">=3.9,<3.13") allow this interpreter version? Empty means yes."""
    if not requires: return True
    for part in requires.split(","):
        part = part.strip()
        m = re.match(r"(>=|<=|==|!=|~=|>|<)\s*([\d.*]+)", part)
        if not m: continue
        op, ver = m.groups(); wild = ver.endswith(".*"); t = _vtuple(ver.replace(".*", "")); v = tuple(version[:max(len(t), 1)]) if wild or op in ("==", "!=") else tuple(version)
        if op == ">=": ok = tuple(version) >= t
        elif op == ">": ok = tuple(version) > t
        elif op == "<=": ok = tuple(version[:len(t)]) <= t
        elif op == "<": ok = tuple(version[:len(t)]) < t
        elif op == "==": ok = v == t[:len(v)] if wild else tuple(version[:len(t)]) == t
        elif op == "!=": ok = not (v == t[:len(v)] if wild else tuple(version[:len(t)]) == t)
        else: ok = tuple(version) >= t and tuple(version[:max(1, len(t) - 1)]) == t[:max(1, len(t) - 1)]       # ~=
        if not ok: return False
    return True


def entry_fits(entry, version):
    """('ok' | 'no', why) for a CATALOG entry on a Python version (the catalogue's own limits)."""
    lo, hi = entry[3], entry[4]
    if tuple(version[:2]) < lo: return "no", f"needs Python {version_text(lo)} or newer (this is {version_text(version)})"
    if hi and tuple(version[:2]) >= hi: return "no", f"does not support Python {version_text(hi)} or newer yet (this is {version_text(version)})"
    return "ok", ""


# ---------------------------------------------------------------- pip
def pip_args(settings=None):
    """Extra pip options from the app's settings: index URL, extra index URL, proxy, --user, timeout."""
    s = settings or {}; a = []
    if s.get("pip_index"): a += ["--index-url", s["pip_index"]]
    if s.get("pip_extra_index"): a += ["--extra-index-url", s["pip_extra_index"]]
    if s.get("pip_proxy"): a += ["--proxy", s["pip_proxy"]]
    if s.get("pip_user"): a += ["--user"]
    return a


def clean_specs(specs):
    """Library names/specs for pip, refused when one could be read by pip as an option (a name starting with '-', e.g. --index-url=...) or holds a line break."""
    out = []
    for s in specs:
        s = str(s).strip()
        if not s or s.startswith("-") or any(c in s for c in "\n\r\0"): raise PkgError(f"“{s[:60]}” is not a library name pip should be given")
        out.append(s)
    return out


def install_args(specs, upgrade=False): return ["install"] + (["--upgrade"] if upgrade else []) + ["--"] + clean_specs(specs)
def uninstall_args(specs): return ["uninstall", "-y", "--"] + clean_specs(specs)


def pip_command(python, args, settings=None, install=False):
    """The full command line; index/proxy options only for commands that use the network."""
    return [python, "-m", "pip", "--disable-pip-version-check"] + args + (pip_args(settings) if install else [])


def run_pip(python, args, settings=None, install=False, timeout=600, on_line=None):
    """Run pip and return (exit code, all output). on_line(text) is called for each line while it runs (for a live log)."""
    cmd = pip_command(python, args, settings, install); out = []
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, creationflags=NO_WINDOW)
    except OSError as e: raise PkgError(f"Cannot run pip: {e}")
    timer = threading.Timer(timeout, p.kill); timer.daemon = True; timer.start()      # a pip that hangs without printing is stopped too
    try:
        for line in p.stdout:
            out.append(line)
            if on_line: on_line(line)
        p.wait()
    finally: timer.cancel(); p.stdout.close()
    if p.returncode and p.returncode < 0 and not out: raise PkgError("pip took too long and was stopped")
    return p.returncode, "".join(out)


def installed(python):
    """{normalised name: version} for the interpreter."""
    code, out = run_pip(python, ["list", "--format=json"])
    if code != 0: raise PkgError("pip list failed: " + out[-300:])
    try: return {norm(r["name"]): r["version"] for r in json.loads(out[out.index("["):])}
    except (ValueError, KeyError): raise PkgError("could not read pip's list")


def outdated(python, settings=None):
    """{normalised name: (installed, latest)} of libraries that have a newer release (needs the network)."""
    code, out = run_pip(python, ["list", "--outdated", "--format=json"] + pip_args(settings))
    if code != 0: raise PkgError("could not check for newer versions: " + out[-300:])
    try: return {norm(r["name"]): (r["version"], r["latest_version"]) for r in json.loads(out[out.index("["):])}
    except (ValueError, KeyError): return {}


def dry_run(python, specs, settings=None, upgrade=False):
    """Ask pip what installing `specs` would do, without doing it (pip 22.2 or newer). Returns {'ok': bool, 'plan': [(name, version)], 'message': text}.
    A conflict with libraries already installed shows up as ok=False with pip's own explanation."""
    if not specs: return {"ok": True, "plan": [], "message": "nothing to check"}
    info = interpreter_info(python)
    if info["pip"] and _vtuple(info["pip"]) < (22, 2): return {"ok": None, "plan": [], "message": f"pip {info['pip']} is too old for a dry run (needs 22.2); upgrade pip first"}
    args = ["install", "--dry-run", "--quiet", "--report", "-"] + (["--upgrade"] if upgrade else []) + ["--"] + clean_specs(specs)
    code, out = run_pip(python, args, settings, install=True, timeout=300)
    plan = []
    if code == 0:
        try:
            rep = json.loads(out[out.index("{"):out.rindex("}") + 1])
            plan = [(i["metadata"]["name"], i["metadata"]["version"]) for i in rep.get("install", [])]
        except (ValueError, KeyError): pass
        return {"ok": True, "plan": plan, "message": "no conflicts" + (f"; would install {len(plan)} package(s)" if plan else "; everything is already installed")}
    msg = [l for l in out.strip().split("\n") if l.strip() and not l.startswith("WARNING")]
    return {"ok": False, "plan": [], "message": "\n".join(msg[-6:]) or "pip refused"}


def pypi_info(name, timeout=8):
    """Latest release data from PyPI: {'name', 'version', 'summary', 'requires_python', 'home'}. Raises PkgError offline or when the name does not exist."""
    url = "https://pypi.org/pypi/" + urllib.parse.quote(name.strip(), safe="") + "/json"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "VibeSimulation"}), timeout=timeout) as r: d = json.loads(r.read().decode("utf-8"))  # nosec B310 (the address is always https://pypi.org/)
    except urllib.error.HTTPError as e: raise PkgError(f"“{name}” was not found on PyPI" if e.code == 404 else f"PyPI answered {e.code}")
    except (urllib.error.URLError, OSError, ValueError) as e: raise PkgError(f"Could not reach PyPI: {getattr(e, 'reason', e)}")
    i = d.get("info", {})
    return {"name": i.get("name", name), "version": i.get("version", ""), "summary": i.get("summary") or "", "requires_python": i.get("requires_python") or "", "home": i.get("home_page") or (i.get("project_urls") or {}).get("Homepage", "")}


def check_online(name, version):
    """('ok'|'no', why) from PyPI's own 'requires_python' for the latest release."""
    d = pypi_info(name)
    if python_allowed(d["requires_python"], version): return "ok", f"{d['name']} {d['version']}: " + (f"works with Python {version_text(version)} (requires {d['requires_python']})" if d["requires_python"] else "no Python limit")
    return "no", f"{d['name']} {d['version']} requires Python {d['requires_python']}; this interpreter is {version_text(version)}"


def parse_requirements(text):
    """Library specs from a requirements.txt: comments, blank lines, -r/-e/option lines and environment markers' text are dropped."""
    out = []
    for ln in text.split("\n"):
        ln = ln.split(" #")[0].strip()
        if not ln or ln.startswith(("#", "-")): continue
        out.append(ln)
    return out


def freeze_text(python):
    code, out = run_pip(python, ["freeze"])
    if code != 0: raise PkgError("pip freeze failed")
    return out


def rows(python, settings=None, filt="", category=""):
    """Rows for the library list: (category, name, description, installed version or '', fits, why). `fits` is 'ok' / 'no'."""
    info = interpreter_info(python); have = installed(python); out = []
    for e in CATALOG:
        if category and e[0] != category: continue
        if filt and filt.lower() not in (e[1] + " " + e[2]).lower(): continue
        fits, why = entry_fits(e, info["version"]); out.append((e[0], e[1], e[2], have.get(norm(e[1]), ""), fits, why))
    return out


if __name__ == "__main__":
    print(interpreter_info(sys.executable))
