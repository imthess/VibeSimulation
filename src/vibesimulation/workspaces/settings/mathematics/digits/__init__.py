"""Setting: Digits in answers."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Digits in answers', 'Significant digits the Calculator shows.', page.combo("calc_digits", 12, (6, 9, 12, 15, 20), after=page.maths_apply, width=6))
