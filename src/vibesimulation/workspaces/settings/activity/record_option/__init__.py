"""Setting: record options changed."""
from vibesimulation.workspaces.settings.item import D
def item(page):
    return D("Activity", "Record options changed", "Switches, tick boxes, sliders, dials and lists, with the value you chose.", page.switch("rec_option", True))
