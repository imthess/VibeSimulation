"""Setting: Lab: indent width."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Lab: indent width', 'Spaces for a Tab key press and for auto-indent.', page.seg("lab_tab", [("2", 2), ("4", 4), ("8", 8)], 4, int, after=page.maths_apply))
