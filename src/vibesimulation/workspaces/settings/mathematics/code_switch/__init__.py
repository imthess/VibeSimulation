"""Setting: Python code from maths: switch tab."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Python code from maths: switch tab', 'Jump to the Python side after converting.', page.switch("code_switch", True))
