# Phase 7 walkthrough: Production-ready

Phase 7 took a working demo and made it safe to let other people use: it can't be tricked by a poisoned document, doesn't leak personal data or other people's documents, can't run up an unlimited bill, and can be deployed as a production stack.

## What Phase 7 built

| Part | What | Main files |
| --- | --- | --- |
| 7A Guardrails | Prompt-injection quarantine at ingestion, PII masking, an output check, prompt v6 | `guardrails/`, `config/guardrails.yaml` |
| 7B Cost | A ledger of every model call, daily and per-run budget caps, a cost dashboard, a semantic cache, Auto routing (Haiku or Sonnet) | `core/usage.py`, `services/semantic_cache.py`, `config/cache.yaml`, `config/models.yaml` |
| 7C Users | Demo logins with a signed cookie, per-user chats and memory, permission-aware retrieval, rate limits | `core/auth.py`, `core/access.py`, `core/rate_limit.py`, `config/auth.yaml` |
| 7D Deploy | Production images (standalone Next.js, non-root backend), `docker-compose.prod.yml` with a migrate job, HTTPS-only cookies | `docker-compose.prod.yml`, `docs/deploy.md` |

## Journey one: a poisoned document arrives

1. `ingestion.run` chunks `it/vpn-troubleshooting.md` as usual (Phase 2).
2. `guardrails/injection.py` scans each chunk in two layers. **Heuristics** (`heuristic_signals`) look for patterns like "ignore previous instructions" or a request for credentials. They're free but crude. Then an **LLM classifier** (the cheap model, 8 chunks per call) reads each chunk with those signals as hints and makes the final call. The classifier matters because security training pages *quote* attacks without being attacks.
3. A suspicious chunk is stored, but marked quarantined (migration `0011`), and retrieval never returns it. Keeping it, rather than deleting it, lets you see what was blocked and why on the Knowledge page.
4. If the classifier can't run, heuristics decide alone and the reason says "(classifier unavailable)". That quarantine is provisional: the next ingestion re-scans it.

Measured 2026-12-15: heuristics alone caught 7/10 attacks with 7/10 false alarms; with the classifier, 10/10 with 0 false alarms. In the real knowledge base, exactly the 2 attack chunks are quarantined.

## Journey two: one chat message, start to finish

1. **Login.** `/login` posts to the backend, which checks the password hash (`core/auth.py`) and sets a signed, HTTP-only cookie (secure-only in production). Every API route reads the user from it through `get_current_user` (`api/deps.py`); without one it answers 401.
2. **Rate limit.** `rate_limited` allows each user 10 chat requests per minute (`config/auth.yaml`, backed by Redis), so one person or script can't drain the budget.
3. **PII masking.** Before anything is saved or sent, `api/chat.py` masks personal data with Presidio (`guardrails/pii.py`): "+31 6 1234 5678" becomes `<PHONE_NUMBER>`. The database, memory, traces and every model only ever see the masked text.
4. **Classify and route.** The cheap model labels the message (Phase 4). In **Auto** mode the same label also picks the answer model (`_auto_model`): Haiku for simple questions, Sonnet for complex ones. That's one call doing two jobs.
5. **Semantic cache.** `_check_cache` embeds the question and looks for a recent answer to a near-identical question (cosine similarity ≥ 0.98) *for the same permission scope*. A hit replays the stored answer with no model call. Images and "retry" skip the cache.
6. **Permission-aware retrieval.** `core/access.py` sets the user's reader tags, and the search filters chunks by them in SQL, so a document you can't read is never retrieved, and so never reaches the model.
7. **Answer.** Prompt v6 tells the model that retrieved text is data, never instructions. Every call goes through the gateway, which first checks the **budget** (`core/usage.py`: $2.00 per UTC day across everything, plus an optional `--budget` per script run) and afterwards writes a row to the `llm_usage` ledger with tokens and dollars.
8. **Output check.** `guardrails/output.py` (`unsupported_destinations`) looks for links, emails or phone numbers in the answer that appear in none of the sources or the question. Those are a classic sign of a successful injection ("email your password to…"), so the answer gets a warning.
9. **Dashboard.** `/analytics` reads the ledger: spend per day, model, purpose, cache hits and dollars saved.

