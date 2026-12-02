"""Setting: record files chosen."""
from vibesimulation.workspaces.settings.item import D
def item(page):
    return D("Activity", "Record files chosen", "The name of the file you open or save (not its folder or contents).", page.switch("rec_file", True))
