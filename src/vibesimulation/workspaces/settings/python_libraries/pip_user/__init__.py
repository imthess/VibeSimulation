"""Setting: Install for this user only."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python Libraries', 'Install for this user only', 'Adds --user (for interpreters you cannot write to). Not used inside virtual environments.', page.switch("pip_user", False))
