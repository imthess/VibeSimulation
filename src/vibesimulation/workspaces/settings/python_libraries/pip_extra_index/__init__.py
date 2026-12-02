"""Setting: Extra package index."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python Libraries', 'Extra package index', 'An additional index (for example a company mirror).', page.entry("pip_extra_index", "", width=34))
