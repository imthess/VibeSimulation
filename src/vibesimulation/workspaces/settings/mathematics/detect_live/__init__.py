"""Setting: Hint while typing in the Calculator."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Hint while typing in the Calculator', 'Show “Looks like: …” under the Calculator line as you type.', page.switch("maths_detect_live", True))
