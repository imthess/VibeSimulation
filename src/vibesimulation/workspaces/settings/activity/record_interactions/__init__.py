"""Setting: record interactions (off by default)."""
from vibesimulation.workspaces.settings.item import D
def item(page):
    return D("Activity", "Record my interactions", "Keep a list of what you do in the program (clicks, options changed, shortcuts, leaving and returning, pages and files) and show it in Activity > Interactions. Kept in memory only, never saved or sent; typed text, file contents and API keys are never recorded.", page.switch("rec_on", False))
