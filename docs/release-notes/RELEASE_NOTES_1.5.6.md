# VibeSimulation 1.5.6

**Live Verilog while you build.** The Logisim workspace has a new **Verilog** pane that writes the Verilog of your circuit as you place parts and wire them (View > Verilog switches it on; it starts hidden, and the four panes then sit in a 2x2 grid).
- Read only, with syntax colours; a broken circuit keeps the last good Verilog and says what is wrong.
- **Save .v** downloads it, **Open in Verilog** carries the project to the Verilog workspace, and the copy button copies it.
- Every circuit of the project is included (a module before the modules that use it), with the same header as the download about `vs_` library cells.
- The Verilog is written only while the pane is shown, so it costs nothing when hidden.
- **Fix**: writing Verilog from Logisim no longer leaves the subcircuit lookup pointing at a temporary copy.
