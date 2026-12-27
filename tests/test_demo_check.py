"""The live-demo check: a fallback must never pass as an answer, and the cap must hold. No browser and no network."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import demo_check as dc  # noqa: E402

BRIEF = "Sourced findings\n\n12\n\nQuotes found on their page\n\n11/12\n\nCost\n\n$0.127\n\nTime\n\n95 s"


def test_the_whole_plan_fits_under_the_cap():
    assert sum(d.most_usd for d in dc.DEMOS) <= dc.CAP_USD == 0.50
    assert all(d.expected_usd < d.most_usd for d in dc.DEMOS) and len({d.app for d in dc.DEMOS}) == 5


def test_each_question_goes_to_the_page_with_the_input():
    # Stage 6 opens on its schedule and Stage 2 on its inbox. The first dry run waited for a chat box on the schedule.
    paths = {d.stage: d.path for d in dc.DEMOS}
    assert paths == {"1": "", "2": "write", "6": "concierge", "8": "", "pre-sales": ""}


@pytest.mark.parametrize(
    ("judge", "text", "notices", "ok"),
    [
        (dc.judge_documents, "Check-in is at 4 PM.\nAnswered from the documents", 0, True),
        (dc.judge_documents, "The demo is temporarily unavailable. Please try again later.", 1, False),
        (dc.judge_agent, "What the agent did · 5 steps in 4.1 s\nDraft reply", 0, True),
        (dc.judge_agent, "so this is a safe holding reply and a task for the front desk\nWhat the agent did", 1, False),
        (dc.judge_agent, "The assistant is temporarily unavailable.", 1, False),
        (dc.judge_model_calls, "Steps: 3 · 2.9 s · 2 model call(s)", 0, True),
        (dc.judge_model_calls, "Steps: 1 · 0.1 s · 0 model call(s)", 0, False),
        (dc.judge_model_calls, "That didn't work: the model didn't answer in time.", 1, False),
        (dc.judge_brief, BRIEF, 0, True),
        (dc.judge_brief, BRIEF.replace("$0.127", "$0.000"), 0, False),
        (dc.judge_brief, BRIEF.replace("\n12\n", "\n0\n"), 0, False),
        (dc.judge_brief, "Live briefs without a demo code are limited to 3 a day", 1, False),
    ],
)
def test_only_a_model_answer_passes(judge, text, notices, ok):
    assert (judge(text, notices) == "") is ok


def test_a_question_that_does_not_fit_is_not_sent_and_the_count_survives_a_restart(tmp_path):
    research = dc.DEMOS[-1]
    assert dc.Sent(tmp_path / "sent.jsonl").reserve(research)
    assert not dc.Sent(tmp_path / "sent.jsonl").reserve(research)
    assert dc.Sent(tmp_path / "sent.jsonl").held() == research.most_usd


@pytest.fixture
def fake(monkeypatch):
    """Stands in for the browser. `asked` lists what was really sent."""
    asked, broken = [], set()

    def ask(_page, demo):
        asked.append(demo.app)
        if demo.app in broken:
            raise TimeoutError("sk-ant-not-a-real-one took too long")
        return "", "fine", 1.0

    monkeypatch.setattr(dc, "open_page", lambda _browser, demo: demo)
    monkeypatch.setattr(dc, "look", lambda _page, _demo: "")
    monkeypatch.setattr(dc, "ask", ask)
    return asked, broken


def test_a_dry_run_sends_nothing(tmp_path, fake):
    assert dc.go(None, tmp_path, dry=True) == 0
    assert fake[0] == [] and not (tmp_path / "dry/sent.jsonl").exists() and not (tmp_path / "real").exists()


def test_a_second_run_asks_only_what_failed_and_stays_under_the_cap(tmp_path, fake):
    asked, broken = fake
    broken.add("resort-activities-concierge")
    assert dc.go(None, tmp_path, dry=False) == 1 and len(asked) == 5
    broken.clear()
    assert dc.go(None, tmp_path, dry=False) == 0 and asked[5:] == ["resort-activities-concierge"]
    assert dc.go(None, tmp_path, dry=False) == 0 and len(asked) == 6
    assert dc.Sent(tmp_path / "real/sent.jsonl").held() <= dc.CAP_USD


def test_a_failed_brief_is_never_paid_for_twice(tmp_path, fake):
    asked, broken = fake
    broken.add("fde-account-research-agent")
    dc.go(None, tmp_path, dry=False)
    assert dc.go(None, tmp_path, dry=False) == 1
    assert asked.count("fde-account-research-agent") == 1


def test_nothing_that_looks_like_a_key_is_saved(tmp_path, fake):
    fake[1].add("hotel-ops-assistant")
    dc.go(None, tmp_path, dry=False)
    saved = (tmp_path / "real/results.json").read_text(encoding="utf-8")
    assert "sk-ant" not in saved and "[key removed]" in json.loads(saved)[0]["wrong"]
