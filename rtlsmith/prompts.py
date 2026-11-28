"""One prompt format, shared by training, evaluation and the demo.

Keeping these identical matters: a model fine-tuned on one chat layout and
evaluated on another loses accuracy for reasons unrelated to Verilog.
"""

SYSTEM_PROMPT = (
    "You are an expert digital hardware engineer. You write correct, "
    "synthesizable Verilog-2005/SystemVerilog RTL. Reply with the complete "
    "code in a single ```verilog code block and nothing else."
)

REPAIR_TEMPLATE = (
    "Your previous code has a problem.\n\n{feedback}\n\n"
    "Fix the design and reply with the complete corrected code in a single "
    "```verilog code block."
)


def user_prompt(spec: str) -> str:
    return spec.strip()


def build_messages(spec: str, history: list[tuple[str, str]] | None = None) -> list[dict]:
    """Chat messages for a spec, optionally with (assistant_code, feedback) repair turns."""
    msgs = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt(spec)},
    ]
    for answer, feedback in history or []:
        msgs.append({"role": "assistant", "content": answer})
        msgs.append({"role": "user", "content": REPAIR_TEMPLATE.format(feedback=feedback)})
    return msgs


def format_answer(code: str) -> str:
    """Target text for supervised fine-tuning."""
    return f"```verilog\n{code.strip()}\n```"


def training_example(spec: str, code: str) -> dict:
    return {"messages": build_messages(spec) + [
        {"role": "assistant", "content": format_answer(code)}]}
