"""Moving values between the Lab and other worlds: JSON text (plain and tagged for the Python bridge), CSV/Markdown tables, MAT-files."""
import math
import struct
import zlib

from .values import Cell, Handle, LabError, Mat, Struct, Table, boolean


# ---------- tagged JSON (the bridge protocol): lossless round trip
def to_wire(v):
    if isinstance(v, Mat):
        if v.is_scalar:
            x = v.d[0]
            if v.kind == "logical": return bool(x)
            return _num(x)
        return {"__matrix__": [[_num(x) for x in row] for row in v.to_rows()], "kind": v.kind, "shape": [v.r, v.c]}
    if isinstance(v, str): return v
    if isinstance(v, Struct): return {"__struct__": {k: to_wire(x) for k, x in v.f.items()}}
    if isinstance(v, Cell): return {"__cell__": [to_wire(x) for x in v.d], "shape": [v.r, v.c]}
    if isinstance(v, Table): return {"__table__": {"names": list(v.names), "cols": {k: [to_wire(x) if not isinstance(x, (int, float, str)) else x for x in c] for k, c in v.cols.items()}}}
    if isinstance(v, Handle): return {"__handle__": v.text or v.name}
    return str(v)


def _num(x):
    if isinstance(x, complex): return {"__complex__": [x.real, x.imag]}
    if x != x: return {"__nan__": 1}
    if x in (math.inf, -math.inf): return {"__inf__": 1 if x > 0 else -1}
    return x


def _unnum(x):
    if isinstance(x, dict):
        if "__complex__" in x: return complex(*x["__complex__"])
        if "__nan__" in x: return math.nan
        if "__inf__" in x: return math.inf * x["__inf__"]
    if isinstance(x, bool): return 1.0 if x else 0.0
    return float(x)


def from_wire(j):
    if isinstance(j, bool): return boolean(j)
    if isinstance(j, (int, float)): return Mat.scalar(float(j))
    if isinstance(j, str): return j
    if j is None: return Mat(0, 0, [])
    if isinstance(j, list):                                       # a bare list: a row vector of numbers, a matrix of lists, or a cell
        if not j: return Mat(0, 0, [])
        if all(isinstance(x, (int, float, bool)) for x in j): return Mat.row([float(x) for x in j])
        if all(isinstance(x, list) and all(isinstance(y, (int, float, bool)) for y in x) for x in j) and len({len(x) for x in j}) == 1: return Mat.rows([[float(y) for y in x] for x in j])
        return Cell([from_wire(x) for x in j])
    if isinstance(j, dict):
        if "__matrix__" in j:
            rows = j["__matrix__"]; return Mat.rows([[_unnum(x) for x in r] for r in rows], j.get("kind", "double")) if rows else Mat(*(j.get("shape", [0, 0])), [])
        if "__complex__" in j: return Mat.scalar(complex(*j["__complex__"]))
        if "__nan__" in j: return Mat.scalar(math.nan)
        if "__inf__" in j: return Mat.scalar(math.inf * j["__inf__"])
        if "__struct__" in j: return Struct({k: from_wire(x) for k, x in j["__struct__"].items()})
        if "__cell__" in j: sh = j.get("shape"); return Cell([from_wire(x) for x in j["__cell__"]], *(sh if sh else (None, None)))
        if "__table__" in j:
            t = j["__table__"]; return Table(t["names"], {k: [x if isinstance(x, str) else float(x) if isinstance(x, (int, float)) else _unnum(x) for x in c] for k, c in t["cols"].items()})
        if "__handle__" in j: return Handle(None, None, None, j["__handle__"], "@" + str(j["__handle__"]))
        return Struct({k: from_wire(x) for k, x in j.items()})
    raise LabError(f"cannot convert {type(j).__name__} to a Lab value")


# ---------- plain JSON like MATLAB's jsonencode / jsondecode
def plain(v):
    if isinstance(v, Mat):
        def f(x):
            x = x.real if isinstance(x, complex) else x
            return None if x != x or abs(x) == math.inf else (bool(x) if v.kind == "logical" else (int(x) if x == int(x) and abs(x) < 1e15 else x))
        if v.is_scalar: return f(v.d[0])
        if v.r == 1 or v.c == 1: return [f(x) for x in v.d]
        return [[f(x) for x in row] for row in v.to_rows()]
    if isinstance(v, str): return v
    if isinstance(v, Struct): return {k: plain(x) for k, x in v.f.items()}
    if isinstance(v, Cell): return [plain(x) for x in v.d]
    if isinstance(v, Table): return [{n: plain(c[i]) if not isinstance(c[i], (int, float, str)) else c[i] for n in v.names for c in [v.cols[n]]} for i in range(v.height)]
    return str(v)


