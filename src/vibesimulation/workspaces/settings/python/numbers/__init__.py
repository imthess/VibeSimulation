"""Setting: Line numbers."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python', 'Line numbers', 'Show line numbers in the editor.', page.switch("py_numbers", True, page.python_apply))
