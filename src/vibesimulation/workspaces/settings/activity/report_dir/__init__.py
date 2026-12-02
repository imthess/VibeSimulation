"""Setting: Folder for the reports."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Activity', 'Folder for the reports', 'Choose a folder (a full path). Nothing is saved until this is set and the switch above is on.', page.folder("report_dir"))
