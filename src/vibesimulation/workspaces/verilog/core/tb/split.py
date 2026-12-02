"""Splits a testbench module into the part that is a circuit and the part that is a program.

Program (run by the interpreter): `initial` blocks, `always` blocks with delays / event waits / system tasks.
Circuit (built like any module): everything else - assigns, gates, DUT instances, ordinary always blocks.

Pins between the two:
  * a reg the circuit reads and nothing in the circuit drives is an *input pin* (the program drives it, or it stays 0);
  * a net the circuit drives is an *output pin* (so the program, the log and the waveforms can see it).
Variables only the program uses stay in the interpreter.
"""
from dataclasses import dataclass, field
from vibesimulation.workspaces.verilog.core.astutil import walk
from vibesimulation.workspaces.verilog.core.lexer import VError
from vibesimulation.workspaces.verilog.core.parser import N
BEHAVIOURAL = {"delay", "event", "wait", "forever", "systask", "disable"}
REGKINDS = {"reg", "integer", "time"}


def needs_simulator(item):
    """True for a block that only a simulator can run (it waits, or prints)."""
    if item.kind not in ("initial", "always"): return False
    if item.kind == "always" and item.events is None: return True
    return any(n.kind in BEHAVIOURAL for n in walk(item.body))


def has_processes(mod):
    """A module is a testbench when some block in it waits or prints. (An `initial` block that only sets constants
    is not enough: that is how memories of a normal design are filled.)"""
    return any(needs_simulator(it) for it in mod.items)


def is_behavioural(item):
    """In a testbench every initial and always block is run by the interpreter."""
    return item.kind in ("initial", "always")


def names_in(x):
    return {n.name for n in walk(x) if n.kind == "id"}


def lvalue_names(e):
    return {n.name for n in walk(e) if n.kind == "id"}


def assigned_in(x, tasks):
    """Names the statements write (task output arguments included)."""
    out = set()
    for n in walk(x):
        if n.kind == "assign":
            for m in walk(n.lhs):
                if m.kind == "id": out.add(m.name); break
        elif n.kind == "taskcall" and n.name in tasks:
            for (nm, d, _, _), a in zip(tasks[n.name].args, n.args):
                if d != "input":
                    for m in walk(a):
                        if m.kind == "id": out.add(m.name); break
    return out


@dataclass
class Design:
    module: object                                   # the module as a circuit (processes removed, pins added)
    original: object                                 # the module as written
    processes: list = field(default_factory=list)
    pins_in: list = field(default_factory=list)      # variables that drive the circuit
    pins_out: list = field(default_factory=list)     # nets the circuit drives
    local_arrays: set = field(default_factory=set)
    resolved: dict = field(default_factory=dict)     # wire -> [driver expressions]: tri-state / multi-driver nets, resolved by the simulator (z, x)


