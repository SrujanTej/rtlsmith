"""Verilog tooling: pull code out of LLM output, compile it, and simulate it.

Everything here shells out to Icarus Verilog (iverilog v12), the simulator
VerilogEval v2 uses. Pass/fail classification mirrors VerilogEval's
`scripts/sv-iv-analyze`, so numbers from this module are comparable with
published VerilogEval v2 results.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

IVERILOG = os.environ.get("IVERILOG", "iverilog")
VVP = os.environ.get("VVP", "vvp")

# Same flags as VerilogEval v2's Makefile.
TB_FLAGS = ["-Wall", "-Winfloop", "-Wno-timescale", "-g2012", "-s", "tb"]
LINT_FLAGS = ["-Wall", "-Wno-timescale", "-g2012"]

_MISMATCH_RE = re.compile(r"^Mismatches: (\d+) in (\d+) samples$", re.M)


def have_iverilog() -> bool:
    return shutil.which(IVERILOG) is not None and shutil.which(VVP) is not None


# ---------------------------------------------------------------------------
# Code extraction
# ---------------------------------------------------------------------------

_FENCE_RE = re.compile(r"```(?:verilog|systemverilog|sv|v)?\s*\n(.*?)```", re.S | re.I)
_BEGIN_RE = re.compile(r"\[BEGIN\](.*?)(?:\[DONE\]|$)", re.S)
_MODULE_RE = re.compile(r"\bmodule\b.*?\bendmodule\b", re.S)


def extract_code(text: str) -> str:
    """Return the Verilog source inside an LLM response.

    Handles, in order: [BEGIN]...[DONE] (VerilogEval style), ```verilog fences,
    and bare text (everything from the first `module` to the last `endmodule`).
    """
    if not text:
        return ""
    m = _BEGIN_RE.search(text)
    if m and "module" in m.group(1):
        text = m.group(1)
    else:
        fences = [f for f in _FENCE_RE.findall(text) if "module" in f]
        if fences:
            text = "\n".join(fences)
    mods = _MODULE_RE.findall(text)
    if mods:
        return "\n\n".join(m.strip() for m in mods) + "\n"
    # Unterminated module (e.g. generation hit the token limit): keep it so the
    # compiler reports the real error instead of an empty file.
    start = text.find("module")
    return text[start:].strip() + "\n" if start >= 0 else text.strip() + "\n"


def module_names(code: str) -> list[str]:
    return re.findall(r"\bmodule\s+([A-Za-z_][A-Za-z0-9_$]*)", strip_comments(code))


def strip_comments(code: str) -> str:
    code = re.sub(r"/\*.*?\*/", " ", code, flags=re.S)
    return re.sub(r"//[^\n]*", "", code)


# ---------------------------------------------------------------------------
# Compile / lint
# ---------------------------------------------------------------------------

@dataclass
class CompileResult:
    ok: bool
    log: str
    errors: list[str] = field(default_factory=list)

    @property
    def error_text(self) -> str:
        return "\n".join(self.errors) if self.errors else self.log


def _clean_log(log: str, workdir: str) -> str:
    # Make messages path-independent (nicer for repair prompts and for logs).
    return log.replace(workdir + os.sep, "").replace(workdir, "")


def compile_check(code: str, extra_sources: dict[str, str] | None = None,
                  top: str | None = None, timeout: int = 20) -> CompileResult:
    """Compile `code` on its own with iverilog. ok=False on any error.

    A module that instantiates submodules it doesn't define fails with
    "Unknown module type", which is what we want when filtering for
    self-contained training samples.
    """
    with tempfile.TemporaryDirectory(prefix="rtl_") as d:
        files = []
        for name, src in {"design.sv": code, **(extra_sources or {})}.items():
            p = Path(d, name)
            p.write_text(src)
            files.append(str(p))
        cmd = [IVERILOG, *LINT_FLAGS, "-o", str(Path(d, "a.out"))]
        if top:
            cmd += ["-s", top]
        try:
            r = subprocess.run(cmd + files, capture_output=True, text=True,
                               timeout=timeout, cwd=d)
            log = _clean_log(r.stdout + r.stderr, d)
            rc = r.returncode
        except subprocess.TimeoutExpired:
            return CompileResult(False, "TIMEOUT during compile", ["TIMEOUT during compile"])
    errors = [l for l in log.splitlines() if "error" in l.lower()]
    return CompileResult(rc == 0 and not errors, log, errors)


# ---------------------------------------------------------------------------
# Testbench simulation (VerilogEval format)
# ---------------------------------------------------------------------------

# Failure codes, same letters as VerilogEval's sv-iv-analyze.
FAIL_CODES = {
    ".": "pass",
    "S": "syntax error",
    "e": "explicit cast required",
    "0": "sized constant of zero width",
    "n": "process has no sensitivities",
    "w": "reg/wire declaration mismatch",
    "m": "unknown module type",
    "p": "unable to bind wire/reg",
    "c": "unable to bind clk",
    "C": "general compile error",
    "T": "timeout",
    "r": "reset issue (likely async vs sync)",
    "R": "runtime / functional mismatch",
}


@dataclass
class SimResult:
    code: str            # one of FAIL_CODES
    log: str
    mismatches: int | None = None
    samples: int | None = None

    @property
    def passed(self) -> bool:
        return self.code == "."

    @property
    def compiled(self) -> bool:
        return self.code in (".", "T", "r", "R")

    @property
    def reason(self) -> str:
        return FAIL_CODES.get(self.code, self.code)


def _classify(log: str, dut: str) -> tuple[str, int | None, int | None]:
    error_c = error_p = no_mismatch = False
    mism = samp = None
    for line in log.splitlines():
        if "syntax error" in line:
            return "S", None, None
        if "error" in line:
            error_c = True
        if "error: This assignment requires an explicit cast" in line:
            return "e", None, None
        if "error: Sized numeric constant must have a size greater than zero" in line:
            return "0", None, None
        if ("warning: always_comb process has no sensitivities" in line
                or "found no sensitivities so it will never trigger" in line):
            return "n", None, None
        if "is declared here as wire" in line:
            return "w", None, None
        if "Unknown module type" in line:
            return "m", None, None
        if "Unable to bind wire/reg" in line:
            error_p = True
        if "Unable to bind wire/reg/memory `clk'" in line:
            return "c", None, None
        if "TIMEOUT" in line:
            return "T", mism, samp
        m = _MISMATCH_RE.match(line.strip())
        if m:
            mism, samp = int(m.group(1)), int(m.group(2))
            no_mismatch = mism == 0
    if error_p:
        return "p", mism, samp
    if error_c:
        return "C", mism, samp
    if no_mismatch:
        return ".", mism, samp
    if re.search(r"(posedge|negedge) reset|posedge r\)", dut):
        return "r", mism, samp
    return "R", mism, samp


