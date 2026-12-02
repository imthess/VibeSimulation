"""Setting: Lab: number display."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Lab: number display', "MATLAB's “format short” (5 digits) or “format long” (15 digits).", page.seg("lab_format", [("Short", "short"), ("Long", "long")], "short", after=page.maths_apply))
