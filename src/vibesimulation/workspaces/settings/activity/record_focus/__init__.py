"""Setting: record leaving and returning."""
from vibesimulation.workspaces.settings.item import D
def item(page):
    return D("Activity", "Record leaving and returning", "When you switch to another application and back (and for how long), minimise or restore the window, or close the program.", page.switch("rec_focus", True))
