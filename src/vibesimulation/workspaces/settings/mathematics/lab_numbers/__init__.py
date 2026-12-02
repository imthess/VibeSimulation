"""Setting: Lab: line numbers."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Lab: line numbers', 'Show line numbers (and the breakpoint margin) in the Lab editor.', page.switch("lab_numbers", True, page.maths_apply))
