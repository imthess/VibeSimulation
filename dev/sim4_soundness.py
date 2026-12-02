"""Soundness of the four-value circuit step (verilog/core/tb/sim4.py).
For random circuits and random inputs with unknown bits: every output bit that sim4 calls known must have that value for EVERY way of
filling in the unknown input bits (checked with the ordinary two-value engine), and with no unknown bits sim4 must equal the two-value engine."""
import itertools, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.logisim.components import load_all; load_all()
import vibesimulation.workspaces.logisim.core.sim as CORE
import vibesimulation.workspaces.logisim.core.project as project, vibesimulation.workspaces.logisim.core.serializer as serializer
from vibesimulation.workspaces.verilog.core.parser import parse_modules
from vibesimulation.workspaces.verilog.core.elab import elaborate_ast
from vibesimulation.workspaces.verilog.core.tb import sim4

DESIGNS = {
 "gates": "module m(input [3:0] a, b, input c, output [3:0] y, z, output w); assign y = (a & b) | (~a & {4{c}}); assign z = a ^ b; assign w = &a | ^b; endmodule",
 "arith": "module m(input [3:0] a, b, input c, output [3:0] y, output [4:0] s, output lt); assign y = c ? a : b; assign s = a + b; assign lt = a < b; endmodule",
 "route": "module m(input [3:0] a, b, output [7:0] y, output [3:0] z, output [1:0] w); assign y = {a, b}; assign z = {a[1:0], b[3:2]}; assign w = a[3:2] & b[1:0]; endmodule",
 "mux": "module m(input [3:0] a, b, c, d, input [1:0] s, output reg [3:0] y); always @* case (s) 0: y = a; 1: y = b; 2: y = c; default: y = d; endcase endmodule",
 "shift": "module m(input [3:0] a, input [1:0] n, output [3:0] y, z); assign y = a << n; assign z = a >> 1; endmodule",
}
rnd = random.Random(7); bad = n = 0
for name, src in DESIGNS.items():
    mods, _ = parse_modules(src); order, _, _ = elaborate_ast(mods, "m"); circ = dict(order)["m"]
    ins = [(p.name, p.width) for p in circ.inputs]
    for _ in range(150):
        pins = {}; unknown = []
        for nm, w in ins:
            a = rnd.getrandbits(w); b = rnd.getrandbits(w) if rnd.random() < 0.5 else 0
            pins[nm] = (a, b); unknown += [(nm, i) for i in range(w) if b >> i & 1]
        if len(unknown) > 9: continue
        v4, _ = sim4.settle4(circ, pins, {}, set(), 1)
        outs = [(o.name, o.width) for o in circ.outputs]
        for fill in itertools.product((0, 1), repeat=len(unknown)):
            conc = {nm: pins[nm][0] & ~pins[nm][1] for nm, w in ins}
            for (nm, i), bit in zip(unknown, fill): conc[nm] |= bit << i
            v2, _ = CORE.settle(circ, conc, CORE.fresh(circ), 1)
            for o, w in outs:
                a, b = v4[o]
                for i in range(w):
                    if not b >> i & 1:
                        n += 1
                        if (a >> i & 1) != (v2[o] >> i & 1): bad += 1; print("UNSOUND", name, o, i, pins, fill) if bad < 6 else None
        v2, _ = CORE.settle(circ, {nm: pins[nm][0] & ~pins[nm][1] for nm, w in ins}, CORE.fresh(circ), 1)
        known = {nm: (a & ~b, 0) for nm, (a, b) in pins.items()}
        v4k, _ = sim4.settle4(circ, known, {}, set(), 1)
        for o, w in outs:
            n += 1
            if v4k[o] != (v2[o], 0): bad += 1; print("DIFFERS with no x", name, o, known, v4k[o], v2[o]) if bad < 6 else None
print(f"sim4_soundness: {n} output bits checked, {bad} wrong")
sys.exit(1 if bad else 0)
