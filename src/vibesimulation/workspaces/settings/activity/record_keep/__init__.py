"""Setting: how many interactions to keep."""
from vibesimulation.workspaces.settings.item import D
def item(page):
    return D("Activity", "Interactions to keep", "The oldest ones are dropped when the list is full.", page.combo("rec_keep", 2000, (500, 2000, 5000), after=page.shell.recording_changed, width=7))
