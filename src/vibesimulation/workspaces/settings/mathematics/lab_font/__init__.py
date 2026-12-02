"""Setting: Lab: editor text size."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Lab: editor text size', 'Size of the code in the Lab editor (Auto follows the app text size).', page.combo("lab_font", "0", ("0", 10, 11, 12, 13, 14, 16, 18), after=page.maths_apply, width=6))
