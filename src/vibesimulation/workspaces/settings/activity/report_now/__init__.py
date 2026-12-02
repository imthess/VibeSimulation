"""Setting: Save a report now."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Activity', 'Save a report now', 'Writes one report to the folder immediately (even when the switch is off, as long as a folder is chosen).', page.button("Save now", page.save_report_now))
