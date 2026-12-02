"""The Python engine seen from the app: starts and stops the kernel process (any interpreter or virtual environment), and carries requests both ways."""
import hmac
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time

KERNEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kernel.py")


class PyError(Exception): pass


def system_python():
    if not getattr(sys, "frozen", False): return sys.executable
    for n in ("python3", "python", "py"):
        p = shutil.which(n)
        if p: return p
    return sys.executable


def venv_python(folder):
    for rel in (("Scripts", "python.exe"), ("bin", "python3"), ("bin", "python")):
        p = os.path.join(folder, *rel)
        if os.path.exists(p): return p
    return None


def find_interpreters(cwd=None):
    """[(label, path)]: this Python, any virtual environments near the working folder, and Pythons on the PATH"""
    out, seen = [], set()
    def add(label, p):
        if p and os.path.exists(p) and os.path.realpath(p) not in seen: seen.add(os.path.realpath(p)); out.append((label, p))
    add("This app's Python", system_python())
    for base in filter(None, [cwd, os.getcwd(), os.path.expanduser("~")]):
        for name in (".venv", "venv", "env", ".env"):
            add(f"venv: {os.path.join(base, name)}", venv_python(os.path.join(base, name)))
    for n in ("python3", "python"): add(f"On PATH: {n}", shutil.which(n))
    return out


