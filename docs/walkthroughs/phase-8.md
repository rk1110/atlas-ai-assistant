# Phase 8 walkthrough: Fine-tune and launch

Phase 8 asked one question, "when is fine-tuning worth it?", and answered it with a measured experiment. It then prepared Atlas for launch: README, blog post draft, demo video script.

## What Phase 8 built

| File | What it does |
| --- | --- |
| `prompts/ticket_classify.yaml` | The routing instructions: v1 rules only (zero-shot), v2 rules + six examples (few-shot) |
| `backend/scripts/make_ticket_dataset.py` | Writes `data/finetune/tickets/{train,valid,test}.jsonl` from templates, deterministically |
| `config/finetune.yaml` | The LoRA training recipe, passed straight to `mlx_lm.lora` |
| `config/models.yaml` (`mlx-base`, `mlx-lora`) + `core/config.py` (`mlx_base_url`, `mlx_lora_url`) | The local models, as ordinary catalog entries |
| `backend/evals/ticket_run.py` | Classifies the 40 held-out requests with any catalog model; accuracy, tricky slice, invalid replies, latency, cost |
| `backend/tests/test_finetune.py` | The dataset is deterministic, train and test share no request, every label is present; label parsing is strict |
| `docs/finetune.md` | How to run the experiment, the results and what they mean |
| `README.md`, `docs/blog-post.md`, `docs/demo-video.md` | Launch material |

## Journey: from templates to a measured model

1. **Data.** `make_ticket_dataset` fills templates like "My {x} stopped working this morning." with values ("VPN", "printer", …): 6 templates × 10 values × 4 labels = 240 examples, split 216 train / 24 valid. Each example is a chat: system prompt (v1), the request, and the answer, which is just the label. The **test set** is 32 hand-written requests with *different* wording, plus 8 tricky ones ("My laptop was stolen" is SEC, not IT).
2. **Train.** `mlx_lm.lora --config config/finetune.yaml` downloads Llama 3.2 1B Instruct (4-bit, ~0.7 GB) and trains LoRA adapters on 8 of its 16 layers for 150 steps. `mask_prompt: true` means the loss counts only the label, so the model learns to *answer*, not to repeat the prompt. Result: an 11 MB adapter, 0.23% of the model's size, in about five minutes on an M4.
3. **Serve.** `mlx_lm.server` starts an OpenAI-compatible server on the Mac: the base model on port 8080, base + adapter on 8081. They run on the Mac, not in Docker, because MLX needs the Apple GPU.
4. **Call through the gateway.** The catalog entries use LiteLLM's `hosted_vllm/default_model` route ("any OpenAI-compatible server, no API key") at `host.docker.internal:808x`. So the eval calls `gateway.stream_chat("mlx-lora", …)` exactly like it calls Claude: same tracing, same cost ledger, and the model shows as unavailable when nothing is listening.
5. **Measure.** `evals.ticket_run` asks each model for a label per test request and accepts only a bare label: "IT or SEC" or a sentence counts as invalid, because a ticket needs one value.

## Results

| Setup | Accuracy | Tricky | Invalid | Latency | Cost / 40 |
| --- | --- | --- | --- | --- | --- |
| 1B, zero-shot | 15% | 25% | 22 | 125 ms | $0 |
| 1B, few-shot | 25% | 38% | 15 | 87 ms | $0 |
| 1B + LoRA | **88%** | 75% | 0 | 78 ms | $0 |
| Haiku, zero-shot | 98% | 100% | 0 | 668 ms | $0.0007 |

## Why it is built this way

| Choice | Why | Alternative |
| --- | --- | --- |
| LoRA, not a full fine-tune | Trains 0.23% of the weights: fits 16 GB, minutes not hours, and one base model can carry many small adapters | Full fine-tune (needs many times the memory) |
| MLX on the Mac | Uses the Apple GPU; free; nothing leaves the laptop | PyTorch + PEFT (slow without CUDA), a cloud GPU |
| A disjoint test set | Shared templates would let the model score by memorising sentence shapes; validation loss hit 0 for exactly that reason | Random split of one template pool (inflated numbers) |
| Same prompt for training and testing | The comparison isolates what training adds; base vs fine-tuned differ only in the adapter | Train without a system prompt (shorter, but not a fair comparison) |
| Through the gateway | Architecture principle 2; also gives the fine-tuned model tracing and cost rows for free | Call MLX directly from the eval |
| Haiku stays Atlas's router | Higher accuracy with no data to maintain, at ~$0.00002 per request | Swap in the LoRA model (faster and free, but 10 points worse) |

## When fine-tuning is worth it

Prompting first: it's cheaper to change and often good enough (Haiku: 98%). Fine-tune when **format** must be exact and a small model won't follow instructions, when **volume** makes per-call cost matter, when data **can't leave** your machines, when **latency** matters (78 ms vs 668 ms), or when it has to work **offline**. The price is a dataset to maintain and retraining whenever the labels change.

## Known limitations

- 40 test requests: one miss moves accuracy by 2.5 points. One seed, one base model.
- Synthetic, template-written data: real tickets are messier (typos, several issues at once).
- The LoRA misses need world knowledge ("pay an invoice to a new bank account" is a scam), which this data never taught.
- Local Ollama mode was deferred: `llama-local` stays in the catalog, unmeasured.

## Your exercises

**Exercise 1. Fix the misses with data.** Add training templates that teach the two patterns the LoRA model got wrong ("budget" in HR questions, payment requests that are scams). Retrain and re-run `evals.ticket_run --model mlx-lora`.
Done when: accuracy improves without any test request leaking into training (the tests check this).

**Exercise 2. Fewer steps or a smaller rank.** Train with `iters: 50`, then with `rank: 4`, and compare accuracy and adapter size.
Done when: a table of three runs is in the decision log, with one sentence on what you'd ship.

**Exercise 3. Record the demo.** Follow `docs/demo-video.md`.
Done when: the video link is in the README.