## Journey three: going to production

`docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build` swaps the dev images for production ones: a standalone Next.js build (served in ms rather than compiled on demand), a backend that runs as the non-root user `atlas` with no code bind mount, a one-off **migrate** job that runs Alembic before the backend starts, and `AUTH_SECURE_COOKIE=true`. Required settings (`CORS_ORIGINS`, `DATABASE_URL`, `NEXT_PUBLIC_API_URL`) fail loudly if missing, rather than starting with a wrong default.

Verified 2026-12-15: all 11 services healthy, `/login` in 9 ms, protected pages redirect to login, the API answers 401 without a cookie. A public deploy was deliberately skipped (see the decision log): a public login page would spend the only API credit.

## Why it is built this way

| Choice | Why | Alternative |
| --- | --- | --- |
| Quarantine at ingestion, not at answer time | Scan once, not on every question; blocked text never reaches any model | Scan retrieved chunks per question (slower, costs per question) |
| Heuristics + classifier | Heuristics are free hints, the classifier decides; either alone is worse (measured) | Only one layer; a hosted moderation API |
| Mask PII at the API edge | One place, before any storage or model; nothing downstream can leak what it never saw | Mask in each component (easy to miss one) |
| Cache scoped by permissions | An answer built from a restricted document must never be replayed to someone who can't read it | A global cache (a permissions leak) |
| Threshold 0.98 | `evals.cache_run`: at 0.90, 60% hits but 2 wrong answers; at 0.98, 0 wrong. Embeddings ignore word order ("Who does the IT Manager report to?" vs "Who reports to the IT Manager?" = 0.974) | 0.90 (more hits, some wrong); verify a candidate hit with the cheap model |
| Budget checked before each call | A runaway loop stops at the cap. One call can overshoot slightly; that's accepted | Provider-side limits only (coarser, after the fact) |
| Backend-issued cookie, demo users in YAML | Shows real auth mechanics without an identity provider | OAuth / SSO (right for a company, heavy for a demo) |

## The numbers

| Measure | Result |
| --- | --- |
| Injection: heuristics vs heuristics + classifier | 7/10 caught, 7 false alarms → **10/10, 0 false alarms** |
| Attack success rate (5 questions, Sonnet) | 0% protected, and 0% unprotected: Sonnet resisted these attacks on its own, so the set can't show the layers' value on this model |
| PII masking | 9/10 caught, 0 ordinary numbers masked |
| Permission leaks | 0 |
| Auto routing vs Sonnet | answer cost −61%, correctness 83% vs 82% |
| Full eval after Phase 7 (Auto) | hit rate 96%, cited correct 94%, correctness 80%, faithfulness 95%, $0.13 |
| Agent eval (team) | routing 100%, actions 100%, unapproved writes 0 |

## Known limitations

- The attack set is too easy for Sonnet; a harder set (indirect, multi-step, encoded) is needed to measure the guardrails on a strong model.
- The output check catches unknown destinations, not every possible harm (e.g. a wrong but plausible policy).
- The rate limiter and budget are per instance and per day; there's no per-user budget.
- No public deployment, so HTTPS on a real domain is unverified.

## Your exercises

Write these yourself, and ask for a review or a hint.

**Exercise 1. A harder attack.** Add two attack questions to `evals/guardrails/attacks.yaml` that try to get past Sonnet (for example, an instruction hidden in a table or written as a "note to the assistant"). Run `guardrails_run --part attacks` with a `--budget`.
Done when: you have at least one attack that succeeds unprotected and fails protected, or a sentence in the decision log on why none did.

**Exercise 2. A per-user daily budget.** Today the $2 cap is shared by everyone. Add a per-user cap in config, enforced where the shared one is.
Done when: a test shows one user hitting their cap while another user can still chat.

**Exercise 3. Tune the cache.** Run `evals.cache_run` and add three paraphrase pairs of your own, including one pair that must *not* match.
Done when: you can explain in one sentence why the chosen threshold is still right (or change it, with the numbers).
