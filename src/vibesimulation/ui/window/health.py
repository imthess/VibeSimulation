"""Self-checks: the program looks at its own window every few seconds and writes every problem it finds to the Activity log, so a broken
button or a crashed callback shows up there without anybody having to click it first.

* uncaught errors of a Tk callback, of a background thread and of the main program are logged (they used to go to a console nobody sees);
* `problems(sh)` is a pure look at the window: the AI button, the prompt bar, the current page. A problem is logged once when it appears and
  once more when it is gone."""
import sys
import threading
import tkinter as tk
import traceback

from vibesimulation.common import activity

EVERY = 4000                                   # ms between two looks


def _log_exc(source, where, exc_type, exc, tb):
    text = "".join(traceback.format_exception(exc_type, exc, tb)).strip().splitlines()
    activity.log(source, f"{where}: {exc_type.__name__}: {exc}", "error", trace="\n".join(text[-12:]))
    for line in text[-6:-1]: activity.log(source, "    " + line.strip(), "debug")


def problems(sh):
    """{key: (level, message)} of everything that looks wrong right now."""
    out = {}; root = sh.root
    try:
        W, H = root.winfo_width(), root.winfo_height()
        if W < 200 or H < 200 or not root.winfo_viewable(): return out
        a = sh.assist
        if a.shown():
            if not a.fab.winfo_ismapped(): out["ai-button"] = ("error", "The AI button is switched on but is not on screen.")
            if a.open:
                p = a.panel; ph = p.winfo_height(); top = p.winfo_rooty() - root.winfo_rooty()
                if not p.winfo_ismapped(): out["ai-bar"] = ("error", "The AI prompt bar was opened but is not on screen.")
                elif ph > 0.55 * H: out["ai-bar"] = ("error", f"The AI prompt bar is {ph} px high in a {H} px window (it should be about 150 px): its box did not size itself.")
                elif top < 0 or top + ph > H + 4: out["ai-bar"] = ("warn", "The AI prompt bar sticks out of the window.")
                fh = a.field.winfo_height(); ls = sh.ctx.f_body.metrics("linespace")
                if fh > 7 * ls + 40: out["ai-field"] = ("error", f"The AI text box is {fh} px high (at most {6 * ls + 30} expected).")
            if a.busy and not a.session.busy:
                out["ai-stuck"] = ("error", "The AI button says it is waiting, but no request is running: press Stop and try again.")
        pg = sh.pages.get(sh.current)
        if pg is not None and pg.winfo_ismapped() and (pg.winfo_width() < 50 or pg.winfo_height() < 50): out["page"] = ("warn", f"The {sh.current} page has no size.")
    except tk.TclError: pass
    except Exception as e: out["health"] = ("warn", f"The self-check itself failed: {type(e).__name__}: {e}")
    return out


class Health:
    def __init__(self, sh):
        self.sh, self.seen = sh, {}
        root = sh.root
        root.report_callback_exception = lambda t, e, tb: _log_exc("ui", "an error in the program's window code", t, e, tb)
        threading.excepthook = lambda a: _log_exc("thread", f"an error in a background thread ({a.thread.name if a.thread else '?'})", a.exc_type, a.exc_value, a.exc_traceback)
        activity.log("system", f"Python {sys.version.split()[0]}, Tk {root.tk.call('info', 'patchlevel')}, window {root.winfo_screenwidth()}x{root.winfo_screenheight()} px")
        root.after(2500, self.tick)

    def tick(self):
        try:
            now = problems(self.sh) if self.sh.ctx.cfg.get("self_checks", True) else {}
            for k, (lvl, msg) in now.items():
                if self.seen.get(k) != msg: activity.log("check", msg, lvl)
            for k in set(self.seen) - set(now): activity.log("check", f"fixed: {self.seen[k]}", "ok")
            self.seen = {k: v[1] for k, v in now.items()}
        finally:
            try: self.sh.root.after(EVERY, self.tick)
            except tk.TclError: pass
