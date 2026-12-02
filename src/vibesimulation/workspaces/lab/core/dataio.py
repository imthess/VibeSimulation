"""Files for the Lab: csv / text / markdown / json / mat reading and writing, save and load of the workspace, fopen-style text files."""
import json
import math
import os

from . import convert as CV
from .builtins import bi, text
from .interp import REG
from .ops import as_mat
from .values import Cell, LabError, Mat, Struct, Table


def path_of(it, p):
    p = text(p, "file name"); base = it.state.get("cwd")
    return p if os.path.isabs(p) or not base else os.path.join(base, p)


def read(it, p):
    full = path_of(it, p)
    try: return open(full, encoding="utf-8-sig").read()
    except OSError as e: raise LabError(f"Unable to read file '{p}': {e.strerror or e}.")


def write(it, p, s):
    full = path_of(it, p)
    try:
        with open(full, "w", encoding="utf-8", newline="\n") as f: f.write(s)
    except OSError as e: raise LabError(f"Unable to write file '{p}': {e.strerror or e}.")


def ext(p): return os.path.splitext(text(p))[1].lower().lstrip(".")


@bi("readmatrix", "csvread", "dlmread", "importdata")
def f_readmatrix(it, a, n):
    s = read(it, a[0]); k = ext(a[0])
    if k in ("md", "markdown"): rows = CV.md_rows(s)[1:]; rows = [[float(x) if x else math.nan for x in r] for r in rows]
    elif k == "json": return CV.unplain(json.loads(s))
    else:
        delim = "," if (k == "csv" or ("," in s.splitlines()[0] if s.strip() else False)) else None
        rows = CV.parse_numbers(s, delim)
        if rows is None:                                                          # a header line: skip it
            lines = s.splitlines(); rows = CV.parse_numbers("\n".join(lines[1:]), delim)
            if rows is None: raise LabError("The file has text where numbers are expected; use readtable for mixed data.")
    if not rows: return Mat(0, 0, [])
    w = max(len(r) for r in rows); return Mat.rows([r + [math.nan] * (w - len(r)) for r in rows])
@bi("readtable")
def f_readtable(it, a, n):
    k = ext(a[0]); s = read(it, a[0])
    if k == "json":
        j = json.loads(s)
        if isinstance(j, list) and j and isinstance(j[0], dict): names = list(j[0]); return Table(names, {c: [r.get(c) for r in j] for c in names})
        raise LabError("JSON for a table must be a list of objects.")
    return CV.table_from_rows(CV.read_table_text(s, "md" if k in ("md", "markdown") else "csv"))
@bi("csvwrite", "dlmwrite")
def f_csvwrite(it, a, n): return f_writematrix(it, [a[1], a[0]] + list(a[2:]), n)
@bi("writematrix")
def f_writematrix(it, a, n):
    m = as_mat(a[0]); k = ext(a[1])
    if k in ("md", "markdown"): write(it, a[1], CV.mat_to_md(m))
    elif k == "json": write(it, a[1], json.dumps(CV.plain(m)))
    else: write(it, a[1], CV.to_csv(m, delim=","))
@bi("writetable")
def f_writetable(it, a, n):
    t = a[0]
    if not isinstance(t, Table): raise LabError("writetable needs a table.")
    k = ext(a[1])
    if k in ("md", "markdown"): write(it, a[1], CV.table_to_md(t))
    elif k == "json": write(it, a[1], json.dumps(CV.plain(t), indent=1))
    else: write(it, a[1], CV.table_to_csv(t))
@bi("table")
def f_table(it, a, n):
    names = []; cols = {}
    for k, v in enumerate(a):
        nm = f"Var{k + 1}"; cols[nm] = list(as_mat(v).d) if not isinstance(v, Cell) else list(v.d); names.append(nm)
    return Table(names, cols)
@bi("array2table")
def f_array2table(it, a, n):
    m = as_mat(a[0]); names = [f"Var{k + 1}" for k in range(m.c)]
    if len(a) > 2 and isinstance(a[2], Cell): names = list(a[2].d)
    return Table(names, {nm: m.d[k * m.r:(k + 1) * m.r] for k, nm in enumerate(names)})
@bi("table2array")
def f_table2array(it, a, n):
    t = a[0]; return Mat(t.height, len(t.names), [x for nm in t.names for x in t.cols[nm]])
@bi("jsonencode")
def f_jsonencode(it, a, n): return json.dumps(CV.plain(a[0]))
@bi("jsondecode")
def f_jsondecode(it, a, n):
    try: return CV.unplain(json.loads(text(a[0])))
    except ValueError as e: raise LabError(f"Invalid JSON: {e}")
