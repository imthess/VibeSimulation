"""Setting: Detect the kind of maths."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Detect the kind of maths', 'Describe or paste a problem in the box above the topic list and the tab names its category and opens the best topic.', page.switch("maths_detect", True, page.maths_apply))
