"""Setting: Grid lines in graphs."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Mathematics', 'Grid lines in graphs', 'Turn the light grid behind graphs off to see only the axes.', page.switch("maths_grid", True, page.maths_apply))