@bi("fileread")
def f_fileread(it, a, n): return read(it, a[0])
@bi("fopen")
def f_fopen(it, a, n):
    mode = text(a[1]) if len(a) > 1 else "r"; fp = path_of(it, a[0])
    try: h = open(fp, mode.replace("t", "") + ("" if "b" in mode else ""), encoding=None if "b" in mode else "utf-8", newline=None if "r" in mode else "\n")
    except OSError: return Mat.scalar(-1.0)
    files = it.state.setdefault("files", {}); fid = 3 + len(files)
    while fid in files: fid += 1
    files[fid] = h; return Mat.scalar(float(fid))
@bi("fclose")
def f_fclose(it, a, n):
    files = it.state.get("files", {})
    if a and isinstance(a[0], Mat) and a[0].n == 1 and int(a[0].d[0]) in files: files.pop(int(a[0].d[0])).close()
    elif a and a[0] == "all":
        for h in files.values(): h.close()
        files.clear()
    return Mat.scalar(0.0) if n else None
@bi("fgetl", "fgets")
def f_fgetl(it, a, n):
    h = it.state.get("files", {}).get(int(a[0].d[0]))
    if h is None: raise LabError("Invalid file identifier.")
    line = h.readline()
    return Mat.scalar(-1.0) if line == "" else line.rstrip("\r\n")
@bi("feof")
def f_feof(it, a, n):
    h = it.state.get("files", {}).get(int(a[0].d[0]))
    if h is None: raise LabError("Invalid file identifier.")
    pos = h.tell(); more = h.readline() != ""; h.seek(pos); return Mat.scalar(0.0 if more else 1.0, "logical")
_old_fprintf = REG["fprintf"]


def fprintf_file(it, a, n):
    if a and isinstance(a[0], Mat) and a[0].n == 1 and a[0].d[0] not in (1.0, 2.0) and len(a) > 1 and isinstance(a[1], str):
        h = it.state.get("files", {}).get(int(a[0].d[0]))
        if h is None: raise LabError("Invalid file identifier.")
        from .builtins import sprintf
        h.write(sprintf(a[1], a[2:])); return None
    return _old_fprintf(it, a, n)


REG["fprintf"] = fprintf_file


@bi("save")
def f_save(it, a, n):
    if not a: raise LabError("save needs a file name.")
    p = text(a[0]); names = [text(x) for x in a[1:] if isinstance(x, str) and not x.startswith("-")]; env = it.frames[-1]["env"]
    names = names or [k for k in env if not k.startswith("__")]
    items = {k: env[k] for k in names if k in env}
    for k in names:
        if k not in env: raise LabError(f"Variable '{k}' not found.")
    k = ext(p)
    if k == "mat": CV.write_mat(path_of(it, p), items)
    elif k == "json": write(it, p, json.dumps({kk: CV.to_wire(v) for kk, v in items.items()}, indent=1))
    elif k in ("h5", "hdf5"): raise LabError("HDF5 is not built in. Save as .mat or .json here, or use h5py from the Python workspace.")
    elif k in ("md", "markdown"): write(it, p, "\n".join(f"### {kk}\n\n" + (CV.mat_to_md(v) if isinstance(v, Mat) and v.n > 1 else CV.table_to_md(v) if isinstance(v, Table) else f"`{kk}` = {CV.plain(v)}\n") for kk, v in items.items()))
    else:
        from .values import show_value
        write(it, p, "".join(show_value(kk, v) + "\n" for kk, v in items.items()))
@bi("load")
def f_load(it, a, n):
    p = text(a[0]); k = ext(p); env = it.frames[-1]["env"]
    if k == "mat": got = CV.read_mat(path_of(it, p))
    elif k == "json": got = {kk: CV.from_wire(v) for kk, v in json.loads(read(it, p)).items()}
    elif k in ("csv", "txt", "dat", "md", "tsv"): return f_readmatrix(it, a, n)
    elif k in ("h5", "hdf5"): raise LabError("HDF5 is not built in. Use h5py from the Python workspace.")
    else: raise LabError(f"Cannot load .{k} files (use .mat, .json, .csv or .txt).")
    if n > 0: return Struct(got)
    env.update(got)
@bi("delete")
def f_delete(it, a, n):
    try: os.remove(path_of(it, a[0]))
    except OSError: pass
@bi("pwd")
def f_pwd(it, a, n): return it.state.get("cwd") or os.getcwd()
@bi("cd")
def f_cd(it, a, n):
    if a: it.state["cwd"] = os.path.abspath(path_of(it, a[0]))
    else: return it.state.get("cwd") or os.getcwd()
@bi("ls", "dir")
def f_ls(it, a, n):
    names = sorted(os.listdir(path_of(it, a[0]) if a else it.state.get("cwd") or os.getcwd()))
    if n: return Cell(names, len(names), 1)
    it.out("\n".join(names) + "\n")
@bi("isfile")
def f_isfile(it, a, n): from .values import boolean; return boolean(os.path.isfile(path_of(it, a[0])))
@bi("mkdir")
def f_mkdir(it, a, n): os.makedirs(path_of(it, a[0]), exist_ok=True)
