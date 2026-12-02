"""Setting: Points per curve."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Points per curve', 'More points make curves smoother and slower to redraw.', page.seg("maths_samples", [("200", 200), ("400", 400), ("700", 700), ("1500", 1500)], 700, int, after=page.maths_apply))
