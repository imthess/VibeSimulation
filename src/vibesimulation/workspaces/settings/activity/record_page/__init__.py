"""Setting: record pages and dialogs."""
from vibesimulation.workspaces.settings.item import D
def item(page):
    return D("Activity", "Record pages and dialogs", "Each page you open and each message, question or file dialog that appears.", page.switch("rec_page", True))
