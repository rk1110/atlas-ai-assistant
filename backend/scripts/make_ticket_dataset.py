"""Make the synthetic ticket-classification dataset for the Phase 8 fine-tune.

    cd backend && uv run python -m scripts.make_ticket_dataset

Writes data/finetune/tickets/{train,valid,test}.jsonl in the chat format mlx-lm trains on:
{"messages": [system, user, assistant]} with the assistant reply being just the label.

Why synthetic, from templates: no company data may be used, and templates give exact labels.
Why the test set uses DIFFERENT templates and words than training: with shared templates a
fine-tuned model can score 100% by memorising sentence shapes, which says nothing about new
requests. Disjoint templates measure whether it learned the routing rules. The test set also
has a "tricky" slice (stolen devices are SEC, broken finance tools are IT) where the obvious
keyword points at the wrong team.

Deterministic (fixed seed), so re-running gives the same files.
"""

import json
import random
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "finetune" / "tickets"
PROMPT = ROOT / "prompts" / "ticket_classify.yaml"
SEED = 8

# label -> (templates, slot values). "{x}" is filled from the slot values.
TRAIN: dict[str, tuple[list[str], list[str]]] = {
    "IT": (
        [
            "My {x} stopped working this morning.",
            "Can someone help, my {x} keeps failing?",
            "I need a replacement {x}, mine is broken.",
            "The {x} is really slow since the last update.",
            "Please fix my {x}, I can't work.",
            "Is there a known issue with the {x} today?",
        ],
        [
            "laptop",
            "VPN",
            "keyboard",
            "email account",
            "wifi",
            "printer",
            "docking station",
            "password reset",
            "Outlook calendar",
            "second screen",
        ],
    ),
    "HR": (
        [
            "I'd like to ask about {x}.",
            "Who can explain my {x} to me?",
            "I need to update my {x}.",
            "Can HR confirm my {x}?",
            "I have a question about {x}.",
            "Please send me the policy on {x}.",
        ],
        [
            "parental leave",
            "vacation days",
            "sick leave",
            "pension plan",
            "health benefits",
            "home address",
            "probation review",
            "employment contract",
            "bereavement leave",
            "a reference letter",
        ],
    ),
    "FIN": (
        [
            "My {x} hasn't been paid yet.",
            "How do I submit a {x}?",
            "Can finance approve my {x}?",
            "There's a mistake in my {x}.",
            "When will my {x} be processed?",
            "Who signs off on a {x} over 500 euros?",
        ],
        [
            "expense claim",
            "travel reimbursement",
            "supplier invoice",
            "purchase order",
            "corporate card statement",
            "mileage claim",
            "conference fee refund",
            "team budget",
            "hotel bill",
            "client dinner receipt",
        ],
    ),
    "SEC": (
        [
            "I think I got a {x}.",
            "I need to report a {x}.",
            "There was a {x} on my account last night.",
            "What do I do about a {x}?",
            "Urgent: possible {x}.",
            "Please look into a {x} I noticed.",
        ],
        [
            "phishing email",
            "suspicious login",
            "stolen laptop",
            "lost access badge",
            "malware warning",
            "fake invoice scam",
            "unknown USB stick",
            "data leak",
            "password shared by mistake",
            "tailgating incident",
        ],
    ),
}

# Held-out phrasing and vocabulary: none of these templates or values appear in TRAIN.
TEST: dict[str, list[str]] = {
    "IT": [
        "The projector in room 4 won't connect to my machine.",
        "Teams crashes every time I share my screen.",
        "I forgot my login and I'm locked out.",
        "Our shared drive is not showing up on my computer.",
        "My headset microphone isn't detected.",
        "Can I get admin rights to install Python?",
        "The intranet page gives an error 500.",
        "My phone doesn't receive work email anymore.",
    ],
    "HR": [
        "I'm getting married in June, does that give extra days off?",
        "How much notice do I need to give if I resign?",
        "Can I work part-time after my maternity leave?",
        "My manager and I disagree about my performance rating.",
        "Is there a budget for training courses for me?",
        "I want to change my last name in the system after the wedding.",
        "How many days can I carry over to next year?",
        "I'd like to talk to someone confidentially about my team.",
    ],
    "FIN": [
        "I paid for the team lunch myself, how do I get the money back?",
        "The vendor says we owe them for March.",
        "My per diem for the Berlin trip is missing.",
        "Can we prepay the software licence for next year?",
        "I was charged twice for the same flight.",
        "Which cost centre should the workshop go on?",
        "Our department overspent, who do I tell?",
        "I need an advance for an upcoming business trip.",
    ],
    "SEC": [
        "Someone called pretending to be IT and asked for my code.",
        "I left my badge in a taxi.",
        "A stranger followed me through the secure door.",
        "I opened an attachment and now my files have weird extensions.",
        "I got a text saying my account is blocked, with a link.",
        "Our customer list showed up on a public website.",
        "My colleague's screen was showing someone else logged in remotely.",
        "There's a login alert from a country I've never been to.",
    ],
}

# Tricky slice: the obvious keyword points to the wrong team.
TRICKY: list[tuple[str, str]] = [
    ("My laptop was stolen from my car.", "SEC"),
    ("Someone took my work phone at the airport.", "SEC"),
    ("I typed my password into a fake HR portal.", "SEC"),
    ("An email asked me to pay an urgent supplier invoice to a new bank account.", "SEC"),
    ("The expense app won't let me upload receipts.", "IT"),
    ("The payroll website shows a blank page.", "IT"),
    ("I can't log in to the leave booking tool.", "IT"),
    ("The finance spreadsheet macros stopped running.", "IT"),
]

PREFIXES = ["", "", "", "Hi, ", "Hello team, ", "Quick one: ", "Sorry to bother you, "]


def system_prompt() -> str:
    """The active prompt version's text: training and testing use the same instructions."""
    spec = yaml.safe_load(PROMPT.read_text())
    return spec["versions"][spec["active"]]["template"].strip()


def example(system: str, text: str, label: str) -> dict:
    return {
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": text},
            {"role": "assistant", "content": label},
        ]
    }


def train_texts(rng: random.Random) -> list[tuple[str, str]]:
    """Every template x value combination, with a random greeting: 6 x 10 = 60 per label."""
    rows = []
    for label, (templates, values) in TRAIN.items():
        for template in templates:
            for value in values:
                rows.append((rng.choice(PREFIXES) + template.format(x=value), label))
    return rows


def build() -> dict[str, list[dict]]:
    rng = random.Random(SEED)
    system = system_prompt()
    train = train_texts(rng)
    rng.shuffle(train)
    n_valid = len(train) // 10
    test = [(t, label) for label, texts in TEST.items() for t in texts] + TRICKY
    return {
        "train": [example(system, t, label) for t, label in train[n_valid:]],
        "valid": [example(system, t, label) for t, label in train[:n_valid]],
        "test": [example(system, t, label) for t, label in test],
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for split, rows in build().items():
        path = OUT / f"{split}.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        print(f"{split:6} {len(rows):4} examples -> {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
