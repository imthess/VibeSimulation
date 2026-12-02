"""Setting: Output text size."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python', 'Output text size', 'Size of the text in the output panel (0 follows the app text size).', page.combo("py_out_font", "0", ("0", 9, 10, 11, 12, 14), after=page.python_apply, width=6))
