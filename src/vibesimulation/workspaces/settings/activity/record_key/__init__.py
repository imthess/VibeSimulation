"""Setting: record keyboard shortcuts."""
from vibesimulation.workspaces.settings.item import D
def item(page):
    return D("Activity", "Record keyboard shortcuts", "Shortcuts such as Ctrl+S or F5. Ordinary typing is never recorded.", page.switch("rec_key", True))
