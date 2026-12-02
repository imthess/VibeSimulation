"""Setting: Save the report."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Activity', 'Save the report', 'When the program closes, or on a timer while it is open.', page.seg("report_when", [("When I quit", "quit"), ("Every 10 min", "10"), ("Every hour", "60")], "quit"))
