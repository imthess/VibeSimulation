"""Setting: Check code while typing."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python', 'Check code while typing', 'Underline syntax errors, undefined names and unused imports (the Problems list).', page.switch("py_lint", True, page.python_apply))
