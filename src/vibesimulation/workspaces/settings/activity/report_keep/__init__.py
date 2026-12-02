"""Setting: Reports to keep."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Activity', 'Reports to keep', 'The oldest of these reports are deleted beyond this number. Other files in the folder are never touched.', page.combo("report_keep", 20, (5, 20, 50, 200, 0), width=7))
