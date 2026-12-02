"""Setting: Proxy."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python Libraries', 'Proxy', 'Proxy for pip, for example http://proxy.example:8080. Empty for none.', page.entry("pip_proxy", "", width=34))
