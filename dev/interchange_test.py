"""Verilog <-> Logisim interchange: every built-in example goes both ways and must behave the same afterwards.

  Logisim example --(Verilog text)--> VLSI document        (what "Open in Verilog workspace" / Download .v does)
  VLSI example    --(.circ file)----> Logisim document     (what Download .circ + Open .circ does)
  VLSI example    --(project JSON)--> Logisim document     (what "Open in Logisim workspace" does)
Behaviour = the outputs for the same random input vectors (and clock ticks) from a fresh simulation."""
import os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.logisim.components import load_all; load_all()
from vibesimulation.product.examples import EXAMPLES
from vibesimulation.workspaces.logisim.core.document import Document
from vibesimulation.workspaces.verilog.project.document import VlsiDocument
from vibesimulation.workspaces.logisim.imports.logisim_in import circ_to_json
bad = 0; checked = 0


def ok(c, m):
    global bad
    if not c: bad += 1
    print("ok  " if c else "FAIL", m)


def trace(d, n=60, seed=3):
    """Outputs of the main circuit for n random input vectors. A pin called clk / clock / ck is driven low then high after each vector,
    and a circuit with its own Clock part gets two half ticks, so sequential circuits really run."""
    rnd = random.Random(seed); out = []
    ins = [(p.name, p.width) for p in d.circuit.inputs]; d.invals = {}; d.reset_sim();          # every pin low, every part fresh
    names = list(dict.fromkeys(p.name for p in d.circuit.outputs if not p.floating))
    clk = [nm for nm, w in ins if nm.lower() in ("clk", "clock", "ck")]
    def read():
        v = d.values(); out.append(tuple(v.get(nm) for nm in names))
    for i in range(n):
        vec = {nm: rnd.getrandbits(w) for nm, w in ins if nm not in clk}
        if i % 9 == 0: vec.update({nm: 1 for nm, w in ins if nm.lower() in ("rst", "reset", "clr")})          # now and then a reset
        d.set_inputs({**vec, **{c: 0 for c in clk}}); read()
        if clk: d.set_inputs({**vec, **{c: 1 for c in clk}}); read()
        if d.has_seq() and not clk: d.tick(2); read()
    return names, out


def same(a, b, what):
    try: ta, tb = trace(a), trace(b)
    except Exception as e: ok(False, f"{what}: {type(e).__name__}: {e}"); return
    key = lambda t: sorted(zip(t[0], zip(*t[1]))) if t[1] else []                  # compare by pin name, not by the order of the pins
    ta, tb = key(ta), key(tb)
    ok(ta == tb, f"{what}: 60 input vectors give the same outputs" if ta == tb else f"{what}: outputs differ")


for e in EXAMPLES:
    if e.section == "logisim":
        d = Document(); d.load_text(e.text) if '"circuits"' not in e.text[:200] else d.load_project(e.text)
        v = VlsiDocument(); v.load_project(d.project_text()) if len(d.circuits) > 1 else v.load_text(d.text)
        text = v.verilog_project()
        w = VlsiDocument(); errs = w.new_blank(text)
        ok(not errs and w.valid, f"{e.key}: its Verilog compiles ({errs[:1]})")
        if errs or not w.valid: continue
        same(d, w, f"{e.key}: Logisim -> Verilog -> circuit"); checked += 1
    elif e.section == "vlsi":
        v = VlsiDocument(); errs = v.new_blank(e.text)
        if errs or not v.valid: continue
        try: circ = v.circ_text()
        except Exception as ex: ok(False, f"{e.key}: .circ export failed: {ex}"); continue
        js, notes = circ_to_json(circ)
        l = Document(); l.load_project(js) if '"circuits"' in js[:200] else l.load_text(js)
        ok(l.valid, f"{e.key}: the .circ file opens in Logisim ({l.errors[:1]}; {len(notes)} notes)")
        if l.valid: same(v, l, f"{e.key}: Verilog -> .circ -> Logisim"); checked += 1
        l2 = Document(); l2.load_project(v.project_text()) if len(v.circuits) > 1 else l2.load_text(v.text)
        ok(l2.valid, f"{e.key}: the project JSON opens in Logisim")
        if l2.valid: same(v, l2, f"{e.key}: Verilog -> project JSON -> Logisim"); checked += 1

