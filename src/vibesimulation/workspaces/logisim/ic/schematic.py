"""The "IC view": the circuit redrawn the way you would build it from chips in Logisim - inputs on the left, the chips in
columns by logic depth, outputs on the right - with every wire placed automatically.

``layout(plan)`` places the chips and routes the wires, ``draw`` paints it through a ``Renderer`` (Tk canvas or Pillow), so
screen and PNG match.  Wire colours follow the live values like Logisim: bright green = 1, dark green = 0, blue = unknown.
"""
import math
from dataclasses import dataclass, field

from vibesimulation.common.render import OUTLINE

from vibesimulation.workspaces.logisim.ic.colors import DIM
from vibesimulation.workspaces.logisim.ic.mapper import GND, TIES, VCC

PIN_DY = 30                  # distance between two pins of a chip: pins, wires and lanes sit on Logisim's 10-unit grid
CHIP_W = 44                  # width of a chip body in the IC view (like Logisim's TTL chips)
XRAY_W = 210                 # width of a chip body in the X-ray view (room for the gates inside)
XRAY_DY = 34                 # pin distance in the X-ray view
BODY_W = 92                  # width of a function block (a part without a 74xx chip)
BLOCK_DY = 15
PAD = 24                     # space left and right of a body for the power ties
PINW = 3.2                   # half the height of a pin leg
LEG = 8                      # a pin is a short metal leg this long; its wire starts exactly at the tip of the leg (no gap)
BUS = 10                     # distance between two bus wires above / below the chips
LANE = 10                    # distance between two vertical wires in a channel (the Logisim grid)
ROW_GAP = 30
TOP = 30                     # space for the title above a chip
INK, SOFT = "#e5e7eb", "#9ca3af"
BODY, BODY_EDGE, PINC = "#4a4d55", "#15161a", "#d4d4d8"
ON, OFF, UNK = "#22c55e", "#15803d", "#3b82f6"
PWR_RED, PWR_BLUE = "#ef4444", "#60a5fa"
WIRE_EDGE = "#1f2937"        # thin dark outline round a wire the user coloured, so white and yellow stay visible


@dataclass
class Pin:
    key: str                  # chip pin number or external pin name
    side: str                 # "L" or "R"
    dy: float                 # offset from the top of the node
    net: object
    out: bool
    text: str = ""            # name written inside the body
    num: str = ""


@dataclass
class Node:
    kind: str                 # chip, block, in, out
    ref: str
    title: str
    w: float
    h: float
    pins: list
    col: int = 0
    x: float = 0
    y: float = 0
    ext: object = None        # the External (terminals, blocks)
    chip: object = None       # the ChipInst
    top: float = 0            # body top / bottom, measured from y
    bot: float = 0
    pitch: float = PIN_DY
    xray: bool = False


@dataclass
class Wire:
    net: object
    name: str
    nid: int
    segs: list                # polylines [(x, y), ...]
    dots: list                # junction dots


@dataclass
class Schematic:
    plan: object
    nodes: list
    wires: list
    pin_xy: dict              # (ref, pin key) -> stub end (x, y)
    width: float
    height: float
    nid_of: dict = field(default_factory=dict)
    xray: bool = False
    x0: float = 0
    y0: float = 0

    def extent(self): return (self.x0, self.y0, self.width, self.height)

    def node(self, ref): return next((n for n in self.nodes if n.ref == ref), None)


def _is_gate(cat):
    from vibesimulation.workspaces.logisim.ic import xray as X
    return X.is_gate_chip(cat)


def _chip_node(ch, xray=False):
    cat = ch.chip; n = cat.pins; half = n // 2
    pitch = (XRAY_DY if _is_gate(cat) else 24) if xray else PIN_DY
    w = XRAY_W if xray else CHIP_W
    pins = []
    for p in range(1, n + 1):
        left = p <= half
        dy = TOP + pitch / 2 + ((p - 1) if left else (n - p)) * pitch
        kind = cat.pin_kind(p)
        pins.append(Pin(str(p), "L" if left else "R", dy, ch.pins.get(p), kind in ("out", "io"), cat.pin_name(p), str(p)))
    return Node("chip", ch.ref, f"{ch.ref}", w, TOP + half * pitch + 20, pins, chip=ch, top=TOP, bot=TOP + half * pitch, pitch=pitch, xray=xray)