def unplain(j):
    if isinstance(j, bool): return boolean(j)
    if isinstance(j, (int, float)): return Mat.scalar(float(j))
    if isinstance(j, str): return j
    if j is None: return Mat(0, 0, [])
    if isinstance(j, dict): return Struct({k: unplain(x) for k, x in j.items()})
    if isinstance(j, list):
        if not j: return Mat(0, 0, [])
        if all(isinstance(x, (int, float)) and not isinstance(x, bool) or x is None for x in j): return Mat.col([math.nan if x is None else float(x) for x in j])
        if all(isinstance(x, list) and x and all(isinstance(y, (int, float)) and not isinstance(y, bool) for y in x) for x in j) and len({len(x) for x in j}) == 1: return Mat.rows([[float(y) for y in x] for x in j])
        if all(isinstance(x, bool) for x in j): return Mat.col([1.0 if x else 0.0 for x in j], "logical")
        return Cell([unplain(x) for x in j], len(j), 1)
    raise LabError("unsupported JSON value")


# ---------- delimited text and markdown tables
def parse_numbers(text, delim=None):
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(("%", "#")): continue
        parts = [p.strip() for p in (line.split(delim) if delim else line.replace(",", " ").replace(";", " ").replace("\t", " ").split())]
        try: rows.append([float(p) if p else math.nan for p in parts])
        except ValueError: return None
    return rows


def md_rows(text):
    rows = []
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("|"): continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(set(c) <= set("-: ") and c for c in cells): continue
        rows.append(cells)
    return rows


def read_table_text(text, kind):
    if kind == "md": rows = md_rows(text)
    else:
        import csv, io
        sample = text[:2000]; delim = "\t" if sample.count("\t") > sample.count(",") else ";" if sample.count(";") > sample.count(",") else ","
        rows = [r for r in csv.reader(io.StringIO(text), delimiter=delim) if r]
    return rows


def table_from_rows(rows, header=True):
    if not rows: return Table([], {})
    names = [(h.strip() or f"Var{k + 1}") for k, h in enumerate(rows[0])] if header else [f"Var{k + 1}" for k in range(len(rows[0]))]
    names = [n if n.isidentifier() else "".join(c if c.isalnum() or c == "_" else "_" for c in n) or "Var" for n in names]
    body = rows[1:] if header else rows; cols = {}
    for k, n in enumerate(names):
        raw = [r[k] if k < len(r) else "" for r in body]
        try: cols[n] = [float(x) if x.strip() != "" else math.nan for x in raw]
        except ValueError: cols[n] = [x for x in raw]
    return Table(names, cols)


def fmt_cell(x):
    if isinstance(x, str): return x
    if isinstance(x, complex): return f"{x.real:g}{x.imag:+g}i"
    return repr(float(x)) if x != int(x) or abs(x) > 1e15 else str(int(x)) if x == x and abs(x) != math.inf else str(x)


def to_csv(m, header=None, delim=","):
    lines = [delim.join(header)] if header else []
    for row in m.to_rows(): lines.append(delim.join(fmt_cell(x) for x in row))
    return "\n".join(lines) + "\n"


def table_to_csv(t, delim=","):
    lines = [delim.join(t.names)]
    for i in range(t.height): lines.append(delim.join(_q(fmt_cell(t.cols[n][i]), delim) for n in t.names))
    return "\n".join(lines) + "\n"


def _q(s, delim): return '"' + s.replace('"', '""') + '"' if delim in s or '"' in s else s


def md_table(header, rows):
    w = [max(len(h), *(len(r[k]) for r in rows)) if rows else len(h) for k, h in enumerate(header)]
    out = ["| " + " | ".join(h.ljust(w[k]) for k, h in enumerate(header)) + " |", "|" + "|".join("-" * (w[k] + 2) for k in range(len(header))) + "|"]
    for r in rows: out.append("| " + " | ".join(r[k].ljust(w[k]) for k in range(len(header))) + " |")
    return "\n".join(out) + "\n"


def mat_to_md(m): return md_table([f"c{k + 1}" for k in range(m.c)], [[fmt_cell(x) for x in row] for row in m.to_rows()])
def table_to_md(t): return md_table(list(t.names), [[fmt_cell(t.cols[n][i]) for n in t.names] for i in range(t.height)])


# ---------- MAT-file (level 5) for numbers, text, logical, structs and cells
def _pad(b): return b + b"\0" * (-len(b) % 8)
def _el(t, payload): return struct.pack("<II", t, len(payload)) + _pad(payload)


