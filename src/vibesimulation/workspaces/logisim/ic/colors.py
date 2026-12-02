"""Wire colours for the IC view and the X-ray view.

By default a wire shows its live value (bright green = 1, dark green = 0, blue = unknown).  The user can give a whole wire
(every segment, branch and lead of one signal) a colour of their own, so the circuit is easy to follow while it is built in
hardware.  Colours belong to the signal name, so they survive rewiring and rearranging; the same colours are used for the
jumper wires of the breadboard layout and in the wiring list.
"""
PALETTE = (("red", "#ef4444"), ("orange", "#f97316"), ("yellow", "#eab308"), ("green", "#16a34a"), ("blue", "#2563eb"), ("violet", "#7c3aed"),
           ("brown", "#92400e"), ("cyan", "#0891b2"), ("pink", "#db2777"), ("grey", "#6b7280"), ("black", "#111827"), ("white", "#f9fafb"))
BY_NAME = dict(PALETTE)
BY_HEX = {h: n for n, h in PALETTE}
DIM = "#d1d5db"                  # a wire that is greyed out while another one is being traced
DIM_EDGE = "#e5e7eb"


def name_of(hex_colour):
    return BY_HEX.get(hex_colour, hex_colour)


def valid(name_or_hex):
    """The hex colour for a palette name or a #rrggbb string, else None."""
    if name_or_hex in BY_NAME: return BY_NAME[name_or_hex]
    s = str(name_or_hex)
    return s if len(s) == 7 and s[0] == "#" and all(c in "0123456789abcdefABCDEF" for c in s[1:]) else None
