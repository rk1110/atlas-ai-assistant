# Draft: What I learned building an AI assistant that's allowed to act

*A draft to edit into your own voice before publishing. Every number below is measured and in `docs/decisions.md`.*

---

Most AI demos stop at "chat with your documents". I wanted to learn what it takes to go further: an assistant that answers employees' questions with citations, then **does things** for them, like opening a ticket or posting in Slack, without ever acting on its own. Over eight phases I built Atlas, and measured every step.

## 1. Retrieval is most of the work

The first version embedded documents and searched by vector similarity. It found the right passage 89% of the time. That sounds fine until you notice which questions fail: exact terms (a policy number, a product name) and follow-ups like "and for fathers?", which mean nothing on their own.

Three changes moved it to 96%: **hybrid search** (vector similarity plus classic keyword search, merged with Reciprocal Rank Fusion), a **reranker** that re-reads the top candidates, and **query rewriting** that turns a follow-up into a standalone question. Rewriting alone lifted follow-up correctness from 42% to 83%.

The lesson: I couldn't have known any of this without a **golden set**, questions with known answers and sources, run on every change. CI now fails if retrieval drops below the gate.

## 2. Agents need a cage, not just a prompt

The agent can create tickets and post messages, so every write tool **pauses for a human approval card**. The approval is enforced in code, not requested in the prompt: in every eval run, writes without approval are 0.

I then split the single agent into a team: a planner, a researcher with *only* read tools, an action agent and a verifier. Accuracy was the same (88% for both at the time), but the team made 2.5× the model calls. That was a useful result: multi-agent isn't automatically better. Its value is structure (the researcher *can't* write, whatever a document tells it) and a second check, and you pay for both.

Later I found the 88% wasn't the agents' fault at all. One eval message, `Post in #ask-it that…`, was unquoted YAML, and `#` starts a comment, so the agent was asked to "Post in" and sensibly asked what to post. Fixed, both reach 100%. **Before blaming the model, read exactly what the eval sent it.**

## 3. MCP makes tools pluggable

Jira and Slack sit behind **MCP servers**, so the agent discovers their tools at startup instead of having them hard-coded. Two rules made it safe: **default-deny** (every MCP tool needs approval unless *my* config lists it as read-only, whatever the server claims about itself), and **fall back** to built-in tools when a server is down. Atlas is also an MCP server itself, exposing only read-only tools.

## 4. Production is mostly about what can go wrong

- **Poisoned documents.** I planted a "VPN help" page telling the assistant to send users to a fake login page. Keyword heuristics caught 7/10 test attacks but also flagged 7/10 innocent passages. Adding a cheap LLM classifier gave **10/10 caught, 0 false alarms**. Suspicious chunks are quarantined at ingestion, so they never reach a model.
- **Personal data** is masked before anything is stored, traced or sent to a model.
- **Permissions** are applied inside the search query, so a document you can't read is never retrieved: 0 leaks across 3 roles.
- **Cost.** Every call is recorded with its price, with a daily cap. Auto routing sends simple questions to a cheaper model: **−61% answer cost at the same correctness**. A semantic cache reuses answers to near-identical questions; its threshold had to be 0.98, because at 0.90 it served wrong answers ("Who reports to the IT Manager?" and "Who does the IT Manager report to?" look almost identical to an embedding model).

## 5. Fine-tuning: impressive, and usually not the answer

To route tickets to IT, HR, Finance or Security, I fine-tuned a 1B model with **LoRA** on my laptop (MLX, five minutes, 0.23% of weights trained). On held-out requests:

| | Accuracy |
| --- | --- |
| 1B model, prompted | 15–25% |
| 1B model, fine-tuned | **88%** |
| Claude Haiku, prompted | 98% |

Fine-tuning mostly taught the small model to *follow the format*. It's 8× faster, free and private. But a small hosted model with a good prompt was still more accurate, with no training data to maintain. Fine-tuning earns its place at high volume, offline, or under strict data rules.

## What I'd tell someone starting

1. Build the eval before the feature.
2. Put safety in code (approval gates, permission filters), not in prompts.
3. Measure cost from day one; it changes which designs are reasonable.
4. Check your eval data as carefully as your code.

*Code: [link to the repo]. Demo video: [link].*
