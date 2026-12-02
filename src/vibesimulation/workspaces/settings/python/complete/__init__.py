"""Setting: Autocomplete."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python', 'Autocomplete', 'Suggest names and module members while typing (Ctrl+Space).', page.switch("py_complete", True))
