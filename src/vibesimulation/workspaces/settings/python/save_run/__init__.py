"""Setting: Save before running."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python', 'Save before running', 'Save the file to disk before Run when it already has a file name.', page.switch("py_save_run", False))