def _block_node(e):
    ins = [k for k in e.pins if k not in e.outs]; outs = [k for k in e.pins if k in e.outs]
    rows = max(len(ins), len(outs), 1)
    pins = []
    for i, k in enumerate(ins): pins.append(Pin(k, "L", TOP + 10 + i * BLOCK_DY, e.pins[k], False, k))
    for i, k in enumerate(outs): pins.append(Pin(k, "R", TOP + 10 + i * BLOCK_DY, e.pins[k], True, k))
    return Node("block", e.ref, e.label if len(e.label) < 26 else e.label[:24] + "…", BODY_W, TOP + 20 + rows * BLOCK_DY, pins, ext=e, top=TOP - 6, bot=TOP + 14 + rows * BLOCK_DY - 6, pitch=BLOCK_DY)


def _crossings(verts, horis):
    """Number of places where a vertical wire piece of one net crosses a horizontal piece of another.  verts: (net, x, y1, y2), horis: (net, y, x1, x2)."""
    n = 0
    for vn, x, y1, y2 in verts:
        for hn, y, x1, x2 in horis:
            if vn != hn and x1 < x < x2 and y1 < y < y2: n += 1
    return n


def _improve(order, cost, passes=4):
    """Hill climb: swap neighbours while that lowers cost(order) (a plain list is edited in place)."""
    best = cost(order)
    for _ in range(passes):
        moved = False
        for i in range(len(order) - 1):
            order[i], order[i + 1] = order[i + 1], order[i]
            c = cost(order)
            if c < best: best = c; moved = True
            else: order[i], order[i + 1] = order[i + 1], order[i]
        if not moved or best == 0: break
    return order


def _sort_columns(cols, nets_of, order):
    """Stack the chips of every column so that wires between neighbouring columns cross as little as possible (barycentre sweeps).
    Chips the user dragged (in order) keep their place; terminals are not moved."""
    movable = {c: [n for n in ns if n.kind in ("chip", "block") and n.ref not in order] for c, ns in cols.items()}
    if not any(len(v) > 1 for v in movable.values()): return
    where = {}
    def place():
        for c, ns in cols.items():
            y = 0.0
            for n in ns:
                where[n.ref] = y + n.h / 2; y += n.h + ROW_GAP
    others = {}
    for net, ends in nets_of.items():
        for n, _p in ends: others.setdefault(n.ref, []).append([m.ref for m, _q in ends if m.ref != n.ref])
    place()
    cs = sorted(cols)
    for sweep in range(6):
        for c in (cs if sweep % 2 == 0 else cs[::-1]):
            ns = cols[c]; mv = movable[c]
            if len(mv) < 2: continue
            key = {}
            for n in mv:
                ys = [where[r] for grp in others.get(n.ref, []) for r in grp]
                key[n.ref] = sum(ys) / len(ys) if ys else where[n.ref]
            slots = [i for i, n in enumerate(ns) if n in mv]
            for i, n in zip(slots, sorted(mv, key=lambda n: (key[n.ref], n.ref))): ns[i] = n
            place()


