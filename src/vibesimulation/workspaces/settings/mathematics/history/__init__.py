"""Setting: Calculator history to keep."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Calculator history to keep', 'Number of past calculations remembered between sessions.', page.combo("calc_history_len", 100, (0, 20, 50, 100, 200), after=page.maths_apply, width=6))
