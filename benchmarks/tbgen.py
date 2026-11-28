"""Generate VerilogEval-style self-checking testbenches from a small spec.

Each cycle: inputs change just after the falling clock edge, outputs of the
reference (RefModule) and candidate (TopModule) are compared 4 ps before the
next rising edge. An X in the reference matches anything; an X in the
candidate only matches X (same rule as VerilogEval).

Input stimulus modes (per input):
    p=0.3                 1-bit signal, high with probability 0.3
    lo=..., hi=...        uniform integer in [lo, hi]
    values=[...]          random choice from a list (weights optional)
    change=0.05           "sticky": only re-randomize with this probability
    (default)             uniform over the full width
`reset` is held high for the first 2 cycles, then pulses with probability
`reset_p` (default 0.01).
Directed vectors (list of {signal: value} per cycle) run before random cycles.
Outputs may carry `when="<SV expr using *_ref signals>"` to skip comparison
while the value is undefined by the spec.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Port:
    name: str
    width: int = 1
    p: float | None = None
    lo: int | None = None
    hi: int | None = None
    values: list[int] | None = None
    weights: list[int] | None = None
    change: float | None = None
    when: str | None = None      # outputs only


@dataclass
class TBSpec:
    inputs: list[Port]
    outputs: list[Port]
    cycles: int = 400
    reset_p: float = 0.01
    directed: list[dict] = field(default_factory=list)
    seed: int = 1


def _decl(p: Port) -> str:
    return f"[{p.width - 1}:0] " if p.width > 1 else ""


def _rand_expr(p: Port) -> str:
    w = p.width
    if p.p is not None:
        return f"(`PCT < {int(p.p * 1000)})"
    if p.lo is not None:
        return f"({p.lo} + (`RND % {p.hi - p.lo + 1}))"
    if p.values is not None:
        raise ValueError("values handled separately")
    return "`RND" if w >= 32 else f"(`RND & {w}'h{(1 << w) - 1:x})"


def _stim(p: Port) -> str:
    if p.name == "clk":
        return ""
    if p.name == "reset":
        return "    reset = (i < 2) ? 1'b1 : (`PCT < RESET_P);\n"
    if p.values is not None:
        weights = p.weights or [1] * len(p.values)
        total = sum(weights)
        lines = ["      begin r = `RND % " + str(total) + ";\n"]
        acc = 0
        for j, (v, wt) in enumerate(zip(p.values, weights)):
            acc += wt
            kw = "if" if j == 0 else "else if"
            lines.append(f"        {kw} (r < {acc}) {p.name} = {v};\n")
        lines.append("      end\n")
        body = "".join(lines)
    else:
        body = f"      {p.name} = {_rand_expr(p)};\n"
    if p.change is not None:
        return f"    if (i == 0 || `PCT < {int(p.change * 1000)})\n" + body
    return body


def make_testbench(spec: TBSpec) -> str:
    ins, outs = spec.inputs, spec.outputs
    names = [p.name for p in ins]
    o = []
    o.append("`timescale 1 ps/1 ps\n")
    o.append("`define RND ($random(seed) & 32'h7fffffff)\n")
    o.append("`define PCT (`RND % 1000)\n\n")
    o.append("module tb();\n")
    o.append(f"  integer seed = {spec.seed};\n  integer i, r;\n")
    o.append(f"  integer RESET_P = {int(spec.reset_p * 1000)};\n")
    o.append("  reg clk = 0;\n  initial forever #5 clk = ~clk;\n\n")
    for p in ins:
        if p.name != "clk":
            o.append(f"  reg {_decl(p)}{p.name};\n")
    for p in outs:
        o.append(f"  wire {_decl(p)}{p.name}_ref, {p.name}_dut;\n")
        o.append(f"  integer errors_{p.name} = 0, errortime_{p.name} = 0;\n")
    o.append("  integer errors = 0, samples = 0;\n\n")
    conns_in = ", ".join(f".{n}({n})" for n in names)
    o.append(f"  RefModule good1 ({conns_in}, " +
             ", ".join(f".{p.name}({p.name}_ref)" for p in outs) + ");\n")
    o.append(f"  TopModule top_module1 ({conns_in}, " +
             ", ".join(f".{p.name}({p.name}_dut)" for p in outs) + ");\n\n")

    o.append("  task check;\n    reg bad;\n    begin\n      samples = samples + 1;\n      bad = 0;\n")
    for p in outs:
        cond = f"({p.name}_ref !== ({p.name}_ref ^ {p.name}_dut ^ {p.name}_ref))"
        if p.when:
            cond = f"(({p.when}) && {cond})"
        o.append(f"      if {cond} begin\n"
                 f"        if (errors_{p.name} == 0) errortime_{p.name} = $time;\n"
                 f"        errors_{p.name} = errors_{p.name} + 1; bad = 1;\n      end\n")
    o.append("      if (bad) errors = errors + 1;\n    end\n  endtask\n\n")

    o.append("  initial begin\n")
    for p in ins:
        if p.name not in ("clk",):
            o.append(f"    {p.name} = {'1' if p.name == 'reset' else '0'};\n")
    # directed vectors
    for vec in spec.directed:
        o.append("    @(negedge clk);")
        for k, v in vec.items():
            if k not in names:
                raise KeyError(f"directed vector sets unknown input {k}")
            o.append(f" {k} = {v};")
        o.append(" #4 check;\n")
    o.append(f"    for (i = 0; i < {spec.cycles}; i = i + 1) begin\n")
    o.append("      @(negedge clk);\n")
    for p in ins:
        if p.name == "reset" and spec.directed:
            # after directed vectors, don't force the 2-cycle reset again
            o.append("    reset = (`PCT < RESET_P);\n")
        else:
            o.append(_stim(p))
    o.append("      #4 check;\n    end\n")
    for p in outs:
        o.append(f"    if (errors_{p.name}) $display(\"Hint: Output '%s' has %0d mismatches. "
                 f"First mismatch occurred at time %0d.\", \"{p.name}\", errors_{p.name}, "
                 f"errortime_{p.name});\n"
                 f"    else $display(\"Hint: Output '%s' has no mismatches.\", \"{p.name}\");\n")
    o.append('    $display("Hint: Total mismatched samples is %1d out of %1d samples\\n", errors, samples);\n')
    o.append('    $display("Simulation finished at %0d ps", $time);\n')
    o.append('    $display("Mismatches: %1d in %1d samples", errors, samples);\n')
    o.append("    $finish;\n  end\n\n")
    o.append("  initial begin #10000000 $display(\"TIMEOUT\"); $finish; end\n")
    o.append("endmodule\n")
    return "".join(o)


def interface_text(spec: TBSpec) -> str:
    lines = []
    for kind, ports in (("input ", spec.inputs), ("output", spec.outputs)):
        for p in ports:
            w = f" ({p.width} bits)" if p.width > 1 else ""
            lines.append(f" - {kind} {p.name}{w}")
    return "\n".join(lines)


HEADER = ("I would like you to implement a module named TopModule with the following\n"
          "interface. All input and output ports are one bit unless otherwise\n"
          "specified.\n\n")