def layout(plan, xray=False, order=None, pos=None):
    """order: ref -> sort key (what the user dragged); chips of a column are stacked in that order."""
    order = order or {}
    nodes = [_chip_node(c, xray) for c in plan.chips] + [_block_node(e) for e in plan.externals if e.kind in ("block", "display_cc", "display_ca")]
    terms_in = [e for e in plan.externals if e.kind in ("switch", "clock")]
    terms_out = [e for e in plan.externals if e.kind == "led"]
    for e in terms_in:
        nodes.append(Node("in", e.ref, "clk" if e.kind == "clock" else e.label.replace("Input ", ""), 44, 20, [Pin("out", "R", 10, e.pins["out"], True)], col=-1, ext=e))
    for e in terms_out:
        nodes.append(Node("out", e.ref, e.label.replace("Output ", "").replace("LED ", ""), 44, 20, [Pin("anode", "L", 10, e.pins["anode"], False)], ext=e))
    body = [n for n in nodes if n.kind in ("chip", "block")]
    nets_of = {}
    for n in nodes:
        for p in n.pins:
            if p.net is not None and p.net not in TIES: nets_of.setdefault(p.net, []).append((n, p))

    # ---- columns: a chip sits one column right of the chips that drive it
    depth = {n.ref: 0 for n in body}
    drivers = {}
    for net, ends in nets_of.items():
        for n, p in ends:
            if p.out and n.kind in ("chip", "block"): drivers.setdefault(net, set()).add(n.ref)
    for _ in range(len(body) + 1):
        moved = False
        for n in body:
            for p in n.pins:
                if p.out or p.net not in drivers: continue
                d = max((depth[r] for r in drivers[p.net] if r != n.ref), default=-1) + 1
                if d > depth[n.ref] and d <= len(body): depth[n.ref] = d; moved = True
        if not moved: break
    dense = {d: i for i, d in enumerate(sorted(set(depth.values())))}          # no empty columns between the chips
    for r in depth: depth[r] = dense[depth[r]]
    ncols = max(depth.values(), default=0) + 1
    for n in body: n.col = depth[n.ref]
    for n in nodes:
        if n.kind == "out": n.col = ncols

    # ---- every pin's lead runs out into the channel beside its chip; a net that touches several channels is joined by a bus above
    def channel(n, p):
        if n.kind == "in": return -1
        if n.kind == "out": return ncols - 1
        return n.col - 1 if p.side == "L" else n.col
    groups = {}                                              # net -> {channel: [(node, pin)]}
    for net, ends in nets_of.items():
        if len(ends) < 2: continue
        g = {}
        for n, p in ends: g.setdefault(channel(n, p), []).append((n, p))
        groups[net] = g
    count = {}
    for net, g in groups.items():
        for ch in g: count[ch] = count.get(ch, 0) + 1
    multi = [net for net, g in groups.items() if len(g) > 1]

    # ---- positions
    colw = {}
    for n in body: colw[n.col] = max(colw.get(n.col, 0), n.w)
    xs = {}; x = 14.0
    xs["in"] = x + 20; x += 44 + 40
    chan_x = {}
    for ch in range(-1, ncols):
        chan_x[ch] = x; x += count.get(ch, 0) * LANE + 36
        if ch < ncols - 1: xs[ch + 1] = x; x += colw.get(ch + 1, BODY_W) + 2 * PAD
    xs["out"] = x; x += 44 + 20
    width = x + 10
    cols = {}
    for n in nodes: cols.setdefault(n.col, []).append(n)
    for c, ns in cols.items():
        ns.sort(key=lambda n: order.get(n.ref, 1e9))          # (python's sort is stable: the automatic order stays where nothing was dragged)
    _sort_columns(cols, nets_of, order)                      # chips in the order that makes the wires cross least
    for c, ns in cols.items():
        y = 24.0
        for n in ns:
            n.y = y; y += n.h + (30 - n.h if n.kind in ("in", "out") else ROW_GAP)
    for n in nodes:
        n.x = xs["in"] if n.kind == "in" else xs["out"] if n.kind == "out" else xs[n.col] + PAD
    for kind in ("in", "out"):                               # terminals keep the order of the circuit (A, B, C ...), top to bottom
        y = 24.0
        for n in [n for n in nodes if n.kind == kind]:
            n.y = y; y += 30

    # ---- a net that touches several channels is joined by a bus: above the chips (nets that sit high) or below them (nets that sit low)
    def pin_y(n, p): return n.y + p.dy
    mid = (max((n.y + n.h for n in nodes), default=0) + 24) / 2
    side = {net: ("T" if sum(pin_y(n, p) for ch in groups[net].values() for n, p in ch) / sum(len(ch) for ch in groups[net].values()) < mid else "B") for net in multi}
    ntop = sum(1 for v in side.values() if v == "T"); nbot = len(multi) - ntop
    top_h = ntop * BUS + (14 if ntop else 0)
    for n in nodes: n.y += top_h
    base_b = max((n.y + n.h for n in nodes), default=0) + 12
    height = base_b + nbot * BUS + 24

    # ---- wires
    pin_xy = {}
    for n in nodes:
        for p in n.pins:
            if n.kind == "in": pin_xy[(n.ref, p.key)] = (n.x + n.w, n.y + p.dy)               # the connector dot of a terminal: the wire starts on it
            elif n.kind == "out": pin_xy[(n.ref, p.key)] = (n.x, n.y + p.dy)
            else: pin_xy[(n.ref, p.key)] = ((n.x - LEG) if p.side == "L" else (n.x + n.w + LEG), n.y + p.dy)
    nid_of = {net: i for i, net in enumerate(sorted(nets_of, key=str))}
    BIG = 1e6

    def spans(net, ch):
        ys = [pin_xy[(n.ref, p.key)][1] for n, p in groups[net][ch]]
        lo, hi = min(ys), max(ys)
        if net in side: lo, hi = (-BIG, hi) if side[net] == "T" else (lo, BIG)           # the trunk runs on to its bus (crossing test only)
        return ys, lo, hi

    def channel_cost(ch, here):
        verts, horis = [], []
        for k, net in enumerate(here):
            xt = chan_x[ch] + 18 + k * LANE
            _ys, lo, hi = spans(net, ch)
            verts.append((net, xt, lo, hi))
            for n, p in groups[net][ch]:
                px, py = pin_xy[(n.ref, p.key)]; horis.append((net, py, min(px, xt), max(px, xt)))
        return _crossings(verts, horis)

    lane_of = {}                                             # (channel, net) -> lane
    for ch in range(-1, ncols):
        here = [net for net, g in groups.items() if ch in g]
        here.sort(key=lambda net: sum(pin_xy[(n.ref, p.key)][1] for n, p in groups[net][ch]) / len(groups[net][ch]))
        if 1 < len(here) <= 40: _improve(here, lambda o, ch=ch: channel_cost(ch, o))
        for k, net in enumerate(here): lane_of[(ch, net)] = k
    trunk_x = {(net, ch): chan_x[ch] + 18 + lane_of[(ch, net)] * LANE for net, g in groups.items() for ch in g}

    def bus_levels(top, bot):
        y = {}
        for k, net in enumerate(top): y[net] = 14 + k * BUS                       # first = outermost = highest
        for k, net in enumerate(bot): y[net] = base_b + (len(bot) - 1 - k) * BUS     # first = outermost = lowest
        return y

    def bus_cost(top, bot):
        by = bus_levels(top, bot); verts, horis = [], []
        for net, g in groups.items():
            for ch in g:
                ys, lo, hi = spans(net, ch)
                if net in by: lo, hi = (by[net], max(ys)) if side[net] == "T" else (min(ys), by[net])
                verts.append((net, trunk_x[(net, ch)], lo, hi))
            if net in by:
                xs_ = [trunk_x[(net, ch)] for ch in g]; horis.append((net, by[net], min(xs_), max(xs_)))
        return _crossings(verts, horis)

    def extent(net):
        xs_ = [trunk_x[(net, ch)] for ch in groups[net]]; return max(xs_) - min(xs_)
    top = sorted((n for n in multi if side[n] == "T"), key=lambda n: -extent(n))        # wide buses outside, narrow ones nested inside them
    bot = sorted((n for n in multi if side[n] == "B"), key=lambda n: -extent(n))
    if multi and len(multi) <= 60:
        _improve(top, lambda o: bus_cost(o, bot)); _improve(bot, lambda o: bus_cost(top, o))
    bus_y = bus_levels(top, bot)
    wires = []
    for net, g in groups.items():
        segs, dots, trunks = [], [], []
        for ch, ends in g.items():
            xt = trunk_x[(net, ch)]
            ys = [pin_xy[(n.ref, p.key)][1] for n, p in ends]
            lo, hi = min(ys), max(ys)
            if net in bus_y: lo, hi = min(lo, bus_y[net]), max(hi, bus_y[net])
            if hi > lo: segs.append([(xt, lo), (xt, hi)])
            for (n, p), y in zip(ends, ys):
                segs.append([(pin_xy[(n.ref, p.key)][0], y), (xt, y)])
                if lo < y < hi: dots.append((xt, y))
            trunks.append(xt)
        if net in bus_y and len(trunks) > 1:
            segs.append([(min(trunks), bus_y[net]), (max(trunks), bus_y[net])])
            for xt in sorted(trunks)[1:-1]: dots.append((xt, bus_y[net]))
        wires.append(Wire(net, plan.name(net), nid_of[net], segs, dots))
    sch = Schematic(plan, nodes, wires, pin_xy, width, height + 0, nid_of, xray)
    if pos: _apply_moves(sch, pos, nets_of)
    return sch