class PyService:
    def __init__(self):
        self.python = system_python(); self.proc = None; self.conn = None; self.rfile = None; self.lab = None; self.sink = lambda text, tag: None; self.cwd = None; self.opts = {}
        self.waiters, self.lock, self.next_id = {}, threading.Lock(), 0; self.info = {}; self.stopping = False; self.lab_lock = threading.RLock(); self.on_state = lambda: None

    # ---- life cycle
    def running(self): return self.proc is not None and self.proc.poll() is None and self.conn is not None

    def start(self):
        if self.running(): return
        self.stop(quiet=True)
        srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1); srv.settimeout(20); port = srv.getsockname()[1]; token = secrets.token_hex(8)
        env = self.environment(token)
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try: self.proc = subprocess.Popen([self.python, "-u", KERNEL, str(port)], cwd=self.start_dir(), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=flags)
        except OSError as e: srv.close(); raise PyError(f"Could not start Python ({self.python}): {e}")
        threading.Thread(target=self._drain, args=(self.proc,), daemon=True).start()
        threading.Thread(target=self._watch, args=(self.proc, self.memory_limit_mb()), daemon=True).start()
        try: conn, _ = srv.accept()
        except socket.timeout:
            self.stop(quiet=True); srv.close(); raise PyError("The Python engine did not start (is the interpreter valid?).")
        finally: srv.close()
        rf = conn.makefile("r", encoding="utf-8", newline="\n"); hello = json.loads(rf.readline() or "{}")
        if not hmac.compare_digest(str(hello.get("token", "")), token): conn.close(); self.stop(quiet=True); raise PyError("The Python engine did not identify itself.")
        self.conn, self.rfile, self.info, self.stopping = conn, rf, hello, False
        threading.Thread(target=self._read, args=(conn, rf), daemon=True).start(); self.on_state()

    def start_dir(self):
        """Working folder of the engine: Settings > Python > Working folder (script folder, home or the app's)."""
        where = self.opts.get("py_cwd", "script")
        if where == "home": return os.path.expanduser("~")
        if where == "script" and self.cwd and os.path.isdir(self.cwd): return self.cwd
        return None                         # the app's own folder (also when the script's folder no longer exists)

    def memory_limit_mb(self):
        """Settings > Python > Memory limit: 'auto' is half of the computer's memory (Linux), 'off', or a number of MB."""
        v = str(self.opts.get("py_mem", "auto")).lower()
        if v == "off": return 0
        if v.isdigit(): return int(v)
        try:
            with open("/proc/meminfo") as fh: total = int(fh.readline().split()[1]) // 1024
            return max(1024, total // 2) if sys.platform.startswith("linux") else 0
        except (OSError, ValueError, IndexError): return 0

    def explicit_limit_mb(self):
        """Only a number typed in Settings becomes an address-space limit inside the engine; 'auto' is watched from outside (see _watch), because libraries such as PyTorch reserve far more address space than they use."""
        v = str(self.opts.get("py_mem", "auto")).lower()
        return int(v) if v.isdigit() else 0

    def environment(self, token):
        env = dict(os.environ); env["PYTHONUNBUFFERED"] = "1"; env["PYTHONIOENCODING"] = "utf-8"; env["VS_KERNEL_TOKEN"] = token
        mem = self.explicit_limit_mb()
        if mem: env["VS_KERNEL_MEM_MB"] = str(mem)
        for part in str(self.opts.get("py_env", "")).split(";"):
            if "=" in part and part.split("=", 1)[0].strip().isidentifier() and not part.strip().upper().startswith("VS_KERNEL_"): k, v = part.split("=", 1); env[k.strip()] = v.strip()
        extra = str(self.opts.get("py_pythonpath", "")).strip()
        if extra: env["PYTHONPATH"] = extra + os.pathsep + env.get("PYTHONPATH", "")
        return env

    def stop(self, quiet=False):
        self.stopping = True; p, c = self.proc, self.conn; self.proc = self.conn = self.rfile = None
        for ev, box in list(self.waiters.values()): box["error"] = "The Python engine was stopped."; ev.set()
        if c:
            try: c.close()
            except OSError: pass
        if p and p.poll() is None:
            try: p.kill(); p.wait(2)
            except Exception: pass
        self.waiters.clear()
        if not quiet: self.on_state()

    def restart(self): self.stop(quiet=True); self.start()

    def _watch(self, proc, limit_mb, every=1.0):
        """Stop the engine when it really uses more than limit_mb of memory (Linux: its resident size from /proc). Used instead of a hard address-space limit for 'auto'."""
        if not limit_mb or not sys.platform.startswith("linux"): return
        path = f"/proc/{proc.pid}/status"
        while proc.poll() is None:
            time.sleep(every)
            try:
                with open(path) as fh: rss = next((int(l.split()[1]) // 1024 for l in fh if l.startswith("VmRSS:")), 0)
            except (OSError, ValueError): return
            if rss > limit_mb:
                self.sink(f"\nThe Python engine was stopped: it was using {rss:,} MB, more than the limit of {limit_mb:,} MB (Settings > Python > Memory limit).\n", "err")
                try: proc.kill()
                except OSError: pass
                return

    def _drain(self, proc):
        try:
            for line in iter(proc.stdout.readline, b""): self.sink(line.decode("utf-8", "replace"), "err")
        except Exception: pass

    # ---- messages
    def _send(self, msg):
        data = (json.dumps(msg, allow_nan=True) + "\n").encode("utf-8")
        try: self.conn.sendall(data)
        except (OSError, AttributeError): raise PyError("The Python engine is not running.")

    def _read(self, conn, rf):
        try:
            for line in rf:
                if not line.strip(): continue
                m = json.loads(line)
                if "op" in m:
                    if m["op"] == "out": self.sink(m["text"], "err" if m.get("stream") == "stderr" else "out")
                    else: threading.Thread(target=self._serve, args=(m,), daemon=True).start()
                elif m.get("id") in self.waiters:
                    ev, box = self.waiters.pop(m["id"]); box.update({k: v for k, v in m.items() if k in ("reply", "error")}); ev.set()
        except (OSError, ValueError): pass
        finally:
            if self.conn is conn:
                self.conn = None
                for ev, box in list(self.waiters.values()): box["error"] = "The Python engine stopped."; ev.set()
                self.waiters.clear(); self.on_state()

    def request(self, op, timeout=None, cancel=None, **kw):
        if not self.running(): self.start()
        with self.lock: self.next_id += 1; i = self.next_id
        ev, box = threading.Event(), {}; self.waiters[i] = (ev, box); self._send(dict(kw, op=op, id=i)); t0 = time.time()
        while not ev.wait(0.1):
            if cancel and cancel(): self.stop(quiet=True); self.on_state(); raise PyError("Stopped.")
            if timeout and time.time() - t0 > timeout: self.waiters.pop(i, None); raise PyError("The Python engine did not answer in time.")
            if self.proc is not None and self.proc.poll() is not None: raise PyError("The Python engine stopped.")
        if "error" in box: raise PyError(box["error"])
        return box.get("reply")

    # ---- requests from Python code into the Lab
    def _serve(self, m):
        i, op = m.get("id"), m["op"]; it = self.lab
        try:
            if it is None: raise RuntimeError("The Lab is not available.")
            from vibesimulation.workspaces.lab.core import convert as CV
            env = it.frames[0]["env"]
            if op == "lab.get":
                if m["name"] not in env: raise NameError(f"'{m['name']}' is not a variable in the Lab workspace")
                r = CV.to_wire(env[m["name"]])
            elif op == "lab.set": env[m["name"]] = CV.from_wire(m["value"]); r = None
            elif op in ("lab.eval", "lab.run"):
                src = m["code"] if op == "lab.eval" else open(m["path"], encoding="utf-8").read()
                it.run_nested(src, "python" if op == "lab.eval" else os.path.basename(m["path"])); r = None
            elif op == "lab.call":
                vals = it.call(m["name"], [CV.from_wire(a) for a in m.get("args", [])], max(1, int(m.get("nargout", 1))))
                r = CV.to_wire(vals[0]) if m.get("nargout", 1) <= 1 and vals else [CV.to_wire(v) for v in vals]
            elif op == "lab.vars":
                from vibesimulation.workspaces.lab.core.values import summary
                r = [[k, *summary(v)] for k, v in env.items() if not k.startswith("__")]
            else: raise ValueError("unknown request " + op)
            if i is not None: self._send({"id": i, "reply": r})
        except Exception as e:
            msg = getattr(e, "msg", None) or f"{type(e).__name__}: {e}"
            try: self._send({"id": i, "error": "Lab error: " + str(msg)})
            except PyError: pass


_SERVICE = None


def get_service():
    global _SERVICE
    if _SERVICE is None: _SERVICE = PyService()
    return _SERVICE
