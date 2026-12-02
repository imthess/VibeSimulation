"""The circuit part of a testbench with four values: a settle step that knows x and z.

The Logisim engine (`logisim/core`) has numbers and one error value; this module wraps it.  Every signal is a pair (a, b) (see val4.py).
  * a part whose inputs are all known is evaluated by the part itself, exactly as before;
  * gates work bit by bit (0 AND x = 0, 1 OR x = 1, everything else with an x gives x);
  * multiplexers, bit selectors, splitters, combiners and bit extenders pass the planes through (a multiplexer with an unknown select
    keeps the bits its inputs agree on);
  * every other part (adders, comparators, shifters ...) gives all x as soon as one input bit is unknown, like Verilog's operators;
  * a sequential part remembers whether its state is unknown: it is, until a clock edge (or a clear) loads a known value.
The result is the answer of a gate-level simulator: an `if` that was built as a multiplexer with an unknown select shows x
where a behavioural simulator would take the else branch.
"""
from vibesimulation.workspaces.logisim.core.bits import mask
from vibesimulation.workspaces.logisim.core.sim import LIMIT
from vibesimulation.workspaces.verilog.core.tb import val4 as V4

GATES = {"AND", "OR", "NAND", "NOR", "XOR", "XNOR", "NOT", "BUFFER"}
ROUTE = {"Splitter": (), "Combiner": (), "BitExtender": (), "Constant": (), "MUX": ("Sel", "En"), "BITSELECTOR": ("Sel",), "DEMUX": ("Sel", "En")}      # the control pins
STATELESS = {"RAM", "ROM"}                                        # memories are not tracked word by word: they count as known


def initial_unknown(circ):
    """Ids of the sequential parts whose state starts as x."""
    return {c.id for c in circ.flat().components if c.sequential and c.type_name not in STATELESS}


def _pair(v, w):
    if v is None: return V4.all_x(w)
    return (v[0] & mask(w), v[1] & mask(w)) if isinstance(v, tuple) else (v & mask(w), 0)


def _gate(c, ins, w):
    t = c.type_name
    if t in ("NOT", "BUFFER"):
        a, b = ins[0]; return V4.b_not(a, b, w) if t == "NOT" else (a, b)
    acc = ins[0]
    f = {"AND": V4.b_and, "NAND": V4.b_and, "OR": V4.b_or, "NOR": V4.b_or, "XOR": V4.b_xor, "XNOR": V4.b_xor}[t]
    for x in ins[1:]: acc = f(acc, x, w)
    return V4.b_not(*acc, w) if t in ("NAND", "NOR", "XNOR") else acc


def _eval(c, args4):
    """Outputs {port: (a, b)} of a combinational part from pair inputs."""
    outs = c.out_ports()
    if all(b == 0 for a, b in args4.values()):
        r = c.evaluate({k: a for k, (a, b) in args4.items()})
        return {p.name: _pair(r.get(p.name) if r else None, p.width) for p in outs}
    t = c.type_name
    if t in GATES:
        w = outs[0].width; ins = [args4[p.name] for p in c.in_ports() if p.name in args4]
        return {outs[0].name: _gate(c, ins, w)}
    if t in ROUTE:
        ctl = ROUTE[t]
        if not any(args4[k][1] for k in ctl if k in args4):
            ra = c.evaluate({k: a for k, (a, b) in args4.items()}); rb = c.evaluate({k: (a if k in ctl else b) for k, (a, b) in args4.items()})
            res = {p.name: (ra[p.name] & mask(p.width), rb[p.name] & mask(p.width)) for p in outs}
            if t == "BitExtender" and c.attrs["fill"] != "sign":                 # the fill bits are known 0 / 1, whatever the input is
                keep = mask(min(c.attrs["in_width"], c.attrs["out_width"])); a, b = res["Out"]; res["Out"] = (a, b & keep)
            return res
        if t == "MUX":                                                   # unknown select: keep what all the inputs agree on
            w = outs[0].width; ins = [args4[p.name] for p in c.in_ports() if p.name.startswith("In")]
            acc = ins[0]
            for x in ins[1:]: acc = V4.merge(acc, x, w)
            return {outs[0].name: acc}
    return {p.name: V4.all_x(p.width) for p in outs}


