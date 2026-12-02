"""Differential test: the same Verilog is run by VibeSimulation's own simulator and by the real Icarus Verilog (iverilog + vvp) and every
line printed by $display must match.  Icarus is only a reference for the tests; the app does not need it.
Where Icarus is found:  iverilog / vvp on PATH, or  VIBE_IVERILOG=<folder>  (a folder that holds  usr/bin/iverilog , e.g. a .deb unpacked with dpkg-deb -x).
Without Icarus the test is skipped (exit 0).        python dev/iverilog_diff.py [-v]"""
import os, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.verilog.core.tb import run_testbench

def find():
    root = os.environ.get("VIBE_IVERILOG")
    if root:
        u = os.path.join(root, "usr"); lib = os.path.join(u, "lib", "x86_64-linux-gnu", "ivl")
        if os.path.exists(os.path.join(u, "bin", "iverilog")): return [os.path.join(u, "bin", "iverilog"), "-B" + lib], [os.path.join(u, "bin", "vvp"), "-M" + lib]
    iv, vv = shutil.which("iverilog"), shutil.which("vvp")
    return ([iv], [vv]) if iv and vv else None

def icarus(src, ic, vv, std="2005"):
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "t.v"); open(f, "w").write(src)
        p = subprocess.run(ic + ["-g" + std, "-s", "tb", "-o", os.path.join(d, "t.vvp"), f], capture_output=True, text=True, timeout=60)
        if p.returncode and std == "2005": return icarus(src, ic, vv, "2012")           # join_any / join_none are SystemVerilog
        if p.returncode: return None, p.stderr.strip()
        q = subprocess.run(vv + [os.path.join(d, "t.vvp")], capture_output=True, text=True, timeout=60, cwd=d)
        return [l for l in q.stdout.split("\n") if l.strip() and "$finish called" not in l], ""

CASES = {}
def case(name, body, decl="", mods=""): CASES[name] = f"{mods}\nmodule tb;\n{decl}\ninitial begin\n{body}\n$finish;\nend\nendmodule\n"

