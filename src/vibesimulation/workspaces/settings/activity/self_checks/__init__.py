"""Setting: the program checks its own window and writes problems to the Activity log."""
from vibesimulation.workspaces.settings.item import D
def item(page):
    return D("Activity", "Self-checks", "Every few seconds the program looks at its own window (the AI button, the prompt bar, the pages) and writes anything that looks wrong to the Activity log.", page.switch("self_checks", True))
