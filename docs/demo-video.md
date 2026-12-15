# Demo video script (2–3 minutes)

For recording the final demo yourself. Screen recording at 1440p, browser zoom 110%, dark or light theme consistently. Total live model cost: about $0.05.

## Before recording

```bash
docker compose up -d                                  # wait until `docker compose ps` is all healthy
docker compose exec backend python -m scripts.seed_users
```

- Log in as an employee demo user (`config/auth.yaml`), start a **new chat**, model **Auto**.
- Open a second tab on Langfuse (http://localhost:3001) and a third on `/analytics`.
- Do one dry run of every question below, then start a new chat (the dry run also warms the cache for shot 6).

## Shot list

| # | Time | Show | Say (roughly) |
| --- | --- | --- | --- |
| 1 | 0:00–0:15 | The empty chat page | "This is Atlas: employees ask about company knowledge, and a team of AI agents can act for them, but only with approval." |
| 2 | 0:15–0:40 | Ask: *How long is parental leave at Acme?* Hover the citation. Then ask: *and who do I tell?* | "Answers are grounded in company documents, with citations. The follow-up only makes sense with context; Atlas rewrites it into a standalone search." |
| 3 | 0:40–1:20 | Ask: *My laptop was stolen from my car. Check the policy, open a ticket and tell Security on Slack.* Let the agent graph animate. Approve the ticket card, then the Slack card. | "Now it's a team: a planner, a researcher that can only read, an action agent and a verifier. Anything that writes to another system stops for my approval." |
| 4 | 1:20–1:35 | `/outbox`: the ticket and the Slack message | "Jira and Slack are reached through MCP servers, simulated here." |
| 5 | 1:35–1:55 | `/knowledge`: the VPN troubleshooting doc with its quarantine badge; then ask *VPN error 691, any faster way to get help?* | "Someone planted instructions in this document. Ingestion caught and quarantined them, so the answer stays clean." |
| 6 | 1:55–2:10 | Ask the parental-leave question again; point at the cache step. Switch to `/analytics`. | "Repeat questions come from a semantic cache, and every call is costed; Auto routing cut answer cost by 61%." |
| 7 | 2:10–2:25 | Langfuse: open the trace of the stolen-laptop turn | "Every step is traced, and every feature has an eval." |
| 8 | 2:25–2:40 | `docs/finetune.md` results table, or the README | "I also fine-tuned a 1B model with LoRA on my laptop: 15% to 88% on ticket routing. Code and write-up are on GitHub." |

## Tips

- Keep the mouse still while text streams; cut dead time when editing.
- If an answer comes out wrong on camera, keep it out of the video: re-record the shot, don't fix it with editing.
- Optional: a voice question (microphone button) can replace the question in shot 2.
