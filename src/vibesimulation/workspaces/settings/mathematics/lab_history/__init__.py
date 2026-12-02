"""Setting: Lab: command history."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Lab: command history', 'How many typed commands the Lab remembers.', page.combo("lab_history_len", 200, (50, 200, 500, 1000), after=page.maths_apply, width=6))