case("add width wrap", 'a=4\'d9; b=4\'d9; y=a+b; $display("%d %b", y, y); s={1\'b0,a}+{1\'b0,b}; $display("%d", s);', "reg [3:0] a,b,y; reg [4:0] s;")
case("sub negative unsigned", 'a=3; b=5; y=a-b; $display("%d %h", y, y);', "reg [7:0] a,b,y;")
case("signed compare", 'a=-3; b=2; $display("%d %d %d", a<b, $signed(a)<$signed(b), a>b);', "reg signed [7:0] a,b;")
case("mixed signed unsigned", 'a=-1; b=1; $display("%d", a<b);', "reg signed [7:0] a; reg [7:0] b;")
case("shifts", 'a=8\'b1000_0001; $display("%b %b %b %b", a<<2, a>>2, a>>>2, $signed(a)>>>2);', "reg [7:0] a;")
case("shift signed", 'a=-8; $display("%d %d %d", a>>>1, a>>1, a<<<1);', "reg signed [7:0] a;")
case("reductions", 'a=8\'b1011_0110; $display("%b %b %b %b %b %b", &a, |a, ^a, ~&a, ~|a, ~^a);', "reg [7:0] a;")
case("concat replicate", 'a=4\'hA; b=2\'b01; $display("%b %h", {a,b,{2{b}}}, {2{a}});', "reg [3:0] a; reg [1:0] b;")
case("ternary x", 'c=1\'bx; a=4\'b1100; b=4\'b1010; y=c?a:b; $display("%b", y);', "reg c; reg [3:0] a,b,y;")
case("x propagation", 'a=4\'b10x1; b=4\'b0011; $display("%b %b %b %b", a+b, a&b, a|b, a^b);', "reg [3:0] a,b;")
case("case equality", 'a=4\'b1x0z; $display("%b %b %b %b", a===4\'b1x0z, a==4\'b1x0z, a!==4\'b1x0z, a!=4\'b1x0z);', "reg [3:0] a;")
case("logical ops", 'a=4; b=0; $display("%b %b %b %b", a&&b, a||b, !a, !b);', "integer a,b;")
case("division modulo", 'a=-7; b=2; $display("%d %d %d %d", a/b, a%b, 7/-2, 7%-2); c=17; d=5; $display("%d %d", c/d, c%d);', "integer a,b; reg [7:0] c,d;")
case("power", '$display("%d %d %d", 2**10, 3**4, (-2)**3);')
case("division by zero", 'a=4\'d5; b=0; y=a/b; $display("%b", y);', "reg [3:0] a,b,y;")
case("integer overflow 32", 'a=32\'hFFFF_FFFF; a=a+1; $display("%d", a); i=2147483647; i=i+1; $display("%d", i);', "reg [31:0] a; integer i;")
case("part select", 'a=16\'hABCD; $display("%h %h %b", a[15:8], a[7:4], a[0]); a[3:0]=4\'h1; $display("%h", a); $display("%h %h", a[4+:4], a[11-:4]);', "reg [15:0] a;")
case("bit select out of range", 'a=4\'b1010; $display("%b %b", a[5], a[3]);', "reg [3:0] a;")
case("format specifiers", 'a=8\'d200; $display("%d|%5d|%-5d|%05d|%0d|%h|%H|%o|%b|%0b|%x", a,a,a,a,a,a,a,a,a,a,a); $display("%s %c %%", "hi", 65);', "reg [7:0] a;")
case("format x z", 'a=8\'bx0z1_1x0z; $display("%b %h %d", a, a, a); b=4\'bzzzz; $display("%h %d", b, b);', "reg [7:0] a; reg [3:0] b;")
case("time and delays", '#5 $display("%0t %0d", $time, $time); #10 $display("%0d", $time);')
case("nonblocking order", 'a=1; b=2; a<=b; b<=a; #1 $display("%d %d", a, b);', "reg [3:0] a,b;")
case("blocking vs nb", 'a=1; a<=2; $display("%d", a); a=3; #1 $display("%d", a);', "reg [3:0] a;")
case("always star adder", 'a=3; b=4; #1 $display("%d", s); a=9; #1 $display("%d", s);', "reg [3:0] a,b; reg [4:0] s; always @* s=a+b;")
case("clock counter", '#100 $display("%d", q);', "reg clk=0; reg [3:0] q=0; always #5 clk=~clk; always @(posedge clk) q<=q+1;")
case("case statement", 'for (i=0;i<6;i=i+1) begin a=i; case(a) 0: y="A"; 1,2: y="B"; 4: y="C"; default: y="D"; endcase $display("%d %s", i, y); end', "integer i; reg [2:0] a; reg [7:0] y;")
case("casez casex", 'a=4\'b1010; casez(a) 4\'b1???: $display("z-hit"); default: $display("z-miss"); endcase a=4\'b10x0; casex(a) 4\'b10?0: $display("x-hit"); default: $display("x-miss"); endcase', "reg [3:0] a;")
case("function", 'r=f(5); $display("%d %d", r, f(3));', "integer r; function integer f(input integer n); begin if (n<=1) f=1; else f=n*f(n-1); end endfunction")
case("task", 'add(3,4,r); $display("%d", r); add(10,20,r); $display("%d", r);', "integer r; task add(input integer a, b, output integer s); begin s=a+b; end endtask")
case("generate for", '#1 $display("%b", y);', "wire [3:0] y; genvar g; generate for (g=0; g<4; g=g+1) begin: bits assign y[g] = (g%2==0); end endgenerate")
case("memory", 'for (i=0;i<4;i=i+1) m[i]=i*3; $display("%d %d %d", m[0], m[2], m[3]); m[1]=8\'hFF; $display("%h", m[1]);', "integer i; reg [7:0] m [0:3];")
case("memory x", '$display("%b", m[1]); m[1]=1; $display("%b", m[1]);', "reg [3:0] m [0:3];")
case("wire assign delay", 'a=0; #3 a=1; #1 $display("%b %b", a, y); #3 $display("%b %b", a, y);', "reg a; wire y; assign #2 y=a;")
case("tri-state", 'en=0; #1 $display("%b", bus); en=1; d=4\'b1010; #1 $display("%b", bus); en=0; #1 $display("%b", bus);', "reg en; reg [3:0] d; wire [3:0] bus; assign bus = en ? d : 4'bz;")
case("multi driver", 'a=1; b=0; #1 $display("%b", w); a=1\'bz; #1 $display("%b", w); b=1\'bz; #1 $display("%b", w);', "reg a,b; wire w; assign w=a; assign w=b;")
case("module instance", 'a=5; b=6; #1 $display("%d", s);', "reg [3:0] a,b; wire [4:0] s; add u(a,b,s);", "module add(input [3:0] x,y, output [4:0] z); assign z=x+y; endmodule")
case("parameter override", '#1 $display("%d %d", w1, w2);', "wire [7:0] w1, w2; k #(.V(5)) u1(w1); k u2(w2);", "module k #(parameter V=9)(output [7:0] o); assign o=V*2; endmodule")
case("localparam clog2", '$display("%d %d %d", $clog2(1), $clog2(5), $clog2(1024));')
case("while repeat forever", 'i=0; while (i<3) begin $display("w%d", i); i=i+1; end repeat (2) $display("r"); fork #1 $display("f1"); #2 $display("f2"); join $display("done");', "integer i;")
case("wait event", 'fork begin #5 e=1; end begin wait (e); $display("woke %0t", $time); end join', "reg e=0;")
case("named event", 'fork begin #3 -> ev; end begin @(ev); $display("ev %0t", $time); end join', "event ev;")
case("string compare", 's="abc"; $display("%s %d", s, s=="abc");', "reg [23:0] s;")
case("signed arithmetic widths", 'a=-4; b=3; y=a*b; $display("%d", y); y=a/b; $display("%d", y); z=a+b; $display("%d", z);', "reg signed [3:0] a,b; reg signed [7:0] y; reg signed [3:0] z;")
case("signed extension", 'a=-2; w=a; $display("%d %b", w, w); u=a; $display("%d %b", u, u);', "reg signed [3:0] a; reg signed [7:0] w; reg [7:0] u;")
case("unsigned extension assign", 'a=4\'b1010; w=a; $display("%b", w);', "reg [3:0] a; reg [7:0] w;")
case("cond expression width", 'a=4\'b1111; b=4\'b0001; y=(a+b)>>1; $display("%d", y); y2=(a+b+5\'d0)>>1; $display("%d", y2);', "reg [3:0] a,b; reg [7:0] y, y2;")
case("increment style", 'i=5; i=i+1; i+=2; $display("%d", i);', "integer i;")
case("real numbers", 'r=3.5; r=r*2; $display("%f %d", r, $rtoi(r)); i=$rtoi(7.9); $display("%d", i);', "real r; integer i;")
case("fork join_any", 'fork begin #3 $display("a%0t", $time); end begin #1 $display("b%0t", $time); end join_any $display("after %0t", $time); #5 $display("end");', "")
case("fork join_none", 'fork begin #2 $display("kid %0t", $time); end join_none $display("parent %0t", $time); #4 $display("end %0t", $time);', "")
case("fork nested", 'fork begin #1 $display("x"); fork #1 $display("y"); #2 $display("z"); join $display("xy"); end #5 $display("w"); join $display("done %0t", $time);', "")
case("recursion fib", 'for (i=0;i<8;i=i+1) $write("%0d ", fib(i)); $display("");', "integer i; function automatic integer fib(input integer n); begin if (n<2) fib=n; else fib=fib(n-1)+fib(n-2); end endfunction")
case("recursion gcd", '$display("%0d", gcd(48,18));', "function automatic integer gcd(input integer a, input integer b); begin if (b==0) gcd=a; else gcd=gcd(b, a%b); end endfunction")
case("compound ops", 'i=100; i-=1; i*=3; i/=2; i%=7; i<<=2; i>>=1; i|=8; i&=14; i^=5; $display("%0d", i); i++; i--; i++; $display("%0d", i); for (j=0;j<3;j++) $write("%0d", j); $display("");', "integer i, j;")
case("compound on slice", 'r=8'"'"'h0F; r[3:0]+=1; $display("%h", r); m[2]=5; m[2]+=3; $display("%0d", m[2]);', "reg [7:0] r; reg [7:0] m [0:3];")
case("event ping pong", 'fork begin repeat (3) begin #2 -> a; @(b); $display("got b %0t", $time); end end begin repeat (3) begin @(a); $display("got a %0t", $time); #1 -> b; end end join', "event a, b;")
case("real math", 'x=2.0; $display("%f %f %f", $sqrt(x*8.0), $pow(x,10.0), $floor(3.7)); $display("%0.3f", 1.0/3.0); $display("%e", 12345.678); $display("%g", 0.5);', "real x;")
case("real compare", 'x=1.5; y=2; if (x < y) $display("lt"); if (x*2 == 3) $display("eq"); $display("%d %d", x > 1, !x); i = x*3; $display("%0d", i);', "real x, y; integer i;")
case("real to int", '$display("%0d %0d %0d %0d", $rtoi(-2.7), $rtoi(2.7), $rtoi(1e3), $rtoi($itor(7)/2.0));', "")
case("real clock", 'clk=0; repeat (4) begin #(half) clk=~clk; $display("%0t %b", $time, clk); end', "real half; reg clk; initial half=2.5;")
case("string ops", 's="Hi!"; $display("%s|%0d|%h", s, s=="Hi!", s); t={s, "?"}; $display("%s", t);', "reg [23:0] s; reg [31:0] t;")

