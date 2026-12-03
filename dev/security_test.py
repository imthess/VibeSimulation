"""1.6.5: security and resource limits (no window): Lab array limit, XML guard, Python-engine token/memory limit/environment, library manager logic, activity-report auto-save."""
import json, os, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
fails = []; n = 0
def check(ok, what):
    global n; n += 1
    if not ok: fails.append(what); print("FAIL", what)

# ---- Lab: allocation limits are checked before memory is used
from vibesimulation.workspaces.lab.core.interp import Interp
from vibesimulation.workspaces.lab.core.values import LIMITS, LabError
def lab(src):
    it = Interp(lambda s: None)
    try: it.run_text(src); return None
    except LabError as e: return str(e)
for src in ("x = zeros(1e5,1e5);", "x = rand(1e4);", "x = ones(30000);", "x = eye(1e5);", "x = linspace(0,1,1e9);", "x = repmat(1:1000,1e4,1e3);", "s = repmat('a',1,1e10);", "x = cell(1e5,1e5);", "x = magic(1e5);", "x = primes(1e10);", "[a,b] = meshgrid(1:1e5);", "x = randperm(1e9);", "x = blanks(1e10);", "x = nan(1e5);", "x = true(1e5);"):
    e = lab(src); check(e is not None and "Out of memory" in e, f"Lab refuses {src}: {e}")
check(lab("x = zeros(1000,1000); y = rand(500); z = repmat(1:100, 100, 100);") is None, "normal sizes still work")
old = LIMITS["elements"]; LIMITS["elements"] = 1000
check("Out of memory" in (lab("x = zeros(40,40);") or ""), "the limit can be lowered (Settings)"); LIMITS["elements"] = old

# ---- XML guard
from vibesimulation.common import safexml
bomb = '<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;">]><project>&lol2;</project>'
try: safexml.fromstring(bomb); check(False, "entity declarations refused")
except ValueError: check(True, "entity declarations refused")
try: safexml.fromstring("<!doctype x><a/>"); check(False, "DOCTYPE refused")
except ValueError: check(True, "DOCTYPE refused")
check(safexml.fromstring("<project><a/></project>").tag == "project", "plain XML still parses")
from vibesimulation.workspaces.logisim.imports import logisim_in
try: logisim_in._read(bomb); check(False, ".circ import refuses the bomb")
except ValueError: check(True, ".circ import refuses the bomb")

# ---- Python engine: token not in the command line or the engine's environment, memory limit, environment settings
from vibesimulation.workspaces.pybridge.service import PyService
s = PyService(); s.python = sys.executable; s.opts = {"py_mem": "1500", "py_env": "VS_TEST=hello;BAD KEY=1", "py_pythonpath": "/tmp/vs_extra"}; out = []; s.sink = lambda t, tag: out.append(t)
try:
    s.start(); ps = subprocess.run(["ps", "-o", "args=", "-p", str(s.proc.pid)], capture_output=True, text=True).stdout
    check("VS_KERNEL_TOKEN" not in ps and len(ps.split()) <= 6 and not any(len(w) == 16 and all(c in "0123456789abcdef" for c in w) for w in ps.split()), f"token is not on the command line ({ps.strip()[:80]})")
    s.request("exec", code="import os, resource; print(os.environ.get('VS_TEST'), 'VS_KERNEL_TOKEN' in os.environ, os.environ.get('PYTHONPATH','')[:12], resource.getrlimit(resource.RLIMIT_AS)[0] >> 20)", filename="<t>"); time.sleep(.4)
    text = "".join(out); check("hello False /tmp/vs_extr 1500" in text, f"environment, PYTHONPATH and memory limit reach the engine: {text!r}")
    try: s.request("exec", code="x = bytearray(2 * 1024**3)", filename="<t>"); check(False, "a 2 GB allocation is stopped")
    except Exception as e: check("MemoryError" in str(e), "a 2 GB allocation is stopped with MemoryError")
    check(s.running(), "the engine survives a MemoryError")
