"""Verilog language features added in 1.5.2 (fork/join, named events, recursion, real, += ++, text strings).
The expected lines are exactly what Icarus Verilog 12 prints for the same source (see iverilog_diff.py), so this test needs no Icarus."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.verilog.core.tb import run_testbench

CASES = {
 "fork join_any": [
  "\nmodule tb;\n\ninitial begin\nfork begin #3 $display(\"a%0t\", $time); end begin #1 $display(\"b%0t\", $time); end join_any $display(\"after %0t\", $time); #5 $display(\"end\");\n$finish;\nend\nendmodule\n",
  [
   "b1",
   "after 1",
   "a3",
   "end"
  ]
 ],
 "fork join_none": [
  "\nmodule tb;\n\ninitial begin\nfork begin #2 $display(\"kid %0t\", $time); end join_none $display(\"parent %0t\", $time); #4 $display(\"end %0t\", $time);\n$finish;\nend\nendmodule\n",
  [
   "parent 0",
   "kid 2",
   "end 4"
  ]
 ],
 "fork nested": [
  "\nmodule tb;\n\ninitial begin\nfork begin #1 $display(\"x\"); fork #1 $display(\"y\"); #2 $display(\"z\"); join $display(\"xy\"); end #5 $display(\"w\"); join $display(\"done %0t\", $time);\n$finish;\nend\nendmodule\n",
  [
   "x",
   "y",
   "z",
   "xy",
   "w",
   "done 5"
  ]
 ],
 "recursion fib": [
  "\nmodule tb;\ninteger i; function automatic integer fib(input integer n); begin if (n<2) fib=n; else fib=fib(n-1)+fib(n-2); end endfunction\ninitial begin\nfor (i=0;i<8;i=i+1) $write(\"%0d \", fib(i)); $display(\"\");\n$finish;\nend\nendmodule\n",
  [
   "0 1 1 2 3 5 8 13 "
  ]
 ],
 "recursion gcd": [
  "\nmodule tb;\nfunction automatic integer gcd(input integer a, input integer b); begin if (b==0) gcd=a; else gcd=gcd(b, a%b); end endfunction\ninitial begin\n$display(\"%0d\", gcd(48,18));\n$finish;\nend\nendmodule\n",
  [
   "6"
  ]
 ],
 "compound ops": [
  "\nmodule tb;\ninteger i, j;\ninitial begin\ni=100; i-=1; i*=3; i/=2; i%=7; i<<=2; i>>=1; i|=8; i&=14; i^=5; $display(\"%0d\", i); i++; i--; i++; $display(\"%0d\", i); for (j=0;j<3;j++) $write(\"%0d\", j); $display(\"\");\n$finish;\nend\nendmodule\n",
  [
   "15",
   "16",
   "012"
  ]
 ],
 "compound on slice": [
  "\nmodule tb;\nreg [7:0] r; reg [7:0] m [0:3];\ninitial begin\nr=8'h0F; r[3:0]+=1; $display(\"%h\", r); m[2]=5; m[2]+=3; $display(\"%0d\", m[2]);\n$finish;\nend\nendmodule\n",
  [
   "00",
   "8"
  ]
 ],
 "event ping pong": [
  "\nmodule tb;\nevent a, b;\ninitial begin\nfork begin repeat (3) begin #2 -> a; @(b); $display(\"got b %0t\", $time); end end begin repeat (3) begin @(a); $display(\"got a %0t\", $time); #1 -> b; end end join\n$finish;\nend\nendmodule\n",
  [
   "got a 2",
   "got b 3",
   "got a 5",
   "got b 6",
   "got a 8",
   "got b 9"
  ]
 ],
 "real math": [
  "\nmodule tb;\nreal x;\ninitial begin\nx=2.0; $display(\"%f %f %f\", $sqrt(x*8.0), $pow(x,10.0), $floor(3.7)); $display(\"%0.3f\", 1.0/3.0); $display(\"%e\", 12345.678); $display(\"%g\", 0.5);\n$finish;\nend\nendmodule\n",
  [
   "4.000000 1024.000000 3.000000",
   "0.333",
   "1.234568e+04",
   "0.5"
  ]
 ],
 "real compare": [
  "\nmodule tb;\nreal x, y; integer i;\ninitial begin\nx=1.5; y=2; if (x < y) $display(\"lt\"); if (x*2 == 3) $display(\"eq\"); $display(\"%d %d\", x > 1, !x); i = x*3; $display(\"%0d\", i);\n$finish;\nend\nendmodule\n",
  [
   "lt",
   "eq",
   "1 0",
   "5"
  ]
 ],
 "real to int": [
  "\nmodule tb;\n\ninitial begin\n$display(\"%0d %0d %0d %0d\", $rtoi(-2.7), $rtoi(2.7), $rtoi(1e3), $rtoi($itor(7)/2.0));\n$finish;\nend\nendmodule\n",
  [
   "-2 2 1000 3"
  ]
 ],
 "real clock": [
  "\nmodule tb;\nreal half; reg clk; initial half=2.5;\ninitial begin\nclk=0; repeat (4) begin #(half) clk=~clk; $display(\"%0t %b\", $time, clk); end\n$finish;\nend\nendmodule\n",
  [
   "3 1",
   "6 0",
   "9 1",
   "12 0"
  ]
 ],
 "string ops": [
  "\nmodule tb;\nreg [23:0] s; reg [31:0] t;\ninitial begin\ns=\"Hi!\"; $display(\"%s|%0d|%h\", s, s==\"Hi!\", s); t={s, \"?\"}; $display(\"%s\", t);\n$finish;\nend\nendmodule\n",
  [
   "Hi!|1|486921",
   "Hi!?"
  ]
 ],
 "named event": [
  "\nmodule tb;\nevent ev;\ninitial begin\nfork begin #3 -> ev; end begin @(ev); $display(\"ev %0t\", $time); end join\n$finish;\nend\nendmodule\n",
  [
   "ev 3"
  ]
 ],
 "wait event": [
  "\nmodule tb;\nreg e=0;\ninitial begin\nfork begin #5 e=1; end begin wait (e); $display(\"woke %0t\", $time); end join\n$finish;\nend\nendmodule\n",
  [
   "woke 5"
  ]
 ],
 "while repeat forever": [
  "\nmodule tb;\ninteger i;\ninitial begin\ni=0; while (i<3) begin $display(\"w%d\", i); i=i+1; end repeat (2) $display(\"r\"); fork #1 $display(\"f1\"); #2 $display(\"f2\"); join $display(\"done\");\n$finish;\nend\nendmodule\n",
  [
   "w          0",
   "w          1",
   "w          2",
   "r",
   "r",
   "f1",
   "f2",
   "done"
  ]
 ],
 "increment style": [
  "\nmodule tb;\ninteger i;\ninitial begin\ni=5; i=i+1; i+=2; $display(\"%d\", i);\n$finish;\nend\nendmodule\n",
  [
   "          8"
  ]
 ],
 "real numbers": [
  "\nmodule tb;\nreal r; integer i;\ninitial begin\nr=3.5; r=r*2; $display(\"%f %d\", r, $rtoi(r)); i=$rtoi(7.9); $display(\"%d\", i);\n$finish;\nend\nendmodule\n",
  [
   "7.000000           7",
   "          7"
  ]
 ],
 "function": [
  "\nmodule tb;\ninteger r; function integer f(input integer n); begin if (n<=1) f=1; else f=n*f(n-1); end endfunction\ninitial begin\nr=f(5); $display(\"%d %d\", r, f(3));\n$finish;\nend\nendmodule\n",
  [
   "        120           6"
  ]
 ],
 "case statement": [
  "\nmodule tb;\ninteger i; reg [2:0] a; reg [7:0] y;\ninitial begin\nfor (i=0;i<6;i=i+1) begin a=i; case(a) 0: y=\"A\"; 1,2: y=\"B\"; 4: y=\"C\"; default: y=\"D\"; endcase $display(\"%d %s\", i, y); end\n$finish;\nend\nendmodule\n",
  [
   "          0 A",
   "          1 B",
   "          2 B",
   "          3 D",
   "          4 C",
   "          5 D"
  ]
 ],
 "string compare": [
  "\nmodule tb;\nreg [23:0] s;\ninitial begin\ns=\"abc\"; $display(\"%s %d\", s, s==\"abc\");\n$finish;\nend\nendmodule\n",
  [
   "abc 1"
  ]
 ]
}

bad = 0
for name, (src, want) in CASES.items():
    r = run_testbench(src, top="tb")
    got = [l for l in r.lines if l.strip()]
    if r.error or got != want: bad += 1; print("FAIL", name, r.error or "", "\n  want", want, "\n  got ", got)
extra = [("event is not a waveform signal", "module tb; event e; reg q; initial begin #1 -> e; q = 1; #1 $finish; end endmodule", lambda r: "e" not in r.waves and "q" in r.waves),
         ("real is not a waveform signal", "module tb; real x; initial begin x = 1.5; #1 $finish; end endmodule", lambda r: "x" not in r.waves),
         ("real in a circuit is refused", "module m(output y); real r; assign y = 1; endmodule module tb; wire y; m u(y); initial #1 $finish; endmodule", lambda r: r.error is not None and "real" in str(r.error)),
         ("disable fork is refused", "module tb; initial begin fork #1; join disable fork; end endmodule", lambda r: r.error is not None)]
for name, src, ok in extra:
    r = run_testbench(src, top="tb")
    if not ok(r): bad += 1; print("FAIL", name, r.error)
print(f"verilog_lang_test: {len(CASES) + len(extra) - bad} of {len(CASES) + len(extra)} passed")
sys.exit(1 if bad else 0)