case("x init and reset", 'rst=1; #1 clk=0; #1 clk=1; #1 $display("%b", q); rst=0; #1 clk=0; #1 clk=1; #1 $display("%b", q);', "reg clk, rst; reg [3:0] q; always @(posedge clk) if (rst) q<=0; else q<=q+1;")
case("x until written", '$display("%b %d %h", a, a, a); a=5; $display("%b %d %h", a, a, a); b = a + c; $display("%b", b); a[1]=1\'bx; $display("%b %h %d", a, a, a);', "reg [3:0] a; reg [3:0] b; reg [3:0] c;")
case("x in if and loop", 'if (a) $display("t"); else $display("f"); if (!a) $display("nt"); else $display("nf"); i=0; while (a) begin i=i+1; end $display("i=%0d", i);', "reg a; integer i;")
case("x logic ops", 'a=4\'b1x0z; b=4\'b11xx; $display("%b %b %b %b %b", a&b, a|b, a^b, ~a, a~^b); $display("%b %b %b", &a, |a, ^a); $display("%b %b %b", a&&b, a||b, !a);', "reg [3:0] a, b;")
case("x compare ops", 'a=4\'b1x01; b=4\'b1x01; $display("%b %b %b %b", a==b, a!=b, a===b, a!==b); b=4\'b0x01; $display("%b %b", a==b, a!=b); $display("%b %b %b %b", a<4\'d3, a>=4\'d3, a==4\'d9, 4\'d9==4\'d9);', "reg [3:0] a, b;")
case("x shifts and concat", 'a=4\'b10x1; $display("%b %b %b %b", a<<1, a>>1, a>>>1, {a, 2\'b0z}); n=2\'bx0; $display("%b", a<<n); $display("%b", {2{a[1:0]}});', "reg [3:0] a; reg [1:0] n;")
case("x selects", 'a=4\'b1010; i=1\'bx; $display("%b %b %b", a[i], a[5], a[5:2]); b=a; b[i]=1; $display("%b", b); $display("%b", a[2+:3]);', "reg [3:0] a, b; reg i;")
case("x in memory", '$display("%b", m[1]); m[1]=7; $display("%b %b", m[1], m[2]); i=1\'bx; $display("%b", m[i]); m[i]=3; $display("%b", m[1]); $display("%b", m[9]);', "reg [3:0] m [0:3]; reg i;")
case("x case", 'a=4\'b1x0z; case (a) 4\'b1x0z: $display("exact"); default: $display("none"); endcase casez (a) 4\'b1x0?: $display("z-wild"); default: $display("no z-wild"); endcase casex (a) 4\'b1xxx: $display("x-wild"); default: $display("no x-wild"); endcase', "reg [3:0] a;")
case("x posedge negedge", 'fork begin forever @(posedge c) $display("pos %0t", $time); end begin forever @(negedge c) $display("neg %0t", $time); end begin #1 c=0; #1 c=1; #1 c=1\'bx; #1 c=1; #1 c=0; #1 c=1\'bz; #1 c=0; end join_none #20 $finish;', "reg c;")
case("x ternary merge", 'a=4\'b1100; b=4\'b1010; y = c ? a : b; $display("%b", y); y = d ? a : a; $display("%b", y); y = c ? 4\'bxx11 : 4\'bx011; $display("%b", y);', "reg c, d; reg [3:0] a, b, y;")
case("x display formats", 'a=8\'b1x0z_x01x; $display("%b|%o|%h|%d|%0d|%0h|%x", a, a, a, a, a, a, a); b=8\'bxxxxxxxx; $display("%b|%h|%d|%0d", b, b, b, b); c=8\'bzzzzzzzz; $display("%h|%d", c, c); d=8\'b0000_x000; $display("%h|%d|%0h", d, d, d);', "reg [7:0] a, b, c, d;")
case("x arithmetic", 'a=4\'b01x1; b=4\'d3; $display("%b %b %b %b %b", a+b, a-b, a*b, a/b, a%b); $display("%b", -a); $display("%b", a ** 2); a=5; b=0; $display("%b %b", a/b, a%b);', "reg [3:0] a, b;")
case("x signed context", 'a=-4\'sd3; b=4\'sbx1x0; c = a + b; $display("%b", c); d = {{4{a[3]}}, a}; $display("%b", d); e = a; $display("%b", e);', "reg signed [3:0] a, b; reg signed [7:0] c, d, e;")
case("x dut combinational", 'a=4\'b1100; b=4\'bx1x0; #1 $display("%b %b %b", y_and, y_or, y_xor); a=4\'b0011; #1 $display("%b %b %b", y_and, y_or, y_xor);', "reg [3:0] a, b; wire [3:0] y_and, y_or, y_xor; assign y_and = a & b; assign y_or = a | b; assign y_xor = a ^ b;")
case("x dut adder", 'a=4\'d3; #1 $display("%b", s); b=4\'d4; #1 $display("%b", s); b=4\'bx; #1 $display("%b", s);', "reg [3:0] a, b; wire [3:0] s; assign s = a + b;")
case("x dut mux", 'a=4\'b1010; b=4\'b1011; sel=1\'b1; #1 $display("%b", y); sel=1\'bx; #1 $display("%b", y); sel=0; #1 $display("%b", y);', "reg [3:0] a, b; reg sel; wire [3:0] y; assign y = sel ? a : b;")
case("x dut flipflop", '#1 $display("%b", q); #1 clk=0; d=1; #1 clk=1; #1 $display("%b", q); d=1\'bx; #1 clk=0; #1 clk=1; #1 $display("%b", q);', "reg clk, d; wire q; reg r; assign q = r; always @(posedge clk) r <= d;")

