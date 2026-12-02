# VibeSimulation 1.5.1


**Logisim - IC view and X-ray view**
- **Tidier wiring**: chips are stacked in the order that makes wires cross least (barycentre sweeps), empty columns are gone, wires that cross several columns run on buses above *or* below the chips (the high nets above, the low nets below) instead of all over the top, and bus lines and lanes are ordered by a crossing-minimising search. A 4-bit adder is about 27 % narrower and far easier to follow.
- **One colour for several wires**: Shift/Ctrl+click wires to select several, then **Wire colour…** (or right-click) colours them all at once; in the **Wiring** tab select several rows and press **Colour selected wires…**.
- **Download**: a **Download…** menu in the IC window (everything as one `.zip`, IC view, X-ray view, chip diagrams, build guide, parts list, wiring list, circuit parts), plus **Download picture** on both views. The pictures keep your colours and the chip positions you dragged.
- **Single-chip view**: click a chip in the **Chips** tab, or press **Show IC view and X-ray view…** (or double-click) in the **IC library**, to open that chip alone: its IC view next to its X-ray view with every pin named, plus a pin table (pin, name, type, which gate and role, signal) you can download. For a chip of your circuit it shows your signals; from the library it shows the datasheet names.

**Multisim**
- **DC and AC demo with a switch**: Multisim opens with the DC resistor ladder and has a **DC circuit / AC circuit** switch above the panes. The AC demo is a series R-L-C circuit (10 V, 1 kHz) and opens with its phasors already solved. Each side keeps your edits while you switch, and opening a file or example moves the switch to the right side.
- **Engine audit** (`dev/multisim_audit.py`, 155 checks): resistor networks, bridge, sources, potentiometer, dependent sources, op-amps (inverting, non-inverting, follower, summing, difference, integrator, saturation), diodes / LED / Zener, BJT (NPN, PNP, saturation, cut-off, divider bias), MOSFET / JFET, transformer, transient (RC, RL, LC / RLC), AC phasors, Bode, power factor, noise (4kTR and kT/C), sweeps, Monte Carlo, Thevenin, temperature, meters, all built-in examples, SPICE round trips and 250 random networks against an independent solver. Every value is compared with a formula that does not use the solver. All 155 agree; the audit now runs with the tests.

