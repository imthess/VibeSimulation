"""Setting: Clear output before each run."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python', 'Clear output before each run', 'Start every run with an empty output panel.', page.switch("py_clear_run", False))