case("tri-state bus two drivers", 'e1=0; e2=0; #1 $display("%b", bus); e1=1; #1 $display("%b", bus); e1=0; e2=1; #1 $display("%b", bus); e1=1; #1 $display("%b", bus); d2=4\'b0110; #1 $display("%b", bus); e2=0; #1 $display("%b", bus);', "reg e1, e2; reg [3:0] d1 = 4\'b0110, d2 = 4\'b1010; wire [3:0] bus; assign bus = e1 ? d1 : 4\'bz; assign bus = e2 ? d2 : 4\'bz;")
case("tri-state into logic", 'en=0; #1 $display("%b %b", bus, inv); en=1; d=4\'b0101; #1 $display("%b %b", bus, inv);', "reg en; reg [3:0] d; wire [3:0] bus, inv; assign bus = en ? d : 4\'bz; assign inv = ~bus;")
case("z literals", 'a=4\'bz; b=4\'b1z0x; $display("%b %b %b", a, b, a===4\'bzzzz); c = a | 4\'b1100; $display("%b", c); $display("%b", {a[1:0], b[1:0]});', "reg [3:0] a, b, c;")
case("wire undriven is z", '$display("%b %b", w, v); a=1; #1 $display("%b", v);', "wire w; wire [1:0] v; reg a;")

