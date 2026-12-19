"""Probe the top of the context window with one retrieval call.

Sends a ~3.9M-token prompt (with a small max_tokens so input+output stays under
the documented 4M shared window) and records the API-reported token counts. A
400 context_length_exceeded is a measurement too: it pins the real limit.
"""
from __future__ import annotations

import json

from ..gen import generate
from ..llm import LLMClient


def main(length: int = 3_900_000) -> int:
    client = LLMClient(max_tokens=4096)
    task = generate("retrieval", seed=42, length=length, depth=0.5)
    try:
        res = client.chat(task.messages, task_id=f"window-probe-{length}", family="retrieval")
    except Exception as exc:
        out = {"length_target": length, "ok": False, "error": str(exc)[:1000]}
    else:
        out = {
            "length_target": length,
            "ok": True,
            "prompt_tokens": res["prompt_tokens"],
            "completion_tokens": res["completion_tokens"],
            "latency_s": round(res["latency_s"], 1),
            "answer": res["text"][:300],
            "gold": task.gold,
        }
    print(json.dumps(out, indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
