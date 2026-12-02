"""Setting: Ask before installing."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python Libraries', 'Ask before installing', 'Show what will be installed and ask first.', page.switch("pip_confirm", True))