case("alu casez", 'op=0; a=8\'d12; b=8\'d5; repeat (6) begin #1 $display("%0d %0d", op, y); op=op+1; end', "reg [2:0] op; reg [7:0] a, b; reg [7:0] y; always @* case (op) 0: y=a+b; 1: y=a-b; 2: y=a&b; 3: y=a|b; 4: y=a^b; default: y=~a; endcase")
case("sync counter with reset", 'rst=1; clk=0; repeat (3) #5 clk=~clk; rst=0; repeat (10) #5 clk=~clk; $display("%0d", q);', "reg clk, rst; reg [3:0] q; always @(posedge clk) if (rst) q<=0; else q<=q+1;")
case("async reset", 'rst=0; clk=0; #1 rst=1; #1 $display("%b", q); #1 rst=0; clk=1; #1 clk=0; #1 clk=1; #1 $display("%b", q);', "reg clk, rst; reg [3:0] q; always @(posedge clk or posedge rst) if (rst) q<=4\'b1010; else q<=q+1;")
case("shift register x flush", 'clk=0; d=1; repeat (5) begin #1 clk=1; #1 clk=0; $display("%b", sr); end', "reg clk, d; reg [3:0] sr; always @(posedge clk) sr <= {sr[2:0], d};")
case("mealy fsm", 'rst=1; clk=0; #1 clk=1; #1 clk=0; rst=0; x=1; #1 clk=1; #1 $display("%b %b", st, y); clk=0; x=0; #1 clk=1; #1 $display("%b %b", st, y); clk=0; x=1; #1 clk=1; #1 $display("%b %b", st, y);', "reg clk, rst, x; reg [1:0] st; wire y; always @(posedge clk) if (rst) st<=0; else case (st) 0: st <= x ? 1 : 0; 1: st <= x ? 2 : 0; default: st <= 0; endcase assign y = (st == 2);")
case("register file memory", 'we=1; for (i=0;i<4;i=i+1) begin #1 wa=i; wd=i*3; clk=1; #1 clk=0; end we=0; for (i=0;i<4;i=i+1) begin ra=i; #1 $display("%0d", rd); end ra=3; #1 $display("%0d", rd);', "reg clk, we; reg [1:0] wa, ra; reg [7:0] wd; reg [7:0] mem [0:3]; integer i; wire [7:0] rd = mem[ra]; always @(posedge clk) if (we) mem[wa] <= wd;")
case("instance with params", '#1 $display("%0d %0d", y8, y4);', "wire [7:0] y8; wire [3:0] y4; add1 #(8) u8(8\'d200, y8); add1 #(4) u4(4\'d15, y4);", "module add1 #(parameter W=4) (input [W-1:0] a, output [W-1:0] y); assign y = a + 1; endmodule")
case("generate adder chain", 'a=8\'d100; b=8\'d55; #1 $display("%0d %b", s, c);', "reg [7:0] a, b; wire [7:0] s; wire c; wire [8:0] cc; assign cc[0] = 1\'b0; genvar k; generate for (k=0;k<8;k=k+1) begin : g assign s[k] = a[k]^b[k]^cc[k]; assign cc[k+1] = (a[k]&b[k])|(cc[k]&(a[k]^b[k])); end endgenerate assign c = cc[8];")
case("signed arithmetic display", 'a=-8\'sd100; b=8\'sd27; $display("%0d %0d %0d %0d", a+b, a-b, a*b, a/b); $display("%0d %0d", a>>>2, a<<<1); $display("%0d", $signed(8\'hF0) + 8\'sd1);', "reg signed [7:0] a, b;")
case("concat lvalue", '{c, s} = 4\'d9 + 4\'d8; $display("%b %b", c, s); {a[1:0], b} = 6\'b101101; $display("%b %b", a, b);', "reg c; reg [3:0] s; reg [3:0] a; reg [3:0] b;")
case("replication and nested concat", 'a=2\'b10; $display("%b %b %b", {3{a}}, {a, {2{a[0]}}}, {{2{a[1]}}, a});', "reg [1:0] a;")
case("named block disable and loop", 'begin : outer for (i=0;i<10;i=i+1) begin if (i==3) disable outer; $display("i=%0d", i); end end $display("end %0d", i);', "integer i;")
case("task with output and delay", 'dbl(5, r); $display("%0d at %0t", r, $time);', "integer r; task dbl(input integer v, output integer o); begin #3 o = v*2; end endtask")
case("display formats width", '$display("[%5d][%-5d][%05d][%5h][%-8b][%c][%s]", 42, 42, 42, 8\'hAB, 4\'b101, 8\'d65, "hi");', "")
case("timescale and time", '#7 $display("%0t", $time); #3 $display("%0t", $time); $display("%0d", $time + 1);', "")
case("always star sensitivity", 'a=0; b=0; #1 a=1; #1 b=1; #1 $display("%b", y);', "reg a, b; reg y; always @(a or b) y = a & b;")
case("nonblocking swap", 'a=1; b=2; #1; a <= b; b <= a; #1 $display("%0d %0d", a, b);', "integer a, b;")
case("blocking order", 'a=1; a=a+1; b=a; a=a*3; $display("%0d %0d", a, b);', "integer a, b;")
case("repeat with event", 'c=0; fork repeat (3) begin #2 c=~c; end begin repeat (3) @(c) $display("c=%b at %0t", c, $time); end join', "reg c;")
case("wait statement", 'fork #4 go=1; begin wait (go); $display("go at %0t", $time); end join', "reg go = 0;")

