"""The Python engine that VibeSimulation starts as a separate process (so a crash or an endless loop never takes the app down).
It talks to the app over a local socket with one JSON message per line, and gives the user's code a module called `lab` to reach the Lab workspace.
Run as:  python kernel.py PORT   (the token is in the environment variable VS_KERNEL_TOKEN)"""
import builtins
import importlib
import json
import math
import socket
import sys
import traceback

G = {"__name__": "__main__", "__builtins__": builtins}
sock = rfile = None
next_id = [1000000]


def send(msg):
    sock.sendall((json.dumps(msg, allow_nan=True) + "\n").encode("utf-8"))


# ---------- values
def _np():
    try: return importlib.import_module("numpy")
    except Exception: return None


def _pd():
    try: return importlib.import_module("pandas")
    except Exception: return None


MAX_SEND = 5_000_000        # most numbers sent to the Lab in one value; a bigger array would need gigabytes as JSON and as a Lab matrix


def _too_big(n, what):
    if n > MAX_SEND: raise ValueError(f"This {what} has {n:,} numbers; at most {MAX_SEND:,} can be sent to the Lab at once. Send part of it (a slice or a summary).")


def to_wire(v):
    if v is None: return {"__matrix__": [], "kind": "double", "shape": [0, 0]}
    if isinstance(v, bool): return v
    if isinstance(v, (int, float)): return v
    if isinstance(v, complex): return {"__complex__": [v.real, v.imag]}
    if isinstance(v, str): return v
    if isinstance(v, dict): return {"__struct__": {str(k): to_wire(x) for k, x in v.items()}}
    pd = sys.modules.get("pandas")
    if pd is not None and isinstance(v, pd.DataFrame): return {"__table__": {"names": [str(c) for c in v.columns], "cols": {str(c): [x if isinstance(x, str) else (float(x) if isinstance(x, (int, float)) or hasattr(x, "__float__") else str(x)) for x in v[c].tolist()] for c in v.columns}}}
    if pd is not None and isinstance(v, pd.Series): return to_wire(v.to_numpy())
    np = sys.modules.get("numpy")
    if np is not None:
        if isinstance(v, np.generic): return to_wire(v.item())
        if isinstance(v, np.ndarray):
            if v.ndim == 0: return to_wire(v.item())
            _too_big(v.size, "array")
            kind = "logical" if v.dtype == bool else "double"
            rows = v.reshape(1, -1).tolist() if v.ndim == 1 else v.reshape(v.shape[0], -1).tolist()
            return {"__matrix__": [[to_wire(x) if isinstance(x, complex) else x for x in r] for r in rows], "kind": kind}
    if isinstance(v, (list, tuple, range)):
        v = list(v); _too_big(len(v), "list")
        if not v: return {"__matrix__": [], "kind": "double", "shape": [0, 0]}
        if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v): return v
        if all(isinstance(x, (list, tuple)) and all(isinstance(y, (int, float)) and not isinstance(y, bool) for y in x) for x in v) and len({len(x) for x in v}) == 1: return [list(x) for x in v]
        return {"__cell__": [to_wire(x) for x in v], "shape": [1, len(v)]}
    if hasattr(v, "tolist"): return to_wire(v.tolist())
    return str(v)


def from_wire(j):
    if isinstance(j, dict):
        if "__matrix__" in j:
            rows = [[_n(x) for x in r] for r in j["__matrix__"]]; np = _np()
            if np is not None:
                a = np.array(rows, dtype=bool if j.get("kind") == "logical" else (complex if any(isinstance(x, complex) for r in rows for x in r) else float))
                return a.reshape(j.get("shape", a.shape)) if not rows else a
            return rows
        if "__complex__" in j or "__nan__" in j or "__inf__" in j: return _n(j)
        if "__struct__" in j: return {k: from_wire(x) for k, x in j["__struct__"].items()}
        if "__cell__" in j: return [from_wire(x) for x in j["__cell__"]]
        if "__table__" in j:
            t = j["__table__"]; cols = {k: [_n(x) if isinstance(x, dict) else x for x in c] for k, c in t["cols"].items()}; pd = _pd()
            return pd.DataFrame(cols) if pd is not None else cols
        if "__handle__" in j: return "@" + str(j["__handle__"])
        return {k: from_wire(x) for k, x in j.items()}
    if isinstance(j, list): return [from_wire(x) for x in j]
    return j


def _n(x):
    if isinstance(x, dict):
        if "__complex__" in x: return complex(*x["__complex__"])
        if "__nan__" in x: return math.nan
        if "__inf__" in x: return math.inf * x["__inf__"]
    return x


# ---------- talking to the app (the `lab` module)
def ask(op, **kw):
    next_id[0] += 1; i = next_id[0]; send(dict(kw, id=i, op=op)); return serve(i)


class Lab:
    """Reach the Lab workspace:  lab.get('A')  lab.set('A', [[1,2],[3,4]])  lab.eval('B = A*2')  lab.call('det', A)  lab.run('script.m')  lab.vars()"""
    def get(self, name): return from_wire(ask("lab.get", name=name))
    def set(self, name, value): ask("lab.set", name=name, value=to_wire(value))
    def eval(self, code): return ask("lab.eval", code=code)
    def call(self, name, *args, nargout=1):
        r = ask("lab.call", name=name, args=[to_wire(a) for a in args], nargout=nargout)
        return from_wire(r) if nargout <= 1 else tuple(from_wire(x) for x in r)
    def run(self, path): return ask("lab.run", path=path)
    def vars(self): return ask("lab.vars")
    def plot(self, *a): raise NotImplementedError("Draw plots from Lab:  lab.eval(\"plot(...)\")")


