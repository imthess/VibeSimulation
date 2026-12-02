"""Setting: Fresh engine for every run."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python', 'Fresh engine for every run', 'Restart the Python engine before each Run so no old variables remain (slower).', page.switch("py_fresh", False))
