"""A small linter for Python code: syntax errors, names that are never defined, imports that are never used."""
import ast
import builtins

KNOWN = set(dir(builtins)) | {"lab", "__file__", "__name__", "__doc__"}


def lint(src):
    """[(line, column, 'error'|'warning', message)]"""
    try: tree = ast.parse(src)
    except SyntaxError as e: return [(e.lineno or 1, e.offset or 0, "error", f"Syntax error: {e.msg}")]
    except ValueError as e: return [(1, 0, "error", str(e))]
    defined, used, imports = set(), {}, {}
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)): defined.add(n.name)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            a = n.args
            for x in a.args + a.kwonlyargs + getattr(a, "posonlyargs", []): defined.add(x.arg)
            if a.vararg: defined.add(a.vararg.arg)
            if a.kwarg: defined.add(a.kwarg.arg)
        elif isinstance(n, ast.Name):
            if isinstance(n.ctx, (ast.Store, ast.Del)): defined.add(n.id)
            else: used.setdefault(n.id, n)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for al in n.names:
                nm = (al.asname or al.name).split(".")[0]
                if nm == "*": defined.add("*")
                defined.add(nm); imports[nm] = n
        elif isinstance(n, ast.ExceptHandler) and n.name: defined.add(n.name)
        elif isinstance(n, (ast.Global, ast.Nonlocal)): defined.update(n.names)
        elif isinstance(n, ast.arg): defined.add(n.arg)
        elif isinstance(n, ast.MatchAs) and getattr(n, "name", None): defined.add(n.name)
    out = []
    if "*" not in defined:
        for name, node in used.items():
            if name not in defined and name not in KNOWN: out.append((node.lineno, node.col_offset, "error", f"Undefined name '{name}'"))
    for name, node in imports.items():
        if name not in used and not any(isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id == name for x in ast.walk(tree)) and name != "*":
            out.append((node.lineno, node.col_offset, "warning", f"'{name}' is imported but never used"))
    for i, line in enumerate(src.split("\n"), 1):
        if len(line) > 160: out.append((i, 160, "warning", "Line is very long"))
    return sorted(out)
