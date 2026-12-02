"""Safe focus lookups. Tk's own widgets (the drop-down list of a Combobox, "popdown", and the system folder / file chooser, "__tk_choosedir") are not in Python's widget tree,
so `focus_get()` and `focus_displayof()` raise KeyError while one of them has the keyboard focus (seen as 'an error in the program's window code: KeyError: popdown')."""
import tkinter as tk


def focus_widget(w):
    """The widget that has the focus, or None when it is unknown, belongs to Tk itself (a drop-down list, a system dialog) or the program is not focused."""
    try: return w.focus_get()
    except (KeyError, tk.TclError): return None


def app_has_focus(w):
    """True while any window of this program has the keyboard focus (also when the focus sits in a Tk-made widget such as a drop-down list)."""
    try: return w.focus_displayof() is not None
    except KeyError: return True
    except tk.TclError: return False