def split(mod):
    procs = [it for it in mod.items if is_behavioural(it)]
    rest = [it for it in mod.items if not is_behavioural(it)]
    tasks = {it.name: it for it in mod.items if it.kind == "task"}
    nets = [it for it in mod.items if it.kind == "net"]
    netnames = {nm for it in nets for nm, _, _ in it.names}
    regnames = {nm for it in nets if it.netkind in REGKINDS for nm, _, _ in it.names if nm not in it.arrays}
    arrays = {nm for it in nets for nm in it.arrays}
    written = assigned_in(procs, tasks)
    used_by_procs = names_in(procs)
    # nets with a tri-state driver (`en ? d : 'bz`) or several drivers are resolved bit by bit (z, conflicts -> x) by the simulator
    wires = {nm for it in nets if it.netkind in ("wire", "tri") for nm, _, _ in it.names if nm not in it.arrays}
    by_net = {}
    for it in rest:
        if it.kind == "assign" and it.lhs.kind == "id" and it.lhs.name in wires: by_net.setdefault(it.lhs.name, []).append(it)
    for it in nets:                                  # `wire w = expr;` is an assign, too
        if it.netkind in ("wire", "tri"):
            for nm, init, ln in it.names:
                if init is not None and nm not in it.arrays: by_net.setdefault(nm, []).append(N("assign", ln, lhs=N("id", ln, name=nm), rhs=init))
    prog_arrays = arrays & used_by_procs             # memories only the program can see: a wire that reads one is evaluated by the simulator
    def has_z(e): return any(n.kind == "num" and n.num.zmask for n in walk(e))
    def reads_prog(e): return bool(names_in(e) & prog_arrays)
    resolved = {nm: [a.rhs for a in its] for nm, its in by_net.items() if len(its) > 1 or any(has_z(a.rhs) or reads_prog(a.rhs) for a in its)}
    rest = [it for it in rest if not (it.kind == "assign" and it.lhs.kind == "id" and it.lhs.name in resolved)]
    regnames |= set(resolved)
    for exprs in resolved.values(): used_by_procs |= set().union(*[names_in(e) for e in exprs])        # the simulator reads these, like a process
    circuit_items = [it for it in rest if it.kind not in ("function", "task", "net")]
    used_by_circuit = names_in(circuit_items)
    for a in arrays & used_by_procs:
        if a in used_by_circuit: raise VError(f"the memory '{a}' is used by the program and by the circuit part of the testbench: that is not supported", mod.line)
    # what the circuit part drives
    driven = set()
    for it in nets:
        if it.netkind not in REGKINDS: driven |= {nm for nm, init, _ in it.names if init is not None}
    flat = []                                        # generate blocks drive nets, too (their items are looked at where they sit)
    for it in circuit_items:
        flat += [n for n in walk(it) if n.kind in ("assign", "gate", "inst", "always")] if it.kind in ("genfor", "genif", "gencase", "genblock") else [it]
    for it in flat:
        if it.kind == "assign": driven |= lvalue_names(it.lhs)
        elif it.kind == "gate": driven |= lvalue_names(it.conns[0]) if it.gate not in ("not", "buf") else set().union(*[lvalue_names(c) for c in it.conns[:-1]])
        elif it.kind == "inst":
            for _, e in it.conns:
                if e is not None: driven |= lvalue_names(e)
        elif it.kind == "always": driven |= assigned_in(it.body, {})
    circ_regs = {n for it in flat if it.kind == "always" for n in assigned_in(it.body, {})}
    pins_in = sorted(n for n in regnames if n in used_by_circuit and n not in circ_regs and n not in arrays)
    pins_out = sorted(n for n in netnames if n in driven and n not in pins_in and n not in arrays and n not in written and n not in resolved)
    cleaned = []
    for it in rest:
        if it.kind == "net":
            names = []; arr = dict(it.arrays)
            for nm, init, ln in it.names:
                if nm in arrays and nm in used_by_procs: arr.pop(nm, None); continue
                names.append((nm, None if nm in written or nm in pins_in or nm in resolved or (it.netkind in REGKINDS and nm in used_by_procs and nm not in used_by_circuit) else init, ln))
            if names: cleaned.append(N("net", it.line, netkind=it.netkind, signed=it.signed, rng=it.rng, names=names, arrays=arr))
        else: cleaned.append(it)
    new = N("module", mod.line, name=mod.name, ports=list(mod.ports), items=cleaned, header=list(mod.header), params=list(mod.params))
    extra = [N("port", mod.line, name=n, dir="input", netkind="wire", signed=False, rng=None) for n in pins_in] + \
            [N("port", mod.line, name=n, dir="output", netkind="wire", signed=False, rng=None) for n in pins_out]
    if extra:
        if new.ports: new.ports += extra
        else:
            new.header += [p.name for p in extra]; new.items = [N("portdecl", mod.line, ports=extra)] + new.items
    return Design(new, mod, procs, pins_in, pins_out, {a for a in arrays if a in used_by_procs}, resolved)
