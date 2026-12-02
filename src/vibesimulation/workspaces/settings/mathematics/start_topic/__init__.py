"""Setting: Open this when the tab starts."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Open this when the tab starts', 'Which topic the Mathematics tab shows first.', page.seg("maths_start", [("Calculator", "calc"), ("Last used", "last"), ("Lab", "lab")], "calc"))