case("sized literals", '$display("%d %d %d %b", 8\'hFF, 4\'d10, 3\'o7, 4\'b1_0_1_0); $display("%d %d", 6\'sd-1 == -1, 8\'shF0);')
case("always with delay clock gen", 'clk=0; #50 $display("%d", cnt);', "reg clk; reg [3:0] cnt=0; always #5 clk=~clk; always @(posedge clk) cnt<=cnt+1;")
case("fsm", 'rst=1; clk=0; #12 rst=0; #100 $display("%d", st);', "reg clk, rst; reg [1:0] st; always #5 clk=~clk; always @(posedge clk or posedge rst) if (rst) st<=0; else case(st) 0: st<=1; 1: st<=2; 2: st<=3; 3: st<=0; endcase")
case("shift register", 'rst=0; sh=0; clk=0; #100 $display("%b", sh);', "reg clk, rst; reg [7:0] sh; always #5 clk=~clk; always @(posedge clk) sh<={sh[6:0], ~sh[7]};")
case("bitwise not widths", 'a=4\'b0101; $display("%b %b", ~a, ~a & 8\'hFF); w=~a; $display("%b", w);', "reg [3:0] a; reg [7:0] w;")
case("negative display", 'a=-5; $display("%d %h %b", a, a, a); b=-5; $display("%d", b);', "integer a; reg signed [7:0] b;")
case("display no format", 'a=7; $display(a); $display("x", a, "y");', "reg [3:0] a;")
case("monitor", '$monitor("m %0d %b", $time, a); a=0; #1 a=1; #1 a=1; #1 a=0;', "reg a;")
case("strobe", 'a=1; $strobe("s %d", a); a=2;', "reg [3:0] a;")
case("write", '$write("a"); $write("b%d", 3); $display("");')
case("ternary chain", 'for (i=0;i<4;i=i+1) begin a=i; y = a==0 ? 10 : a==1 ? 20 : a==2 ? 30 : 40; $display("%d", y); end', "integer i; reg [1:0] a; reg [7:0] y;")
case("for loop nested", 'for (i=0;i<3;i=i+1) for (j=0;j<2;j=j+1) $display("%d%d", i, j);', "integer i,j;")
case("disable block", 'begin: blk for (i=0;i<10;i=i+1) begin if (i==3) disable blk; $display("%d", i); end end', "integer i;")
case("conditional compile", '`ifdef FOO\n$display("foo");\n`else\n$display("nofoo");\n`endif\n`define K 5\n$display("%d", `K+1);')
case("array of regs index x", 'i=2; $display("%d", m[i]); idx=4\'bx; m[idx]=1; $display("%d", m[0]);', "integer i; reg [3:0] idx; reg [7:0] m [0:3]; initial m[2]=7; initial m[0]=0;")
case("compare x", 'a=4\'bx; $display("%b %b %b", a==0, a<1, a===4\'bx); if (a) $display("t"); else $display("f");', "reg [3:0] a;")
case("posedge x", 'c=1\'bx; #1 c=1; #1 c=0; #1 $display("%d", n);', "reg c; integer n=0; always @(posedge c) n=n+1;")

