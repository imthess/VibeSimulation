"""x and z values (1.5.3): variables start as x, four-value operators, ===, casez / casex, tri-state and multi-driver nets, x through a circuit.
The expected lines are exactly what Icarus Verilog 12 prints for the same source (see iverilog_diff.py), so this test needs no Icarus."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.verilog.core.tb import run_testbench
from vibesimulation.workspaces.verilog.export.vcd import to_vcd, parse_vcd

CASES = {
 "ternary x": [
  "\nmodule tb;\nreg c; reg [3:0] a,b,y;\ninitial begin\nc=1'bx; a=4'b1100; b=4'b1010; y=c?a:b; $display(\"%b\", y);\n$finish;\nend\nendmodule\n",
  [
   "1xx0"
  ]
 ],
 "x propagation": [
  "\nmodule tb;\nreg [3:0] a,b;\ninitial begin\na=4'b10x1; b=4'b0011; $display(\"%b %b %b %b\", a+b, a&b, a|b, a^b);\n$finish;\nend\nendmodule\n",
  [
   "xxxx 00x1 1011 10x0"
  ]
 ],
 "case equality": [
  "\nmodule tb;\nreg [3:0] a;\ninitial begin\na=4'b1x0z; $display(\"%b %b %b %b\", a===4'b1x0z, a==4'b1x0z, a!==4'b1x0z, a!=4'b1x0z);\n$finish;\nend\nendmodule\n",
  [
   "1 x 0 x"
  ]
 ],
 "division by zero": [
  "\nmodule tb;\nreg [3:0] a,b,y;\ninitial begin\na=4'd5; b=0; y=a/b; $display(\"%b\", y);\n$finish;\nend\nendmodule\n",
  [
   "xxxx"
  ]
 ],
 "bit select out of range": [
  "\nmodule tb;\nreg [3:0] a;\ninitial begin\na=4'b1010; $display(\"%b %b\", a[5], a[3]);\n$finish;\nend\nendmodule\n",
  [
   "x 1"
  ]
 ],
 "format x z": [
  "\nmodule tb;\nreg [7:0] a; reg [3:0] b;\ninitial begin\na=8'bx0z1_1x0z; $display(\"%b %h %d\", a, a, a); b=4'bzzzz; $display(\"%h %d\", b, b);\n$finish;\nend\nendmodule\n",
  [
   "x0z11x0z XX   X",
   "z  z"
  ]
 ],
 "casez casex": [
  "\nmodule tb;\nreg [3:0] a;\ninitial begin\na=4'b1010; casez(a) 4'b1???: $display(\"z-hit\"); default: $display(\"z-miss\"); endcase a=4'b10x0; casex(a) 4'b10?0: $display(\"x-hit\"); default: $display(\"x-miss\"); endcase\n$finish;\nend\nendmodule\n",
  [
   "z-hit",
   "x-hit"
  ]
 ],
 "memory x": [
  "\nmodule tb;\nreg [3:0] m [0:3];\ninitial begin\n$display(\"%b\", m[1]); m[1]=1; $display(\"%b\", m[1]);\n$finish;\nend\nendmodule\n",
  [
   "xxxx",
   "0001"
  ]
 ],
 "tri-state": [
  "\nmodule tb;\nreg en; reg [3:0] d; wire [3:0] bus; assign bus = en ? d : 4'bz;\ninitial begin\nen=0; #1 $display(\"%b\", bus); en=1; d=4'b1010; #1 $display(\"%b\", bus); en=0; #1 $display(\"%b\", bus);\n$finish;\nend\nendmodule\n",
  [
   "zzzz",
   "1010",
   "zzzz"
  ]
 ],
 "multi driver": [
  "\nmodule tb;\nreg a,b; wire w; assign w=a; assign w=b;\ninitial begin\na=1; b=0; #1 $display(\"%b\", w); a=1'bz; #1 $display(\"%b\", w); b=1'bz; #1 $display(\"%b\", w);\n$finish;\nend\nendmodule\n",
  [
   "x",
   "0",
   "z"
  ]
 ],
 "x init and reset": [
  "\nmodule tb;\nreg clk, rst; reg [3:0] q; always @(posedge clk) if (rst) q<=0; else q<=q+1;\ninitial begin\nrst=1; #1 clk=0; #1 clk=1; #1 $display(\"%b\", q); rst=0; #1 clk=0; #1 clk=1; #1 $display(\"%b\", q);\n$finish;\nend\nendmodule\n",
  [
   "0000",
   "0001"
  ]
 ],
 "x until written": [
  "\nmodule tb;\nreg [3:0] a; reg [3:0] b; reg [3:0] c;\ninitial begin\n$display(\"%b %d %h\", a, a, a); a=5; $display(\"%b %d %h\", a, a, a); b = a + c; $display(\"%b\", b); a[1]=1'bx; $display(\"%b %h %d\", a, a, a);\n$finish;\nend\nendmodule\n",
  [
   "xxxx  x x",
   "0101  5 5",
   "xxxx",
   "01x1 X  X"
  ]
 ],
 "x in if and loop": [
  "\nmodule tb;\nreg a; integer i;\ninitial begin\nif (a) $display(\"t\"); else $display(\"f\"); if (!a) $display(\"nt\"); else $display(\"nf\"); i=0; while (a) begin i=i+1; end $display(\"i=%0d\", i);\n$finish;\nend\nendmodule\n",
  [
   "f",
   "nf",
   "i=0"
  ]
 ],
 "x logic ops": [
  "\nmodule tb;\nreg [3:0] a, b;\ninitial begin\na=4'b1x0z; b=4'b11xx; $display(\"%b %b %b %b %b\", a&b, a|b, a^b, ~a, a~^b); $display(\"%b %b %b\", &a, |a, ^a); $display(\"%b %b %b\", a&&b, a||b, !a);\n$finish;\nend\nendmodule\n",
  [
   "1x0x 11xx 0xxx 0x1x 1xxx",
   "0 1 x",
   "1 1 0"
  ]
 ],
 "x compare ops": [
  "\nmodule tb;\nreg [3:0] a, b;\ninitial begin\na=4'b1x01; b=4'b1x01; $display(\"%b %b %b %b\", a==b, a!=b, a===b, a!==b); b=4'b0x01; $display(\"%b %b\", a==b, a!=b); $display(\"%b %b %b %b\", a<4'd3, a>=4'd3, a==4'd9, 4'd9==4'd9);\n$finish;\nend\nendmodule\n",
  [
   "x x 1 0",
   "0 1",
   "x x x 1"
  ]
 ],
 "x shifts and concat": [
  "\nmodule tb;\nreg [3:0] a; reg [1:0] n;\ninitial begin\na=4'b10x1; $display(\"%b %b %b %b\", a<<1, a>>1, a>>>1, {a, 2'b0z}); n=2'bx0; $display(\"%b\", a<<n); $display(\"%b\", {2{a[1:0]}});\n$finish;\nend\nendmodule\n",
  [
   "0x10 010x 010x 10x10z",
   "xxxx",
   "x1x1"
  ]
 ],
 "x selects": [
  "\nmodule tb;\nreg [3:0] a, b; reg i;\ninitial begin\na=4'b1010; i=1'bx; $display(\"%b %b %b\", a[i], a[5], a[5:2]); b=a; b[i]=1; $display(\"%b\", b); $display(\"%b\", a[2+:3]);\n$finish;\nend\nendmodule\n",
  [
   "x x xx10",
   "1010",
   "x10"
  ]
 ],
 "x in memory": [
  "\nmodule tb;\nreg [3:0] m [0:3]; reg i;\ninitial begin\n$display(\"%b\", m[1]); m[1]=7; $display(\"%b %b\", m[1], m[2]); i=1'bx; $display(\"%b\", m[i]); m[i]=3; $display(\"%b\", m[1]); $display(\"%b\", m[9]);\n$finish;\nend\nendmodule\n",
  [
   "xxxx",
   "0111 xxxx",
   "xxxx",
   "0111",
   "xxxx"
  ]
 ],
 "x case": [
  "\nmodule tb;\nreg [3:0] a;\ninitial begin\na=4'b1x0z; case (a) 4'b1x0z: $display(\"exact\"); default: $display(\"none\"); endcase casez (a) 4'b1x0?: $display(\"z-wild\"); default: $display(\"no z-wild\"); endcase casex (a) 4'b1xxx: $display(\"x-wild\"); default: $display(\"no x-wild\"); endcase\n$finish;\nend\nendmodule\n",
  [
   "exact",
   "z-wild",
   "x-wild"
  ]
 ],
 "x posedge negedge": [
  "\nmodule tb;\nreg c;\ninitial begin\nfork begin forever @(posedge c) $display(\"pos %0t\", $time); end begin forever @(negedge c) $display(\"neg %0t\", $time); end begin #1 c=0; #1 c=1; #1 c=1'bx; #1 c=1; #1 c=0; #1 c=1'bz; #1 c=0; end join_none #20 $finish;\n$finish;\nend\nendmodule\n",
  [
   "neg 1",
   "pos 2",
   "neg 3",
   "pos 4",
   "neg 5",
   "pos 6",
   "neg 7"
  ]
 ],
 "x ternary merge": [
  "\nmodule tb;\nreg c, d; reg [3:0] a, b, y;\ninitial begin\na=4'b1100; b=4'b1010; y = c ? a : b; $display(\"%b\", y); y = d ? a : a; $display(\"%b\", y); y = c ? 4'bxx11 : 4'bx011; $display(\"%b\", y);\n$finish;\nend\nendmodule\n",
  [
   "1xx0",
   "1100",
   "xx11"
  ]
 ],
 "x display formats": [
  "\nmodule tb;\nreg [7:0] a, b, c, d;\ninitial begin\na=8'b1x0z_x01x; $display(\"%b|%o|%h|%d|%0d|%0h|%x\", a, a, a, a, a, a, a); b=8'bxxxxxxxx; $display(\"%b|%h|%d|%0d\", b, b, b, b); c=8'bzzzzzzzz; $display(\"%h|%d\", c, c); d=8'b0000_x000; $display(\"%h|%d|%0h\", d, d, d);\n$finish;\nend\nendmodule\n",
  [
   "1x0zx01x|XXX|XX|  X|X|XX|XX",
   "xxxxxxxx|xx|  x|x",
   "zz|  z",
   "0X|  X|X"
  ]
 ],
 "x arithmetic": [
  "\nmodule tb;\nreg [3:0] a, b;\ninitial begin\na=4'b01x1; b=4'd3; $display(\"%b %b %b %b %b\", a+b, a-b, a*b, a/b, a%b); $display(\"%b\", -a); $display(\"%b\", a ** 2); a=5; b=0; $display(\"%b %b\", a/b, a%b);\n$finish;\nend\nendmodule\n",
  [
   "xxxx xxxx xxxx xxxx xxxx",
   "xxxx",
   "xxxx",
   "xxxx xxxx"
  ]
 ],
 "x signed context": [
  "\nmodule tb;\nreg signed [3:0] a, b; reg signed [7:0] c, d, e;\ninitial begin\na=-4'sd3; b=4'sbx1x0; c = a + b; $display(\"%b\", c); d = {{4{a[3]}}, a}; $display(\"%b\", d); e = a; $display(\"%b\", e);\n$finish;\nend\nendmodule\n",
  [
   "xxxxxxxx",
   "11111101",
   "11111101"
  ]
 ],
 "x dut combinational": [
  "\nmodule tb;\nreg [3:0] a, b; wire [3:0] y_and, y_or, y_xor; assign y_and = a & b; assign y_or = a | b; assign y_xor = a ^ b;\ninitial begin\na=4'b1100; b=4'bx1x0; #1 $display(\"%b %b %b\", y_and, y_or, y_xor); a=4'b0011; #1 $display(\"%b %b %b\", y_and, y_or, y_xor);\n$finish;\nend\nendmodule\n",
  [
   "x100 11x0 x0x0",
   "00x0 x111 x1x1"
  ]
 ],
 "x dut adder": [
  "\nmodule tb;\nreg [3:0] a, b; wire [3:0] s; assign s = a + b;\ninitial begin\na=4'd3; #1 $display(\"%b\", s); b=4'd4; #1 $display(\"%b\", s); b=4'bx; #1 $display(\"%b\", s);\n$finish;\nend\nendmodule\n",
  [
   "xxxx",
   "0111",
   "xxxx"
  ]
 ],
 "x dut mux": [
  "\nmodule tb;\nreg [3:0] a, b; reg sel; wire [3:0] y; assign y = sel ? a : b;\ninitial begin\na=4'b1010; b=4'b1011; sel=1'b1; #1 $display(\"%b\", y); sel=1'bx; #1 $display(\"%b\", y); sel=0; #1 $display(\"%b\", y);\n$finish;\nend\nendmodule\n",
  [
   "1010",
   "101x",
   "1011"
  ]
 ],
 "x dut flipflop": [
  "\nmodule tb;\nreg clk, d; wire q; reg r; assign q = r; always @(posedge clk) r <= d;\ninitial begin\n#1 $display(\"%b\", q); #1 clk=0; d=1; #1 clk=1; #1 $display(\"%b\", q); d=1'bx; #1 clk=0; #1 clk=1; #1 $display(\"%b\", q);\n$finish;\nend\nendmodule\n",
  [
   "x",
   "1",
   "x"
  ]
 ],
 "tri-state bus two drivers": [
  "\nmodule tb;\nreg e1, e2; reg [3:0] d1 = 4'b0110, d2 = 4'b1010; wire [3:0] bus; assign bus = e1 ? d1 : 4'bz; assign bus = e2 ? d2 : 4'bz;\ninitial begin\ne1=0; e2=0; #1 $display(\"%b\", bus); e1=1; #1 $display(\"%b\", bus); e1=0; e2=1; #1 $display(\"%b\", bus); e1=1; #1 $display(\"%b\", bus); d2=4'b0110; #1 $display(\"%b\", bus); e2=0; #1 $display(\"%b\", bus);\n$finish;\nend\nendmodule\n",
  [
   "zzzz",
   "0110",
   "1010",
   "xx10",
   "0110",
   "0110"
  ]
 ],
 "tri-state into logic": [
  "\nmodule tb;\nreg en; reg [3:0] d; wire [3:0] bus, inv; assign bus = en ? d : 4'bz; assign inv = ~bus;\ninitial begin\nen=0; #1 $display(\"%b %b\", bus, inv); en=1; d=4'b0101; #1 $display(\"%b %b\", bus, inv);\n$finish;\nend\nendmodule\n",
  [
   "zzzz xxxx",
   "0101 1010"
  ]
 ],
 "z literals": [
  "\nmodule tb;\nreg [3:0] a, b, c;\ninitial begin\na=4'bz; b=4'b1z0x; $display(\"%b %b %b\", a, b, a===4'bzzzz); c = a | 4'b1100; $display(\"%b\", c); $display(\"%b\", {a[1:0], b[1:0]});\n$finish;\nend\nendmodule\n",
  [
   "zzzz 1z0x 1",
   "11xx",
   "zz0x"
  ]
 ],
 "wire undriven is z": [
  "\nmodule tb;\nwire w; wire [1:0] v; reg a;\ninitial begin\n$display(\"%b %b\", w, v); a=1; #1 $display(\"%b\", v);\n$finish;\nend\nendmodule\n",
  [
   "z zz",
   "zz"
  ]
 ],
 "array of regs index x": [
  "\nmodule tb;\ninteger i; reg [3:0] idx; reg [7:0] m [0:3]; initial m[2]=7; initial m[0]=0;\ninitial begin\ni=2; $display(\"%d\", m[i]); idx=4'bx; m[idx]=1; $display(\"%d\", m[0]);\n$finish;\nend\nendmodule\n",
  [
   "  7",
   "  0"
  ]
 ],
 "compare x": [
  "\nmodule tb;\nreg [3:0] a;\ninitial begin\na=4'bx; $display(\"%b %b %b\", a==0, a<1, a===4'bx); if (a) $display(\"t\"); else $display(\"f\");\n$finish;\nend\nendmodule\n",
  [
   "x x 1",
   "f"
  ]
 ],
 "posedge x": [
  "\nmodule tb;\nreg c; integer n=0; always @(posedge c) n=n+1;\ninitial begin\nc=1'bx; #1 c=1; #1 c=0; #1 $display(\"%d\", n);\n$finish;\nend\nendmodule\n",
  [
   "          1"
  ]
 ]
}

bad = 0
for name, (src, want) in CASES.items():
    r = run_testbench(src, top="tb")
    got = [l for l in r.lines if l.strip()]
    if r.error or got != want: bad += 1; print("FAIL", name, r.error or "", "\n  want", want, "\n  got ", got)

def check(name, ok):
    global bad
    if not ok: bad += 1; print("FAIL", name)

src = "module tb; reg [3:0] q; reg k; initial begin #1 q = 4'b10x1; #1 q = 5; k = 1'bz; #1 $finish; end endmodule"
r = run_testbench(src, top="tb")
check("an unknown value is kept in the waveform as a pair", r.waves["q"][0][1] == (15, 15) and (1, (11, 2)) in r.waves["q"] and r.waves["q"][-1][1] == 5)
w, back = parse_vcd(to_vcd(r))
check("the VCD writes x and z and reads them back", back["q"] == [(t, v) for t, v in r.waves["q"]] and back["k"][-1][1] == (0, 1))
r0 = run_testbench("module tb; reg [3:0] q; initial begin $display(\"%b\", q); $finish; end endmodule", top="tb", x_init=False)
check("x_init=False starts variables at 0", r0.lines == ["0000"])
r1 = run_testbench("module tb; reg [3:0] q; reg [3:0] r; initial begin r = 4'bx; $display(\"%b\", r); $finish; end endmodule", top="tb", x_init=False)
check("x_init=False still allows explicit x", r1.lines == ["xxxx"])
print(f"verilog_xz_test: {len(CASES) + 4 - bad} of {len(CASES) + 4} passed")
sys.exit(1 if bad else 0)
