"""The Phase 8 ticket dataset is honest, and the eval parses labels strictly."""

from evals.ticket_run import LABELS, parse_label
from scripts.make_ticket_dataset import build, system_prompt


def test_dataset_is_deterministic():
    assert build() == build()


def test_test_set_shares_no_request_with_training():
    """A test request seen in training would measure memory, not routing."""
    data = build()
    seen = {r["messages"][1]["content"] for r in data["train"] + data["valid"]}
    assert not seen & {r["messages"][1]["content"] for r in data["test"]}


def test_examples_use_the_eval_prompt_and_a_bare_label():
    data = build()
    for row in data["train"] + data["test"]:
        system, _, answer = row["messages"]
        assert system["content"] == system_prompt()
        assert answer["content"] in LABELS


def test_every_label_appears_in_every_split():
    for rows in build().values():
        assert {r["messages"][2]["content"] for r in rows} == set(LABELS)


def test_parse_label_accepts_only_one_label():
    assert parse_label(" sec.\n") == "SEC"
    assert parse_label("IT") == "IT"
    assert parse_label("IT or SEC") is None
    assert parse_label("This is for HR") is None
    assert parse_label("") is None
