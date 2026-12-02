"""Setting: Report format."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Activity', 'Report format', 'Markdown is plain text; PDF is easier to share. Both writes two files.', page.seg("report_format", [("Markdown", "md"), ("PDF", "pdf"), ("Both", "both")], "md"))
