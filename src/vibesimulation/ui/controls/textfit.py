"""How many screen lines a Tk Text widget needs. Python and Tk versions disagree about what ``Text.count`` returns (a tuple, an int, None, or an
error for an option without its dash), so this asks Tk directly and accepts every answer; a failure here must never leave a box at Tk's huge
default size."""
import tkinter as tk


def display_lines(txt, default=1):
    """Number of wrapped lines in `txt` (at least 1)."""
    try:
        r = txt.tk.call(str(txt), "count", "-displaylines", "1.0", "end")
        if isinstance(r, (tuple, list)): r = r[0] if r else default
        n = int(str(r))
    except (tk.TclError, ValueError, TypeError, IndexError):
        try: n = int(str(txt.index("end-1c")).split(".")[0])                   # logical lines: a safe lower bound
        except (tk.TclError, ValueError): n = default
    return max(1, n)
