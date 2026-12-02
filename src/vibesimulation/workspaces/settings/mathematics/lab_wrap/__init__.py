"""Setting: Lab: wrap long lines."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Lab: wrap long lines', 'Wrap lines in the Lab editor instead of scrolling sideways.', page.switch("lab_wrap", False, page.maths_apply))
