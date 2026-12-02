"""Setting: Python code from maths: libraries."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Python code from maths: libraries', '“Use when installed” writes code that uses SymPy/NumPy/Matplotlib when present and falls back to the standard library; “Standard library only” never imports them.', page.seg("code_libs", [("Use when installed", "auto"), ("Standard library only", "stdlib")], "auto"))
