"""Setting: Save activity reports automatically."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Activity', 'Save activity reports automatically', 'Off by default. When on, a report (the log, findings, system information; API keys are masked) is written to the folder below, a new file each time.', page.switch("report_auto", False))
