"""The two circuits Multisim offers from the start: a DC demo (resistor ladder, read in the DC results) and an AC demo (a series RLC circuit,
read as phasors).  The switch at the top of the Multisim tab moves between them; each keeps your edits while you switch back and forth."""
import json

from vibesimulation.workspaces.multisim.core.document import SAMPLE as DC_SAMPLE

AC_SAMPLE = {"title": "Series RLC circuit (AC)", "components": [
    {"id": "V1", "type": "VoltageSource", "value": "0", "ac": "10", "freq": "1k", "nodes": ["in", "0"]},
    {"id": "R1", "type": "Resistor", "value": "100", "nodes": ["in", "a"]},
    {"id": "L1", "type": "Inductor", "value": "10m", "nodes": ["a", "b"]},
    {"id": "C1", "type": "Capacitor", "value": "2.5u", "nodes": ["b", "0"]}]}

DEMOS = {"dc": ("DC circuit", DC_SAMPLE, "op"), "ac": ("AC circuit", AC_SAMPLE, "ph")}       # key -> (label, circuit, results mode that suits it)
HINT = {"dc": "Resistor ladder, 5 V: node voltages and currents are in the DC results",
        "ac": "Series R-L-C, 10 V at 1 kHz: phasors are shown; try the Bode plot too"}


def text_of(key):
    from vibesimulation.workspaces.multisim.core.netlist import dumps, parse
    return dumps(parse(json.dumps(DEMOS[key][1]))[0])


def kind_of(netlist):
    """'ac' when a source has an AC part, else 'dc' (what the switch shows for a circuit you opened yourself)."""
    try:
        return "ac" if any(getattr(p, "is_ac", lambda: False)() for p in netlist.parts) else "dc"
    except Exception:                                                     # noqa: BLE001
        return "dc"
