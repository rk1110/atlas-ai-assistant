# Fine-tuning experiment (Phase 8): LoRA vs prompting for ticket routing

**Question:** can a small model, fine-tuned on a laptop, route employee requests to the right team (IT, HR, FIN, SEC) as well as prompting does?

## Run it

```bash
cd backend && uv run python -m scripts.make_ticket_dataset        # 1. data: 216 train, 24 valid, 40 test
cd .. && uvx --from mlx-lm==0.32.2 mlx_lm.lora --config config/finetune.yaml   # 2. train (~5 min on an M4)

# 3. serve on your Mac (MLX needs the Apple GPU, so not in Docker), one terminal each
uvx --from mlx-lm==0.32.2 mlx_lm.server --model mlx-community/Llama-3.2-1B-Instruct-4bit --port 8080
uvx --from mlx-lm==0.32.2 mlx_lm.server --model mlx-community/Llama-3.2-1B-Instruct-4bit \
    --adapter-path data/finetune/adapters/ticket-lora --port 8081

# 4. compare (models mlx-base / mlx-lora in config/models.yaml go through the normal gateway)
docker compose exec backend python -m evals.ticket_run --model mlx-base [--prompt v2]
docker compose exec backend python -m evals.ticket_run --model mlx-lora
docker compose exec backend python -m evals.ticket_run --model claude-haiku --budget 0.05
```

## Results (2026-12-15, 40 held-out requests, 8 of them tricky)

| Setup | Accuracy | Tricky | Invalid replies | Latency | Cost / 40 |
| --- | --- | --- | --- | --- | --- |
| Llama 3.2 1B, zero-shot prompt (v1) | 15% | 25% | 22 | 125 ms | $0 |
| Llama 3.2 1B, few-shot prompt (v2) | 25% | 38% | 15 | 87 ms | $0 |
| **Llama 3.2 1B + LoRA** (v1 prompt) | **88%** | 75% | **0** | **78 ms** | $0 |
| Claude Haiku 5.5, zero-shot (v1) | 98% | 100% | 0 | 668 ms | $0.0007 |
| Claude Haiku 5.5, few-shot (v2) | 98% | 100% | 0 | 605 ms | $0.0013 |

## What it shows

- **Fine-tuning fixed the format first.** The base 1B model mostly ignored "reply with only the label": it chatted, echoed the prompt ("IT: devices, …") or refused. After 150 LoRA steps it answered with exactly one label every time. Examples teach format far more reliably than instructions do for a small model.
- **It learned the task, not just the templates.** The test requests share no template with training, and it got 88%, against 15–25% for prompting the same model. Few-shot examples helped the base model only a little.
- **It's still weaker than a big model on judgement.** Its misses are the cases needing world knowledge: an invoice to a "new bank account" is a scam (SEC), not a payment (FIN). And "budget" pulled two HR questions to FIN. The training data had none of these patterns, so fixing them means better data, not more steps.
- **Trade-off:** the fine-tuned model is ~8x faster and free per call, private (nothing leaves the laptop) and works offline, but costs data work and retraining when the teams change. Haiku is more accurate, with no training, for $0.00002 per request. **For Atlas, Haiku stays the router**; a fine-tune makes sense at high volume, offline, or under strict data rules.

## Limits of this experiment

40 test requests (one miss = 2.5 points), synthetic text written from templates, one seed, one base model. The validation loss reached 0 because validation shares the training templates, so it was not a useful stopping signal; the disjoint test set is the honest number.
