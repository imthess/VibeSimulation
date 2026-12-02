"""Setting: Environment variables."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python', 'Environment variables', 'KEY=value pairs separated by semicolons, given to the engine (for example  OMP_NUM_THREADS=2;MPLBACKEND=Agg).', page.entry("py_env", "", after=page.python_apply, width=28))
