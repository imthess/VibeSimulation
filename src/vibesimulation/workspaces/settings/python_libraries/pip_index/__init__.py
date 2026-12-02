"""Setting: Package index."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python Libraries', 'Package index', 'Where pip downloads from. Leave empty for the official PyPI. Must start with https:// (or http:// for a local mirror).', page.entry("pip_index", "", width=34))
