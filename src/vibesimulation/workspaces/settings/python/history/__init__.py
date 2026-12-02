"""Setting: Console history."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python', 'Console history', 'How many console lines are remembered.', page.combo("py_history_len", 200, (50, 200, 500, 1000), after=page.python_apply, width=6))
