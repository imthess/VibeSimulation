"""Setting: Python code from maths: where it goes."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Python code from maths: where it goes', 'Add to the end of the editor, or replace what is there.', page.seg("code_mode", [("Append", "append"), ("Replace", "replace")], "append"))
