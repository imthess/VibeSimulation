"""Setting: Editor text size."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python', 'Editor text size', 'Size of the code in the Python editor (0 follows the app text size).', page.combo("py_font", "0", ("0", 10, 11, 12, 13, 14, 16, 18), after=page.python_apply, width=6))