def simulate4(f, pins, st, unk):
    """Pair value of every signal of the flat circuit `f`."""
    v = {p.name: _pair(pins.get(p.name, (0, 0)), p.width) for p in f.inputs}
    for c in f.components:
        if not c.sequential: continue
        s = st.get(c.id) or c.init_state(); ports = {p.name: p for p in c.out_ports()}
        for n, x in c.outputs(s, {}).items():
            if n in c.state_outs and c.outs.get(n) is not None:
                w = ports[n].width; v[c.outs[n]] = V4.all_x(w) if c.id in unk else _pair(x, w)
    for c in f.order() or []:
        if c.sequential:
            s = st.get(c.id) or c.init_state(); args = {}; bad = False
            for p in c.in_ports():
                if p.name not in c.comb_in: continue
                sg = c.ins.get(p.name); a, b = _pair(v.get(sg), p.width) if sg is not None else (p.default or 0, 0)
                args[p.name] = a; bad |= bool(b)
            ports = {p.name: p for p in c.out_ports()}
            for n, x in c.outputs(s, args).items():
                if c.outs.get(n) is not None and n not in c.state_outs: v[c.outs[n]] = V4.all_x(ports[n].width) if bad else _pair(x, ports[n].width)
            continue
        args4 = {}
        for p in c.in_ports():
            sg = c.ins.get(p.name)
            if sg is not None: args4[p.name] = _pair(v.get(sg), p.width)
            elif not p.optional: args4[p.name] = V4.all_x(p.width)
            else: args4[p.name] = (p.default or 0, 0)
        for n, pr in _eval(c, args4).items():
            if c.outs.get(n) is not None: v[c.outs[n]] = pr
    for o in f.outputs:
        if o.floating: v.setdefault(o.name, V4.all_x(o.width))
    return v


def _perturbed(s):
    return {k: ((x ^ 0xFFFFFFFFFFFFFFFF) if isinstance(x, int) and k != "clk" and not isinstance(x, bool) else x) for k, x in s.items()}


def _step(c, s, v, tick, unknown):
    """New state of a sequential part, and whether it is still unknown. The part is stepped with the unknown input bits read as 0 and as 1
    (and, when its state is unknown, from two different old states): if the new state does not depend on the guess, it is known."""
    base = {}; alt = {}; vary = False
    for p in c.in_ports():
        sg = c.ins.get(p.name)
        if sg is None: base[p.name] = alt[p.name] = p.default; continue
        a, b = _pair(v.get(sg), p.width)
        base[p.name] = a & ~b; alt[p.name] = a | b if p.width == 1 else (a & ~b) | b
        vary |= bool(b)
    runs = [c.step(dict(s), dict(base), tick)]
    if vary: runs.append(c.step(dict(s), dict(alt), tick))
    if unknown:
        runs.append(c.step(_perturbed(s), dict(base), tick))
        if vary: runs.append(c.step(_perturbed(s), dict(alt), tick))
    keys = [k for k, x in runs[0].items() if k != "clk" and isinstance(x, int) and not isinstance(x, bool)]
    same = all(r[k] == runs[0][k] for r in runs[1:] for k in keys)
    return runs[0], not same


def settle4(circ, pins, st, unk, tick, limit=LIMIT):
    """-> (pair values {signal: (a, b)}, oscillating?). `st` and `unk` (the set of parts whose state is unknown) are updated in place."""
    f = circ.flat(); seq = [c for c in f.components if c.sequential]
    for _ in range(limit):
        v = simulate4(f, pins, st, unk)
        new = {}; now = set()
        for c in seq:
            ns, still = _step(c, st.get(c.id) or c.init_state(), v, tick, c.id in unk)
            new[c.id] = ns
            if still and c.type_name not in STATELESS: now.add(c.id)
        if all(new[c.id] == st.get(c.id) for c in seq) and now == unk: return v, False
        st.update(new); unk.clear(); unk |= now
    return simulate4(f, pins, st, unk), True
