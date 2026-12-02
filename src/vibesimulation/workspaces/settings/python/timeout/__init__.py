"""Setting: Stop a run after."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python', 'Stop a run after', 'Stop a program that runs longer than this (the engine restarts).', page.seg("py_timeout", [("Never", 0), ("10 s", 10), ("1 min", 60), ("5 min", 300)], 0, int))
