"""Setting: Indent width."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python', 'Indent width', 'Spaces for a Tab key press and for auto-indent.', page.seg("py_tab", [("2", 2), ("4", 4), ("8", 8)], 4, int, after=page.python_apply))