DESIGNS = {
 "gates": "module m(input [3:0] a, b, input c, output [3:0] y, z, output w); assign y = (a & b) | (~a & {4{c}}); assign z = a ^ b; assign w = &a | ^b; endmodule",
 "arith": "module m(input [3:0] a, b, input c, output [3:0] y, output [4:0] s, output lt, eq); assign y = c ? a : b; assign s = a + b; assign lt = a < b; assign eq = a == b; endmodule",
 "muldiv": "module m(input [3:0] a, b, output [7:0] p, output [3:0] q, r); assign p = a * b; assign q = b == 0 ? 4'd0 : a / b; assign r = b == 0 ? 4'd0 : a % b; endmodule",
 "signed": "module m(input signed [3:0] a, b, output signed [4:0] s, output signed [3:0] n, output lt); assign s = a + b; assign n = -a; assign lt = a < b; endmodule",
 "shift": "module m(input [7:0] a, input [2:0] n, output [7:0] l, r, output signed [7:0] sr); assign l = a << n; assign r = a >> n; assign sr = $signed(a) >>> n; endmodule",
 "route": "module m(input [3:0] a, b, output [7:0] y, output [3:0] z, output [1:0] w); assign y = {a, b}; assign z = {a[1:0], b[3:2]}; assign w = a[3:2] & b[1:0]; endmodule",
 "case mux": "module m(input [3:0] a, b, c, d, input [1:0] s, output reg [3:0] y); always @* case (s) 0: y = a; 1: y = b; 2: y = c; default: y = d; endcase endmodule",
 "priority": "module m(input [3:0] r, output reg [1:0] y, output reg v); always @* begin v = |r; if (r[3]) y = 3; else if (r[2]) y = 2; else if (r[1]) y = 1; else y = 0; end endmodule",
 "decoder": "module m(input [2:0] a, input en, output [7:0] y); assign y = en ? (8'd1 << a) : 8'd0; endmodule",
 "counter": "module m(input clk, rst, en, output reg [3:0] q); always @(posedge clk) if (rst) q <= 0; else if (en) q <= q + 1; endmodule",
 "shiftreg": "module m(input clk, d, output reg [3:0] q); always @(posedge clk) q <= {q[2:0], d}; endmodule",
 "fsm": "module m(input clk, rst, x, output y); reg [1:0] st; always @(posedge clk) if (rst) st <= 0; else case (st) 0: st <= x ? 1 : 0; 1: st <= x ? 2 : 0; default: st <= 0; endcase assign y = st == 2; endmodule",
 "register file": "module m(input clk, we, input [1:0] wa, ra, input [7:0] wd, output [7:0] rd); reg [7:0] mem [0:3]; always @(posedge clk) if (we) mem[wa] <= wd; assign rd = mem[ra]; endmodule",
 "rom": "module m(input [2:0] a, output reg [7:0] d); always @* case (a) 0: d = 8'h3F; 1: d = 8'h06; 2: d = 8'h5B; 3: d = 8'h4F; default: d = 8'h00; endcase endmodule",
 "generate chain": "module m(input [7:0] a, b, output [7:0] s, output c); wire [8:0] cc; assign cc[0] = 1'b0; genvar k; generate for (k=0;k<8;k=k+1) begin : g assign s[k] = a[k]^b[k]^cc[k]; assign cc[k+1] = (a[k]&b[k])|(cc[k]&(a[k]^b[k])); end endgenerate assign c = cc[8]; endmodule",
 "hierarchy": "module add1(input [3:0] a, output [3:0] y); assign y = a + 1; endmodule module m(input [3:0] a, output [3:0] y); wire [3:0] t; add1 u1(a, t); add1 u2(t, y); endmodule",
 "parameters": "module add #(parameter W = 4) (input [W-1:0] a, b, output [W:0] s); assign s = a + b; endmodule module m(input [7:0] a, b, output [8:0] s); add #(8) u(a, b, s); endmodule",
 "gate primitives": "module m(input a, b, c, output y, z); wire t; and g1(t, a, b); or g2(y, t, c); xor g3(z, a, c); endmodule",
 "parity": "module m(input [7:0] d, output p, ev); assign p = ^d; assign ev = ~^d; endmodule",
 "comparator": "module m(input [3:0] a, b, output gt, lt, eq); assign gt = a > b; assign lt = a < b; assign eq = a == b; endmodule",
 "sync reg enable": "module m(input clk, en, input [7:0] d, output reg [7:0] q); always @(posedge clk) if (en) q <= d; endmodule",
 "ff types": "module m(input clk, d, t, output reg q1, q2); always @(posedge clk) q1 <= d; always @(negedge clk) q2 <= q2 ^ t; endmodule",
}
for name, src in DESIGNS.items():
    v = VlsiDocument(); errs = v.new_blank(src)
    if errs or not v.valid: ok(False, f"{name}: does not compile {errs[:1]}"); continue
    try: circ = v.circ_text()
    except Exception as ex: ok(False, f"{name}: .circ export failed: {ex}"); continue
    js, notes = circ_to_json(circ)
    l = Document(); l.load_project(js) if '"circuits"' in js[:200] else l.load_text(js)
    ok(l.valid, f"{name}: the .circ file opens in Logisim ({l.errors[:1]}; {len(notes)} notes)")
    if l.valid: same(v, l, f"{name}: Verilog -> .circ -> Logisim"); checked += 1
    l2 = Document(); l2.load_project(v.project_text()) if len(v.circuits) > 1 else l2.load_text(v.text)
    if l2.valid:
        same(v, l2, f"{name}: Verilog -> project JSON -> Logisim"); checked += 1
        w = VlsiDocument(); errs = w.new_blank(VlsiDocument().__class__().verilog_project() if False else (lambda t: (lambda d: (d.load_project(t) if '"circuits"' in t[:200] else d.load_text(t), d.verilog_project())[1])(VlsiDocument()))(l2.project_text() if len(l2.circuits) > 1 else l2.text))
        ok(not errs and w.valid, f"{name}: Logisim -> Verilog compiles again ({errs[:1]})")
        if w.valid: same(l2, w, f"{name}: Logisim -> Verilog -> circuit"); checked += 1
print(f"interchange_test: {checked} round trips compared, {bad} problems")
sys.exit(1 if bad else 0)