def _apply_moves(sch, pos, nets_of):
    """Chips and terminals the user dragged: they go where they were put, and every wire that touches one is routed again by a simple
    router (a lane beside the driving pin).  The other wires keep their tidy channel routes."""
    moved = set()
    for n in sch.nodes:
        if n.ref in pos:
            nx, ny = pos[n.ref]
            if (nx, ny) != (n.x, n.y):
                dx, dy = nx - n.x, ny - n.y; n.x, n.y = nx, ny; moved.add(n.ref)
                for p in n.pins:
                    x, y = sch.pin_xy[(n.ref, p.key)]; sch.pin_xy[(n.ref, p.key)] = (x + dx, y + dy)
    if not moved: return
    for i, w in enumerate(sch.wires):
        ends = nets_of.get(w.net, [])
        if not any(n.ref in moved for n, _p in ends): continue
        drv = next(((n, p) for n, p in ends if p.out), ends[0])
        dx0, dy0 = sch.pin_xy[(drv[0].ref, drv[1].key)]
        right = drv[1].side == "R" if drv[0].kind in ("chip", "block") else drv[0].kind == "in"
        tx = dx0 + (14 if right else -14) + 5 * (w.nid % 5) * (1 if right else -1)
        ys = [sch.pin_xy[(n.ref, p.key)][1] for n, p in ends]
        segs, dots = [], []
        if max(ys) > min(ys): segs.append([(tx, min(ys)), (tx, max(ys))])
        for (n, p), y in zip(ends, ys):
            segs.append([(sch.pin_xy[(n.ref, p.key)][0], y), (tx, y)])
            if min(ys) < y < max(ys): dots.append((tx, y))
        sch.wires[i] = Wire(w.net, w.name, w.nid, segs, dots)
    sch.x0 = min(0, min(n.x - 60 for n in sch.nodes)); sch.y0 = min(0, min(n.y - 30 for n in sch.nodes))
    sch.width = max(sch.width, max(n.x + n.w + 60 for n in sch.nodes)); sch.height = max(sch.height, max(n.y + n.h + 30 for n in sch.nodes))



