"""Setting: clear the recorded interactions now."""
from vibesimulation.workspaces.settings.item import D
def item(page):
    from vibesimulation.common.interactions import REC
    return D("Activity", "Recorded interactions", "Delete everything recorded so far.", page.button("Clear now", lambda: (REC.clear(), page.ctx.toast("Interactions cleared"))))
