"""Ticket classification eval (Phase 8): does a small fine-tuned model beat prompting?

    docker compose exec backend python -m evals.ticket_run --model mlx-base
    docker compose exec backend python -m evals.ticket_run --model mlx-base --prompt v2
    docker compose exec backend python -m evals.ticket_run --model mlx-lora
    docker compose exec backend python -m evals.ticket_run --model claude-haiku --budget 0.05

Reads the held-out test set (data/finetune/tickets/test.jsonl, made by
scripts.make_ticket_dataset) and asks the model for one label (IT, HR, FIN, SEC) per request.
Every call goes through the gateway, so local models, Claude and the ledger are treated alike.

Reports accuracy overall and on the "tricky" slice (requests whose obvious keyword points to
the wrong team), invalid replies (anything that isn't exactly one label), latency and cost.
Results print and go to evals/results/tickets_*.json.
"""

import argparse
import asyncio
import json
import re
import time
from pathlib import Path

from api.deps import get_gateway, get_prompts
from core.llm import ChatMessage, Completion, TextDelta
from core.usage import begin_script
from scripts.make_ticket_dataset import OUT, TRICKY

LABELS = ("IT", "HR", "FIN", "SEC")
RESULTS_DIR = Path(__file__).parent / "results"
TRICKY_TEXTS = {text for text, _ in TRICKY}


def parse_label(reply: str) -> str | None:
    """The label if the reply is exactly one label (ignoring case, spaces and a final dot).

    Strict on purpose: "IT or SEC" or a sentence is invalid, because the app needs one value
    it can put in a ticket. Following the format is part of what is being measured.
    """
    cleaned = re.sub(r"[\s.]+$", "", reply.strip()).upper()
    return cleaned if cleaned in LABELS else None


def load_test() -> list[tuple[str, str]]:
    rows = [json.loads(line) for line in (OUT / "test.jsonl").read_text().splitlines()]
    return [(r["messages"][1]["content"], r["messages"][2]["content"]) for r in rows]


async def classify(
    model_id: str, system: str, text: str, prompt_ref: str
) -> tuple[str, Completion]:
    gateway = get_gateway()
    messages = [ChatMessage(role="system", content=system), ChatMessage(role="user", content=text)]
    reply, completion = "", None
    async for chunk in gateway.stream_chat(
        model_id, messages, name="ticket_classify", prompt_ref=prompt_ref
    ):
        if isinstance(chunk, TextDelta):
            reply += chunk.text
        else:
            completion = chunk
    assert completion is not None
    return reply, completion


async def run(model_id: str, prompt_version: str | None) -> dict:
    prompt = get_prompts().render("ticket_classify", prompt_version)
    rows = []
    started = time.perf_counter()
    for text, expected in load_test():
        reply, completion = await classify(model_id, prompt.text, text, prompt.ref)
        got = parse_label(reply)
        rows.append({
            "text": text, "expected": expected, "reply": reply.strip(), "label": got,
            "correct": got == expected, "tricky": text in TRICKY_TEXTS,
            "latency_ms": completion.latency_ms, "cost_usd": completion.cost_usd or 0.0,
        })  # fmt: skip
        mark = "ok " if got == expected else "XX "
        print(f"  {mark} {expected:3} -> {reply.strip()[:12]:12}  {text[:70]}")

    tricky = [r for r in rows if r["tricky"]]
    summary = {
        "model": model_id,
        "prompt": prompt.ref,
        "accuracy": sum(r["correct"] for r in rows) / len(rows),
        "tricky_accuracy": sum(r["correct"] for r in tricky) / len(tricky),
        "invalid_replies": sum(r["label"] is None for r in rows),
        "avg_latency_ms": round(sum(r["latency_ms"] for r in rows) / len(rows)),
        "cost_usd": round(sum(r["cost_usd"] for r in rows), 6),
        "seconds": round(time.perf_counter() - started, 1),
        "n": len(rows),
    }
    return {"summary": summary, "rows": rows}


def report(result: dict) -> None:
    s = result["summary"]
    print(f"\n{s['model']} · {s['prompt']} · {s['n']} held-out requests")
    print(f"  accuracy          {s['accuracy']:.0%}")
    print(f"  tricky slice      {s['tricky_accuracy']:.0%}")
    print(f"  invalid replies   {s['invalid_replies']}")
    print(f"  avg latency       {s['avg_latency_ms']} ms")
    print(f"  cost              ${s['cost_usd']:.4f}")
    RESULTS_DIR.mkdir(exist_ok=True)
    path = RESULTS_DIR / f"tickets_{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps(result, indent=2))
    print(f"  report            {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--model", required=True, help="model id from config/models.yaml")
    parser.add_argument("--prompt", help="ticket_classify prompt version (default: active)")
    parser.add_argument(
        "--budget", type=float, help="stop calling models once this run has spent this many USD"
    )
    args = parser.parse_args()
    begin_script("eval", args.budget)
    report(asyncio.run(run(args.model, args.prompt)))


if __name__ == "__main__":
    main()