# =====================================================================================================================
def net_color(v):
    return ON if v == 1 else OFF if v == 0 else UNK


def draw(r, sch, value=None, sel=None, hot=None, colors=None, focus=None):
    """value(net) -> 0 / 1 / None gives the live colour; sel is the number of the highlighted net; hot the net whose pins get a yellow ring.
    colors: {signal name: "#rrggbb"} wires the user coloured (they replace the live colour); focus: the number of one wire to trace - every
    other wire is greyed out."""
    value = value or (lambda net: None)
    colors = colors or {}
    for n in sch.nodes:
        if n.kind == "chip": _chip(r, sch, n, value, hot)
        elif n.kind == "block": _block(r, sch, n, value)
        else: _terminal(r, n, value)
    for w in sch.wires:
        v = value(w.net); live = net_color(v) if v is not None else UNK
        tags = ("wire", f"net:{w.nid}")
        hot_w = sel is not None and (w.nid in sel if isinstance(sel, (set, frozenset)) else w.nid == sel)
        dim = focus is not None and w.nid != focus
        own = colors.get(w.name)
        col = DIM if dim else (own or live)
        edge = None if dim else (WIRE_EDGE if own else None)
        wide = 3.6 if (focus is not None and not dim) else 2.4
        for s in w.segs:
            if hot_w: r.line(s, 6, "#facc15", tags)
            if edge: r.line(s, wide + 1.6, edge, tags)
            r.line(s, wide, col, tags)
        for d in w.dots:
            if edge: r.circle(d[0], d[1], 3.6, edge, edge, 0.5, tags)
            r.circle(d[0], d[1], 2.8, col, col, 0.5, tags)
    for n in sch.nodes:
        if n.kind in ("in", "out"): _connector(r, n, value, colors, focus, sch)
    for n in sch.nodes:                                                  # the signal inside each pin leg, up to the tip where the wire starts
        if n.kind not in ("chip", "block"): continue
        for p in n.pins:
            if p.net is None or p.net in TIES: continue
            x, y = sch.pin_xy[(n.ref, p.key)]; edge_x = n.x if p.side == "L" else n.x + n.w
            v = value(p.net); live = net_color(v) if v is not None else UNK
            if focus is not None and sch.nid_of.get(p.net) != focus: col, edge = DIM, None
            else:
                own = colors.get(sch.plan.name(p.net)); col, edge = own or live, (WIRE_EDGE if own else None)
            if edge: r.line([(edge_x, y), (x, y)], 4.0, edge)
            r.line([(edge_x, y), (x, y)], 2.4, col)
    if not sch.xray:                                                     # the signal's name above the leg of the pin that drives it (trace a wire by name)
        for n in sch.nodes:
            if n.kind != "chip": continue
            for p in n.pins:
                if not p.out or p.net is None or p.net in TIES: continue
                if sch.nid_of.get(p.net) is None: continue
                x, y = sch.pin_xy[(n.ref, p.key)]
                if focus is not None and sch.nid_of.get(p.net) != focus: continue
                r.text(x + (-3 if p.side == "L" else 3), y - 7, sch.plan.name(p.net), 7.5, MUTED_LABEL, True, "se" if p.side == "L" else "sw")


