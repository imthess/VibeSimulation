"""Setting: Angle unit."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Angle unit', 'Radians, degrees or gradians for sin, cos, tan and their inverses in the Calculator.', page.seg("calc_angle", [("rad", "rad"), ("deg", "deg"), ("grad", "grad")], "rad", after=page.maths_apply))
