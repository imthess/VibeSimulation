"""Setting: Auto-indent."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python', 'Auto-indent', 'Keep the indent of the previous line (and add one after a colon) on Enter.', page.switch("py_autoindent", True, page.python_apply))