def tie_paths(sch, n):
    """[(rail, polyline)]: every pin of chip n that is tied to VCC or GND is wired to the ONE VCC / GND pin of the chip (never a symbol per pin)."""
    ch = n.chip; out = []
    if ch is None: return out
    cat = ch.chip; body_top, body_bot = n.y + n.top - 7, n.y + n.bot + 7
    for rail, pin in ((VCC, cat.vcc), (GND, cat.gnd)):
        pw = next(p for p in n.pins if p.key == str(pin)); sx, sy = sch.pin_xy[(n.ref, pw.key)]
        def lane(side, k): return (n.x - LEG - 5 - k * 5) if side == "L" else (n.x + n.w + LEG + 5 + k * 5)
        k = 0 if rail == GND else 1
        for p in n.pins:
            if p.net != rail or p.key == pw.key: continue
            tx, ty = sch.pin_xy[(n.ref, p.key)]
            lx, px = lane(p.side, k), lane(pw.side, k)
            pts = [(tx, ty), (lx, ty)]
            if p.side != pw.side:                                       # round the top (VCC) or the bottom (GND) of the chip to the other side
                yv = body_top - 3 * k if rail == VCC else body_bot + 3 * k
                pts += [(lx, yv), (px, yv)]
            pts += [(px, sy), (sx, sy)]
            out.append((rail, pts))
    return out


