"""Scrollbars for a canvas that draws through a view (scale, x offset, y offset): the scroll range is the drawing's size on screen plus a
margin, joined with the visible area, so a zoomed-in drawing can always be scrolled to every part of it. The bars hide when everything fits.

`get_view()` -> (scale, ox, oy); `set_view(scale, ox, oy)` stores a new view and redraws; `get_extent()` -> (x0, y0, x1, y1) in drawing units."""
from tkinter import ttk

MARGIN = 60


class PanBars:
    def __init__(self, canvas, get_view, set_view, get_extent):
        self.c, self.get_view, self.set_view, self.get_extent = canvas, get_view, set_view, get_extent
        self.vs = ttk.Scrollbar(canvas, orient="vertical", command=lambda *a: self._cmd(1, *a), style="Thin.Vertical.TScrollbar")
        self.hs = ttk.Scrollbar(canvas, orient="horizontal", command=lambda *a: self._cmd(0, *a), style="Thin.Horizontal.TScrollbar")
        self.range = [(0, 1), (0, 1)]; self.shown = [False, False]

    def sync(self):
        """Call at the end of every redraw."""
        try:
            s, ox, oy = self.get_view(); W, H = self.c.winfo_width(), self.c.winfo_height(); x0, y0, x1, y1 = self.get_extent()
        except Exception: return                                     # noqa: BLE001 - nothing drawn yet
        for i, (lo, hi, size, bar) in enumerate(((x0 * s + ox - MARGIN, x1 * s + ox + MARGIN, W, self.hs), (y0 * s + oy - MARGIN, y1 * s + oy + MARGIN, H, self.vs))):
            need = (hi - lo - 2 * MARGIN) > size + 2 or lo + MARGIN < -2 or hi - MARGIN > size + 2          # the drawing itself (without the margin) leaves the window
            lo, hi = (min(lo, 0), max(hi, size)) if need else (0, size); self.range[i] = (lo, hi)
            span = max(hi - lo, 1); bar.set((0 - lo) / span, (size - lo) / span)
            if need != self.shown[i]:
                self.shown[i] = need
                if not need: bar.place_forget()
                elif i: bar.place(relx=1.0, rely=0, relheight=1.0, anchor="ne", width=12)
                else: bar.place(relx=0, rely=1.0, relwidth=1.0, anchor="sw", height=12)

    def _cmd(self, axis, what, *a):
        s, ox, oy = self.get_view(); size = self.c.winfo_height() if axis else self.c.winfo_width(); lo, hi = self.range[axis]
        if what == "moveto": shift = lo + float(a[0]) * (hi - lo)
        elif a[1] == "pages": shift = int(a[0]) * size * 0.9
        else: shift = int(a[0]) * 40
        self.set_view(s, ox, oy - shift) if axis else self.set_view(s, ox - shift, oy)

    def pan(self, dx, dy):
        s, ox, oy = self.get_view(); self.set_view(s, ox + dx, oy + dy)
