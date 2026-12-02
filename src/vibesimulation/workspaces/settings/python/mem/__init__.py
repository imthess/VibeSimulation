"""Setting: Memory limit for the engine."""
from vibesimulation.workspaces.settings.item import D


def item(page):
    return D('Python', 'Memory limit for the engine', "Stops a runaway program with MemoryError instead of freezing the computer. Auto stops the engine when it really uses more than half of the computer's memory (Linux only; other systems: no limit). A number (MB) also sets a hard limit inside the engine (Linux).", page.seg("py_mem", [("Auto", "auto"), ("1 GB", "1024"), ("2 GB", "2048"), ("4 GB", "4096"), ("Off", "off")], "auto", after=page.python_apply))
