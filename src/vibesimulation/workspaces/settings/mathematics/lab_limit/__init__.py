"""Setting: Lab: largest array."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Lab: largest array', 'The most elements one Lab array may have. Bigger requests are refused before any memory is used, so a typo cannot freeze the computer.', page.seg("lab_limit", [("1 million", 1000000), ("5 million", 5000000), ("20 million", 20000000), ("50 million", 50000000)], 20000000, int, after=page.maths_apply))