def _vcc_gnd_marks(r, n, x0, x1):
    """Logisim's tiny VCC / GND marks beside the two power pins: one of each on the whole chip, nowhere else."""
    cat = n.chip.chip
    for text, pin in (("VCC", cat.vcc), ("GND", cat.gnd)):
        p = next(q for q in n.pins if q.key == str(pin))
        r.rtext(x0 + 7 if p.side == "L" else x1 - 7, n.y + p.dy, text, 5, "#d1d5db", False)


def _chip(r, sch, n, value, hot):
    """A chip drawn like Logisim's TTL parts: dark body, a notch at the top, a square on every pin, the part number turned on its side."""
    ch = n.chip; plan = sch.plan
    x0, x1, y0, y1 = n.x, n.x + n.w, n.y + n.top, n.y + n.bot
    r.rect(x0, y0, x1, y1, BODY, BODY_EDGE, 1.6, ("node", f"node:{n.ref}"))
    cx = x0 + n.w / 2
    r.polygon([(cx + 5 * math.cos(t * math.pi / 10), y0 + 5 * math.sin(t * math.pi / 10)) for t in range(0, 11)], "#15161a", "#15161a", 0.5)      # the notch
    r.text(x0 + n.w / 2, y0 - 8, n.title, 9, OUTLINE, True, "c")
    if not n.xray:
        r.rtext(x0 + n.w / 2, (y0 + y1) / 2, ch.part, 13, "#ffffff", True, ("node", f"node:{n.ref}"))
        _vcc_gnd_marks(r, n, x0, x1)
    else:
        from vibesimulation.workspaces.logisim.ic import xray as X
        X.draw_inside(r, sch, n, value)
        r.text(x0 + n.w / 2, y1 + 11, f"{ch.part}  ·  {ch.chip.title if len(ch.chip.title) < 44 else ch.chip.title[:42] + '…'}", 10, OUTLINE, True, "c")
    for p in n.pins:
        edge = x0 if p.side == "L" else x1; y = n.y + p.dy
        tie = p.net in TIES
        col = PWR_RED if p.net == VCC else PWR_BLUE if p.net == GND else None
        same = hot is not None and p.net == hot and not tie
        ring = (ch.ref, int(p.key)) in plan.edited
        _leg(r, edge, edge - LEG if p.side == "L" else edge + LEG, y, "#facc15" if same else (col if (tie and p.key not in (str(ch.chip.vcc), str(ch.chip.gnd))) else PINC),
             "#f97316" if ring else "#facc15" if same else "#6b7280", 2.2 if (ring or same) else 0.8, ("pin", f"pin:{ch.ref}:{p.key}"))
        if n.xray: r.text(edge + (9 if p.side == "L" else -9), y, p.key, 6.5, "#e5e7eb", True, "w" if p.side == "L" else "e", ("pin", f"pin:{ch.ref}:{p.key}"))
    if ch.used() < len(ch.slots):
        r.text(x0 + n.w / 2, y1 + (27 if n.xray else 12), f"{ch.used()}/{len(ch.slots)} gates used", 8.5, "muted", False, "n")


def _block(r, sch, n, value):
    x0, y0, x1, y1 = n.x, n.y + n.top, n.x + n.w, n.y + n.bot
    fill = "#fde68a" if n.ext.kind == "block" else "#e4e4e7"
    r.rect(x0, y0, x1, y1, fill, BODY_EDGE, 1.3, ("node", f"node:{n.ref}"))
    r.text((x0 + x1) / 2, y0 - 8, n.title, 8.5, OUTLINE, True, "c")
    for p in n.pins:
        edge = x0 if p.side == "L" else x1; x, y = sch.pin_xy[(n.ref, p.key)]
        _leg(r, edge, x, n.y + p.dy, PINC, "#52525b", 0.8, ("pin", f"pin:{n.ref}:{p.key}"))
        r.text(edge + (6 if p.side == "L" else -6), n.y + p.dy, p.text, 6.5, "#111827", False, "w" if p.side == "L" else "e")


