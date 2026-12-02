"""Setting: Working folder."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python', 'Working folder', "Where relative file names in your code point: the script's folder, your home folder, or the app's folder.", page.seg("py_cwd", [("Script folder", "script"), ("Home", "home"), ("App", "app")], "script", after=page.python_apply))
