"""Functions that let Lab code use Python:  py.eval('...')  py.exec('...')  py.call('math.sqrt', 2)  py.run('file.py')  py.set('x', v)  py.get('x')."""
import os

from vibesimulation.workspaces.lab.core import convert as CV
from vibesimulation.workspaces.lab.core.interp import REG
from vibesimulation.workspaces.lab.core.values import LabError
from vibesimulation.workspaces.pybridge.service import PyError, get_service


def svc(it):
    s = get_service()
    if s.lab is None: s.lab = it
    return s


def req(it, op, **kw):
    s = svc(it); prev = s.lab; s.lab = it                 # requests that Python code makes while this call is running go to the Lab that made the call
    try: return s.request(op, cancel=lambda: it.stop, **kw)
    except PyError as e: raise LabError("Python: " + str(e).strip().split("\n")[-1] if "\n" not in str(e).strip() else "Python error:\n" + str(e).strip())
    finally: s.lab = prev


def text(v, what):
    if isinstance(v, str): return v
    raise LabError(f"py: {what} must be text")


def py_eval(it, a, n): return CV.from_wire(req(it, "eval", expr=text(a[0], "the expression")))
def py_exec(it, a, n): req(it, "exec", code=text(a[0], "the code"), filename="<lab>")
def py_run(it, a, n):
    p = text(a[0], "the file name"); base = it.state.get("cwd")
    full = p if os.path.isabs(p) or not base else os.path.join(base, p)
    if not os.path.exists(full): raise LabError(f"py.run: cannot find {p}")
    req(it, "run_file", path=full)
def py_call(it, a, n):
    name = text(a[0], "the function name"); r = req(it, "call", name=name, args=[CV.to_wire(x) for x in a[1:]], nargout=max(n, 1))
    return tuple(CV.from_wire(x) for x in r) if n > 1 and isinstance(r, list) else CV.from_wire(r)
def py_set(it, a, n): req(it, "set", name=text(a[0], "the variable name"), value=CV.to_wire(a[1]))
def py_get(it, a, n): return CV.from_wire(req(it, "get", name=text(a[0], "the variable name")))
def py_restart(it, a, n): svc(it).restart()
def py_status(it, a, n): s = svc(it); return f"running (Python {s.info.get('version', '?')})" if s.running() else "not started"


for _n, _f in (("py.eval", py_eval), ("py.exec", py_exec), ("py.run", py_run), ("py.call", py_call), ("py.set", py_set), ("py.get", py_get), ("py.restart", py_restart), ("py.status", py_status),
               ("pyeval", py_eval), ("pyexec", py_exec), ("pyrun", py_run), ("pycall", py_call)):
    REG[_n] = _f
