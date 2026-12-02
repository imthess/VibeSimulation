"""Setting: record clicks."""
from vibesimulation.workspaces.settings.item import D
def item(page):
    return D("Activity", "Record clicks", "Buttons, menu items, tabs and list rows you click (their names, not what is typed).", page.switch("rec_click", True))
