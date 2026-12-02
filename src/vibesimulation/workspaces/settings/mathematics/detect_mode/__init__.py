"""Setting: After detecting."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'After detecting', 'Open the topic straight away, or only suggest it.', page.seg("maths_detect_mode", [("Open it", "open"), ("Only suggest", "suggest")], "open"))