MUTED_LABEL = "#9ca3af"


def rrect(x0, y0, x1, y1, rad, steps=5):
    """Corner points of a rounded rectangle (a polygon both renderers can draw)."""
    pts = []
    for cx, cy, a0 in ((x1 - rad, y0 + rad, -90), (x1 - rad, y1 - rad, 0), (x0 + rad, y1 - rad, 90), (x0 + rad, y0 + rad, 180)):
        for i in range(steps + 1):
            t = math.radians(a0 + 90 * i / steps); pts.append((cx + rad * math.cos(t), cy + rad * math.sin(t)))
    return pts


def _leg(r, x_edge, x_tip, y, fill, edge, width, tags):
    """A pin: a short rounded metal leg from the body edge out to the tip where the wire starts."""
    lo, hi = min(x_edge, x_tip), max(x_edge, x_tip)
    r.polygon(rrect(lo - (2 if x_tip > x_edge else 0), y - PINW, hi + (0 if x_tip > x_edge else 2), y + PINW, PINW), fill, edge, width, tags)


def _terminal(r, n, value):
    """An input or output pin of the circuit: a rounded plate with the live value, and a round connector on the side the wire leaves from."""
    e = n.ext; v = value(e.pins["out" if n.kind == "in" else "anode"])
    x0, y0, x1, y1 = n.x, n.y, n.x + n.w, n.y + n.h; ym = (y0 + y1) / 2
    live = net_color(v) if v is not None else UNK
    if n.kind == "in":
        bx0, bx1 = x0, x1 - 10
        r.polygon(rrect(bx0, y0, bx1, y1, 6), "#f4f4f5", "#9ca3af", 1.2, ("ext", f"ext:{n.ref}"))
        r.line([(bx1, ym), (x1, ym)], 2.4, live, ("ext", f"ext:{n.ref}"))
        r.text(x0 - 6, ym, n.title, 9, OUTLINE, True, "e")
        r.text((bx0 + bx1) / 2, ym, "—" if v is None else str(v), 9.5, ON if v == 1 else "#3f3f46", True, "c", ("ext", f"ext:{n.ref}"))
    else:
        bx0, bx1 = x0 + 10, x1
        r.polygon(rrect(bx0, y0, bx1, y1, 6), "#f4f4f5", "#9ca3af", 1.2, ("ext", f"ext:{n.ref}"))
        r.line([(x0, ym), (bx0, ym)], 2.4, live, ("ext", f"ext:{n.ref}"))
        r.text(x1 + 6, ym, n.title, 9, OUTLINE, True, "w")
        r.text((bx0 + bx1) / 2, ym, "—" if v is None else str(v), 9.5, ON if v == 1 else "#3f3f46", True, "c", ("ext", f"ext:{n.ref}"))


def _connector(r, n, value, colors, focus, sch):
    """The round connector at the wire end of a terminal, drawn after the wires so the wire and the terminal meet without a gap."""
    e = n.ext; net = e.pins["out" if n.kind == "in" else "anode"]; v = value(net)
    x, y = sch.pin_xy[(n.ref, "out" if n.kind == "in" else "anode")]
    if focus is not None and sch.nid_of.get(net) != focus: col = DIM
    else: col = colors.get(sch.plan.name(net)) or (net_color(v) if v is not None else UNK)
    r.circle(x, y, 4.2, col, "#ffffff", 1.4, ("pin", f"ext:{n.ref}"))


def to_png(sch, value=None, scale=1.5, colors=None):
    from vibesimulation.common.png_writer import LIGHT, PilRenderer, canvas
    im, d, tf = canvas(sch.extent(), scale, 12, "#f4f4f5")
    draw(PilRenderer(d, tf, scale, LIGHT), sch, value, colors=colors)
    return im
