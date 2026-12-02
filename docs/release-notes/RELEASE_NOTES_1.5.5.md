# VibeSimulation 1.5.5

**Logisim <-> Verilog interchange.** The same circuits now move freely between the Logisim and the Verilog workspaces.
- **Verilog -> Logisim**: *File > Open this project in the Logisim workspace* (Verilog page), or the command palette. Every module becomes a circuit of the Logisim project. *Export > Logisim circuit (.circ)* writes a file Logisim opens; *Export > Logisim project (.json)* writes a project this app's Logisim page opens.
- **Logisim -> Verilog**: *File > Open this project in the Verilog workspace*, or *Download Verilog (.v)* (Logisim page). Every circuit becomes a module (a module before the modules that use it).
- Circuits with more than 150 parts are now written as `.circ` too: each pin gets a short stub and a Tunnel carrying the net name, instead of drawn wires.
- What is lost on the way: the drawn layout (parts are placed automatically again) and library `vs_` cells, which other tools need their own models for.
- Checked by `dev/interchange_test.py`: all built-in examples and 23 extra designs go both ways and the outputs match for 60 random input vectors (81 round trips, clocked circuits included).
- **Fix**: opening Verilog with parameter overrides (`add_W8` style names) no longer raises a KeyError.
