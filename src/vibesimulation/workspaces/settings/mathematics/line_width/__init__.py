"""Setting: Line thickness."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Line thickness', 'Thickness of curves in graphs and figures.', page.seg("maths_line", [("Thin", 1), ("Normal", 2), ("Thick", 3), ("Bold", 4)], 2, int, after=page.maths_apply))