finally: s.stop()
s2 = PyService(); s2.opts = {"py_mem": "off"}; check(s2.memory_limit_mb() == 0, "memory limit can be switched off"); s2.opts = {"py_mem": "2048"}; check(s2.memory_limit_mb() == 2048, "memory limit in MB")
s2.opts = {"py_mem": "auto"}; check(s2.memory_limit_mb() >= 1024 or not sys.platform.startswith("linux"), "auto limit is at least 1 GB on Linux")
import hmac; check(hmac.compare_digest("a", "a"), "constant-time token compare available")

# ---- library manager logic
from vibesimulation.workspaces.pybridge import pkgmanager as PM
for req, ver, want in ((">=3.9,<3.13", (3, 12, 3), True), (">=3.9,<3.13", (3, 13, 0), False), (">=3.10", (3, 9, 1), False), ("!=3.0.*,!=3.1.*,>=3.6", (3, 12, 0), True), ("~=3.8", (3, 12, 0), True), ("==3.11.*", (3, 12, 0), False), ("", (3, 12), True), ("<3.12", (3, 12, 1), False)):
    check(PM.python_allowed(req, ver) == want, f"requires_python {req!r} on {ver}")
tf = next(e for e in PM.CATALOG if e[1] == "tensorflow"); check(PM.entry_fits(tf, (3, 13, 1))[0] == "no" and PM.entry_fits(tf, (3, 12, 3))[0] == "ok" and PM.entry_fits(tf, (3, 8, 0))[0] == "no", "catalogue limits (tensorflow)")
check(len(PM.CATALOG) >= 30 and len(PM.CATEGORIES) >= 6 and len({e[1] for e in PM.CATALOG}) == len(PM.CATALOG), "catalogue has unique entries in several categories")
check(PM.parse_requirements("# c\nnumpy>=1.2 # x\n-r other\n\nscipy\n") == ["numpy>=1.2", "scipy"], "requirements.txt parsing")
check(PM.pip_args({"pip_index": "https://x/simple", "pip_proxy": "http://p:1", "pip_user": True}) == ["--index-url", "https://x/simple", "--proxy", "http://p:1", "--user"], "pip options from settings")
info = PM.interpreter_info(sys.executable); check(info["version"][0] == 3 and info["pip"], f"interpreter info {info}")
have = PM.installed(sys.executable); check("pip" in have and "pillow" in have, f"installed libraries are listed ({len(have)} found; a clean CI environment has only pip, pillow and this project)")
rows = PM.rows(sys.executable); check(len(rows) == len(PM.CATALOG) and all(r[4] in ("ok", "no") for r in rows), "catalogue rows with fit flags")
r = PM.dry_run(sys.executable, ["pip"]); check(r["ok"] is True, f"dry run of an installed library: {r}")
r = PM.dry_run(sys.executable, ["definitely-not-a-real-package-xyz-123"]); check(r["ok"] is False and r["message"], "dry run reports a missing library")