# Differences that are by design: the app simulates a *circuit* with two values (0 / 1), so these Verilog features are refused with a message
# or behave differently.  A new difference outside this list fails the test; a listed case that starts to match is reported as good news.
KNOWN = {"wire assign delay": "wire delays are ignored (a warning says so)"}


def main(argv):
    verbose = "-v" in argv; ic = find()
    if ic is None: print("not run: Icarus Verilog (iverilog + vvp) was not found"); return 0
    bad = known = 0
    for name, src in CASES.items():
        want, err = icarus(src, *ic)
        if want is None: print("SKIP (Icarus rejects it)", name, err.split("\n")[0][:100]); continue
        r = run_testbench(src, top="tb", max_time=100000)
        got = [l for l in r.lines if l.strip()]
        if r.error is not None: got = [f"ERROR: {r.error}"]
        if got == want: print("ok  ", name + ("   (a known limit now matches Icarus)" if name in KNOWN else ""))
        elif name in KNOWN: known += 1; print("limit", name, "-", KNOWN[name]) if verbose else None
        else:
            bad += 1; print("FAIL", name); print("   icarus:", want); print("   app   :", got)
    print(f"{len(CASES) - bad - known} cases print exactly what Icarus prints, {known} differ by design (run with -v to list them), {bad} unexpected differences")
    return 1 if bad else 0

if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
