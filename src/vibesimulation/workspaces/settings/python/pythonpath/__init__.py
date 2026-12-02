"""Setting: Extra module folders."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python', 'Extra module folders', 'Folders added to PYTHONPATH for the engine (separate with ; on Windows or : elsewhere).', page.entry("py_pythonpath", "", after=page.python_apply, width=28))
