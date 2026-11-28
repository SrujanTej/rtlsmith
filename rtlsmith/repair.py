"""Self-repair: generate code -> compile it -> if it fails, show the model the
compiler errors and ask again (up to `rounds` extra tries).

Only the compiler's messages are shown to the model, never the benchmark's
testbench, so the score after repair is still a fair score.
"""
from .generate import GenConfig
from .prompts import build_messages
from .verilog import compile_check, extract_code, feedback_from_result


def generate_with_repair(backend, specs, cfg, rounds=2):
    """For each spec, returns cfg.n samples like {"attempts": [...], "final": "..."}."""
    first = backend.generate([build_messages(s) for s in specs], cfg)
    samples = [[{"attempts": [answer], "history": []} for answer in answers]
               for answers in first]

    retry_cfg = GenConfig(n=1, temperature=cfg.temperature, top_p=cfg.top_p,
                          max_new_tokens=cfg.max_new_tokens)
    for _ in range(rounds):
        # find every sample whose latest attempt does not compile
        broken = []
        for i, sample_list in enumerate(samples):
            for s in sample_list:
                latest = s["attempts"][-1]
                result = compile_check(extract_code(latest))
                if not result.ok:
                    s["history"].append((latest, feedback_from_result(result)))
                    broken.append((i, s))
        if not broken:
            break
        # ask the model again, with its old answer + the errors in the chat
        chats = [build_messages(specs[i], s["history"]) for i, s in broken]
        new_answers = backend.generate(chats, retry_cfg)
        for (_, s), answers in zip(broken, new_answers):
            s["attempts"].append(answers[0])

    for sample_list in samples:
        for s in sample_list:
            s["final"] = s["attempts"][-1]
            del s["history"]
    return samples