lab = Lab()
G["lab"] = lab
_mod = type(sys)("lab"); _mod.__dict__.update({k: getattr(lab, k) for k in ("get", "set", "eval", "call", "run", "vars")}); sys.modules["lab"] = _mod; sys.modules["vibelab"] = _mod


class Out:
    def __init__(self, stream): self.stream = stream
    def write(self, s):
        if s: send({"op": "out", "stream": self.stream, "text": s})
        return len(s)
    def flush(self): pass
    def isatty(self): return False


# ---------- handling requests from the app
def handle(m):
    op = m["op"]; i = m.get("id")
    try:
        if op == "exec":
            fn = m.get("filename", "<editor>"); import linecache; src = m["code"]; linecache.cache[fn] = (len(src), None, src.splitlines(True), fn)
            code = compile(src, fn, "exec"); exec(code, G); r = None  # nosec B102 (running the user's code is this engine's job; it is a separate process)
        elif op == "eval":
            r = to_wire(eval(compile(m["expr"], "<eval>", "eval"), G))  # nosec B307
        elif op == "call":
            f = resolve(m["name"]); r = f(*[from_wire(a) for a in m.get("args", [])], **{k: from_wire(v) for k, v in m.get("kwargs", {}).items()})
            r = [to_wire(x) for x in r] if m.get("nargout", 1) > 1 and isinstance(r, (tuple, list)) else to_wire(r)
        elif op == "set": G[m["name"]] = from_wire(m["value"]); r = None
        elif op == "get":
            if m["name"] not in G: raise NameError(f"name '{m['name']}' is not defined in Python")
            r = to_wire(G[m["name"]])
        elif op == "vars": r = variables()
        elif op == "complete": r = complete(m["prefix"], m.get("imports", {}))
        elif op == "ping": r = "pong"
        elif op == "run_file":
            src = open(m["path"], encoding="utf-8").read(); exec(compile(src, m["path"], "exec"), G); r = None  # nosec B102
        else: raise ValueError("unknown request " + op)
        if i is not None: send({"id": i, "reply": r})
    except SystemExit:
        if i is not None: send({"id": i, "reply": None})
    except BaseException:
        tb = traceback.format_exc().split("\n"); keep = [l for l in tb if "kernel.py" not in l]
        # drop the frames that belong to this file; show the user's own
        msg = "\n".join(keep).strip()
        if i is not None: send({"id": i, "error": msg})


def resolve(name):
    parts = name.split("."); obj = G.get(parts[0])
    if obj is None:
        try: obj = importlib.import_module(parts[0])
        except Exception: obj = getattr(builtins, parts[0], None)
        if obj is None: raise NameError(f"name '{parts[0]}' is not defined")
    for p in parts[1:]:
        try: obj = getattr(obj, p)
        except AttributeError:
            try: obj = importlib.import_module(".".join(parts[:parts.index(p) + 1]))
            except Exception: raise AttributeError(f"'{name}' has no attribute '{p}'")
    return obj


def variables():
    out = []
    for k, v in sorted(G.items()):
        if k.startswith("_") or k in ("lab",) or isinstance(v, type(sys)) or callable(v) and getattr(v, "__module__", "") in ("builtins",): continue
        try:
            t = type(v).__name__; shape = getattr(v, "shape", None); size = str(tuple(shape)) if shape is not None else (str(len(v)) if hasattr(v, "__len__") and not isinstance(v, str) else "")
            pre = repr(v); pre = pre if len(pre) < 60 else pre[:57] + "..."
        except Exception: t, size, pre = type(v).__name__, "", "?"
        out.append([k, t, size, pre])
    return out


def complete(prefix, imports):
    base, _, last = prefix.rpartition(".")
    if not base:
        names = set(G) | set(dir(builtins)) | set(imports)
        return sorted(n for n in names if n.startswith(last) and not n.startswith("__"))[:80]
    try:
        head = base.split(".")[0]
        if head not in G and head in imports: G[head] = importlib.import_module(imports[head])
        obj = resolve(base)
        return sorted(n for n in dir(obj) if n.startswith(last) and (not n.startswith("_") or last.startswith("_")))[:80]
    except Exception: return []


def serve(want):
    """Read messages until the reply to request `want` arrives; handle requests from the app on the way (they may nest)."""
    while True:
        line = rfile.readline()
        if not line: raise SystemExit(0)
        m = json.loads(line)
        if "op" in m: handle(m); continue
        if m.get("id") == want:
            if "error" in m: raise RuntimeError(m["error"])
            return m.get("reply")


def limit_memory(mb):
    """Cap the engine's address space (Linux; other systems ignore it) so a runaway program stops with MemoryError instead of freezing the computer. Not available on Windows or macOS: ignored there."""
    try: mb = int(mb)
    except ValueError: return
    if mb <= 0: return
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (mb << 20, mb << 20))
    except (ImportError, ValueError, OSError): pass


def main():
    global sock, rfile
    import os
    port = int(sys.argv[1]); token = os.environ.pop("VS_KERNEL_TOKEN", None) or sys.argv[2]            # the token travels in the environment (a command line can be read by other users of the computer)
    limit_memory(os.environ.pop("VS_KERNEL_MEM_MB", ""))
    sock = socket.create_connection(("127.0.0.1", port)); rfile = sock.makefile("r", encoding="utf-8", newline="\n"); send({"op": "hello", "token": token, "version": sys.version.split()[0], "executable": sys.executable})
    sys.stdout, sys.stderr = Out("stdout"), Out("stderr")
    try: serve(None)
    except SystemExit: pass


if __name__ == "__main__": main()