def _matrix_el(name, v):
    nm = name.encode()
    if isinstance(v, str):
        flags = _el(6, struct.pack("<II", 4, 0)); dims = _el(5, struct.pack("<ii", 1 if v else 0, len(v))); data = _el(4, b"".join(struct.pack("<H", ord(c) & 0xFFFF) for c in v))
        body = flags + dims + _el(1, nm) + data
    elif isinstance(v, Mat):
        cplx = v.is_complex; fl = (0x08 if cplx else 0) | (0x02 if v.kind == "logical" else 0)
        flags = _el(6, struct.pack("<II", 6 | (fl << 8), 0)); dims = _el(5, struct.pack("<ii", v.r, v.c))
        re = _el(9, b"".join(struct.pack("<d", (x.real if isinstance(x, complex) else x)) for x in v.d)); body = flags + dims + _el(1, nm) + re
        if cplx: body += _el(9, b"".join(struct.pack("<d", (x.imag if isinstance(x, complex) else 0.0)) for x in v.d))
    elif isinstance(v, Struct):
        keys = list(v.f); w = max([len(k) for k in keys] + [1]) + 1
        flags = _el(6, struct.pack("<II", 2, 0)); dims = _el(5, struct.pack("<ii", 1, 1)); fl = _el(5, struct.pack("<i", w)); names = _el(1, b"".join(k.encode().ljust(w, b"\0") for k in keys))
        body = flags + dims + _el(1, nm) + fl + names + b"".join(_matrix_el("", v.f[k]) for k in keys)
    elif isinstance(v, Cell):
        flags = _el(6, struct.pack("<II", 1, 0)); dims = _el(5, struct.pack("<ii", v.r, v.c)); body = flags + dims + _el(1, nm) + b"".join(_matrix_el("", x) for x in v.d)
    else: raise LabError("This kind of value cannot be saved in a MAT-file.")
    return _el(14, body)


def write_mat(path, items):
    head = b"MATLAB 5.0 MAT-file, written by VibeSimulation Lab".ljust(116, b" ") + b"\0" * 8 + struct.pack("<H", 0x0100) + b"IM"
    with open(path, "wb") as f: f.write(head + b"".join(_matrix_el(k, v) for k, v in items.items()))


def read_mat(path):
    data = open(path, "rb").read()
    if data[:8] == b"\x89HDF\r\n\x1a\n" or data[128:136] == b"\x89HDF\r\n\x1a\n" or b"MATLAB 7.3" in data[:116]:
        raise LabError("This is a MATLAB v7.3 (HDF5) file. HDF5 needs the h5py package: read it from the Python workspace with h5py and pass the data over with lab.set(...).")
    out = {}; pos = 128
    def elem(buf, p):
        t, n = struct.unpack_from("<II", buf, p)
        if t >> 16: return t & 0xFFFF, buf[p + 4:p + 4 + (t >> 16)], p + 8                 # small data element
        return t, buf[p + 8:p + 8 + n], p + 8 + n + (-n % 8)
    def array(body):
        p = 0; t, fl, p = elem(body, p); cls = struct.unpack_from("<I", fl, 0)[0] & 0xFF; flg = struct.unpack_from("<I", fl, 0)[0] >> 8
        t, dm, p = elem(body, p); dims = struct.unpack("<%di" % (len(dm) // 4), dm); t, nm, p = elem(body, p); name = nm.decode(errors="replace"); r, c = dims[0], dims[1] if len(dims) > 1 else 1
        if cls == 4:
            t, d, p = elem(body, p); fmt = {4: "<%dH", 16: "<%dH", 1: "%dB", 2: "%dB"}.get(t, "<%dH"); sz = struct.calcsize(fmt % 1); vals_ = struct.unpack(fmt % (len(d) // sz), d); s = "".join(chr(x) for x in vals_)
            return name, ("".join(s[i + j * r] for i in range(r) for j in range(c)) if r == 1 or c == 1 else s)
        if cls in (6, 7, 8, 9, 10, 11, 12, 13, 14, 15):
            def nums(p):
                t, d, p = elem(body, p); f = {1: "b", 2: "B", 3: "h", 4: "H", 5: "i", 6: "I", 7: "f", 9: "d", 12: "q", 13: "Q"}[t]; return list(struct.unpack("<%d%s" % (len(d) // struct.calcsize(f), f), d)), p
            re, p = nums(p); vals_ = [float(x) for x in re]
            if flg & 0x08: im, p = nums(p); vals_ = [complex(a_, b_) for a_, b_ in zip(re, im)]
            return name, Mat(r, c, vals_, "logical" if flg & 0x02 else "double")
        if cls == 2:
            t, fl_, p = elem(body, p); w = struct.unpack("<i", fl_)[0]; t, names, p = elem(body, p); keys = [names[i:i + w].split(b"\0")[0].decode() for i in range(0, len(names), w)]; s = Struct()
            for k in keys: t, sub, p = elem(body, p); s.f[k] = array(sub)[1]
            return name, s
        if cls == 1:
            items = []
            while p < len(body): t, sub, p = elem(body, p); items.append(array(sub)[1])
            return name, Cell(items, r, c)
        raise LabError(f"Unsupported MAT-file array class {cls}.")
    while pos + 8 <= len(data):
        t, body, pos = elem(data, pos)
        if t == 15: t, body, _ = elem(zlib.decompress(body), 0)
        if t == 14: n, v = array(body); out[n] = v
    return out