# ---- activity-report auto-save
from vibesimulation.workspaces.activity.export import autosave as AS
d = tempfile.mkdtemp(); cfg = {}
check(not AS.enabled(cfg) and not AS.enabled({"report_auto": True}) and not AS.enabled({"report_dir": d}), "off by default; needs the switch AND a folder")
cfg = {"report_auto": True, "report_dir": d, "report_format": "both", "report_keep": 2}
for _ in range(4): AS.save_now(cfg); time.sleep(1.1)
names = sorted(os.listdir(d)); check(len(names) == 4 and sum(x.endswith(".md") for x in names) == 2 and sum(x.endswith(".pdf") for x in names) == 2, f"keeps the newest 2 reports (md + pdf): {names}")
open(os.path.join(d, "mine.txt"), "w").write("x"); AS.prune(d, 1); check("mine.txt" in os.listdir(d), "other files in the folder are never touched")
check(not any(x.startswith(".tmp-report") for x in os.listdir(d)), "no temporary files left behind")
try: AS.folder({"report_dir": "relative/path"}); check(False, "relative path refused")
except AS.AutosaveError: check(True, "relative path refused")
try: AS.folder({"report_dir": "/proc/nope/x"}); check(False, "unwritable folder refused")
except AS.AutosaveError: check(True, "unwritable folder refused")
txt = open(os.path.join(d, [x for x in os.listdir(d) if x.endswith(".md")][0]), encoding="utf-8").read()
from vibesimulation.common import activity
activity.secret("sk-test-SECRETSECRET1234"); activity.log("net", "key sk-test-SECRETSECRET1234 used", "info"); AS.save_now(dict(cfg, report_format="md")); newest = sorted(f for f in os.listdir(d) if f.endswith(".md"))[-1]
check("SECRETSECRET" not in open(os.path.join(d, newest), encoding="utf-8").read(), "reports never contain API keys")
# ---- third review round: engine
import time as _t
s3 = PyService(); s3.python = sys.executable; s3.opts = {"py_mem": "auto"}; s3.cwd = "/no/such/folder"; check(s3.start_dir() is None, "a missing script folder falls back to the app's folder")
s3.opts = {"py_env": "VS_KERNEL_TOKEN=evil;OK_VAR=1"}; env3 = s3.environment("realtoken"); check(env3["VS_KERNEL_TOKEN"] == "realtoken" and env3.get("OK_VAR") == "1", "py_env cannot replace the engine's token")
check("VS_KERNEL_MEM_MB" not in PyService().environment("t"), "auto adds no address-space limit inside the engine")
if sys.platform.startswith("linux"):
    s4 = PyService(); s4.python = sys.executable; s4.opts = {"py_mem": "auto"}; out4 = []; s4.sink = lambda t, tag: out4.append(t)
    s4.memory_limit_mb = lambda: 300; s4.start(); pid4 = s4.proc.pid
    try: s4.request("exec", code="blob = bytearray(600 * 1024 * 1024)\nfor i in range(0, len(blob), 4096): blob[i] = 1\nimport time; time.sleep(30)", filename="<t>", timeout=40)
    except Exception as e: err4 = str(e)
    else: err4 = ""
    _t.sleep(1.5); check(s4.proc is None or s4.proc.poll() is not None, "the watchdog stops an engine that uses more than the limit"); check("more than the limit of 300 MB" in "".join(out4), "and says why")
    s4.stop(quiet=True)
s5 = PyService(); s5.python = sys.executable; s5.start()
try: s5.request("exec", code="import sys; sys.path.insert(0, '.')\nlab_big = list(range(5_000_001))", filename="<t>", timeout=60); r5 = s5.request("eval", expr="lab_big", timeout=60); big = False
except Exception as e: big = "at most 5,000,000" in str(e)
check(big, "a value too big to send to the Lab is refused with a clear message"); s5.stop(quiet=True)
# ---- second review round
from vibesimulation.common import safexml as SX
def refused(t):
    try: SX.fromstring(t); return False
    except ValueError: return True
check(refused("<!--" + "x" * 300000 + "--><!DOCTYPE a><a/>"), "DOCTYPE after 300 000 characters of padding is still refused")
check(refused("<!  entity x '1'><a/>") and refused("<!DocType a><a/>") and refused("<!DOCTYPE a>".encode("utf-16") + b"<a/>"), "spacing, case and UTF-16 spellings are refused")
check(SX.fromstring("<a><b/></a>").tag == "a", "ordinary XML still loads")
from vibesimulation.workspaces.pybridge import pkgmanager as PMG
for bad in ("--index-url=http://evil.example/simple", "-r x.txt", "numpy\n--index-url x", "  "):
    try: PMG.clean_specs([bad]); check(False, f"pip option accepted: {bad!r}")
    except PMG.PkgError: check(True, "")
check(PMG.install_args(["numpy", "pandas>=2"], True) == ["install", "--upgrade", "--", "numpy", "pandas>=2"], "install arguments put -- before the names")
check(PMG.uninstall_args(["numpy"]) == ["uninstall", "-y", "--", "numpy"], "uninstall arguments put -- before the names")
import sys as _s; t0 = __import__("time").time(); code, out = PMG.run_pip(_s.executable, ["--version"]); check(code == 0 and "pip" in out and __import__("time").time() - t0 < 30, "run_pip still runs pip")
print("security_test:", "ALL OK" if not fails else f"{len(fails)} failed", f"({n} checks)"); sys.exit(1 if fails else 0)
