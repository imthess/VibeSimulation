"""Setting: Python code from maths: banner."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Python code from maths: banner', 'Start each block with a  # ---- from Mathematics: …  comment.', page.switch("code_banner", True))
