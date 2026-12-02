"""The interaction recorder: what the person did in the program (clicked an option, changed a setting, pressed a shortcut, left the program
and came back, opened a page or a dialog, chose a file). Off by default and only kept in memory: nothing is written to disk or sent anywhere,
and it is gone when the program closes.

Never recorded: typed text, the contents of files, API keys (a file is recorded by its name only).
Thread safe, like the activity log."""
import collections
import threading
import time

KINDS = (("click", "Clicks on buttons, menus, tabs and lists"), ("option", "Options changed: switches, sliders, dials, lists"), ("key", "Keyboard shortcuts (never typed text)"),
         ("focus", "Leaving and returning to the program, minimising, closing"), ("page", "Pages and dialogs opened"), ("file", "Files chosen (the name only)"))
KEEP = (500, 2000, 5000)
CFG_ON, CFG_KEEP = "rec_on", "rec_keep"


def cfg_key(kind): return "rec_" + kind


class Item:
    __slots__ = ("seq", "t", "kind", "what", "where")

    def __init__(self, seq, kind, what, where):
        self.seq, self.t, self.kind, self.what, self.where = seq, time.time(), kind, what, where

    def clock(self): return time.strftime("%H:%M:%S", time.localtime(self.t))


class Recorder:
    def __init__(self):
        self._lock = threading.Lock(); self._items = collections.deque(maxlen=KEEP[1]); self._seq = 0
        self.on = False; self.kinds = {k for k, _ in KINDS}; self.since = None

    # ---- settings
    def configure(self, cfg):
        """Read the switches from the program's settings (call again whenever one changes)."""
        was = self.on
        self.on = bool(cfg.get(CFG_ON, False)); self.kinds = {k for k, _ in KINDS if cfg.get(cfg_key(k), True)}
        keep = cfg.get(CFG_KEEP, KEEP[1]); keep = keep if keep in KEEP else KEEP[1]
        with self._lock:
            if self._items.maxlen != keep: self._items = collections.deque(self._items, maxlen=keep)
            if self.on and not was: self.since = time.time()
        return was != self.on

    def wants(self, kind): return self.on and kind in self.kinds

    # ---- writing
    def record(self, kind, what, where=""):
        if not self.wants(kind): return None
        with self._lock:
            self._seq += 1; it = Item(self._seq, kind, str(what)[:200], str(where)[:60]); self._items.append(it)
        return it

    def clear(self):
        with self._lock: self._items.clear()

    # ---- reading
    def all(self):
        with self._lock: return list(self._items)

    def since_seq(self, seq=0):
        with self._lock: return [i for i in self._items if i.seq > seq]

    def counts(self):
        c = dict.fromkeys((k for k, _ in KINDS), 0)
        for i in self.all(): c[i.kind] = c.get(i.kind, 0) + 1
        return c

    def csv(self):
        import csv
        import io
        out = io.StringIO(); w = csv.writer(out); w.writerow(("time", "kind", "where", "what"))
        for i in self.all(): w.writerow((time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(i.t)), i.kind, i.where, i.what))
        return out.getvalue()


REC = Recorder()


def record(kind, what, where=""): return REC.record(kind, what, where)
