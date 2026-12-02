"""Setting: Wrap long lines."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python', 'Wrap long lines', 'Wrap lines in the editor instead of scrolling sideways.', page.switch("py_wrap", False, page.python_apply))