def run_testbench(dut: str, test: str, ref: str, timeout: int = 30,
                  keep_dir: str | None = None) -> SimResult:
    """Compile dut + VerilogEval-style testbench + reference, run, classify.

    `dut` must define `TopModule`; `ref` defines `RefModule`; `test` defines
    `tb` and prints "Mismatches: N in M samples".
    """
    d = keep_dir or tempfile.mkdtemp(prefix="rtl_tb_")
    try:
        Path(d, "dut.sv").write_text(dut)
        Path(d, "test.sv").write_text(test)
        Path(d, "ref.sv").write_text(ref)
        cmd = [IVERILOG, *TB_FLAGS, "-o", "sim", "dut.sv", "test.sv", "ref.sv"]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=60, cwd=d)
            log = r.stdout + r.stderr
        except subprocess.TimeoutExpired:
            return SimResult("C", "TIMEOUT during compile")
        if Path(d, "sim").exists():
            try:
                r = subprocess.run([VVP, "-n", "sim"], capture_output=True, text=True,
                                   timeout=timeout, cwd=d)
                log += r.stdout + r.stderr
            except subprocess.TimeoutExpired as e:
                out = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
                log += out + "\nTIMEOUT\n"
        log = _clean_log(log, d)
        code, mism, samp = _classify(log, dut)
        return SimResult(code, log, mism, samp)
    finally:
        if keep_dir is None:
            shutil.rmtree(d, ignore_errors=True)


def feedback_from_result(res: SimResult | CompileResult, max_lines: int = 25) -> str:
    """Short, model-friendly description of what went wrong (for self-repair)."""
    if isinstance(res, CompileResult):
        lines = res.errors or res.log.splitlines()
        return "Compilation failed:\n" + "\n".join(lines[:max_lines])
    if res.passed:
        return "All tests passed."
    if not res.compiled:
        lines = [l for l in res.log.splitlines() if "error" in l.lower()] or res.log.splitlines()
        return f"Compilation failed ({res.reason}):\n" + "\n".join(lines[:max_lines])
    hints = [l for l in res.log.splitlines() if l.startswith("Hint:")]
    msg = f"The design compiles but fails simulation ({res.reason})."
    if res.mismatches is not None:
        msg += f" {res.mismatches} of {res.samples} output samples mismatched."
    return msg + ("\n" + "\n".join(hints[:max_lines]) if hints else "")
