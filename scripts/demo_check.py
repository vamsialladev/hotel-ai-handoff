"""Can each live demo still get an answer from the model? One question per app, asked the way a visitor asks it.

The daily health check says an app is up. It can't say that the app's model key works: every app shows a polite notice
or a safe reply when the model doesn't answer, and stays up. This check sends one fixed question to each of five apps in
a browser and reads what comes back.

    python scripts/demo_check.py estimate   the questions, the expected cost and the cap. Opens nothing
    python scripts/demo_check.py dry        opens every page and finds its input. Types nothing, sends nothing
    python scripts/demo_check.py run        sends the questions. Costs about $0.14, at most $0.50

Money: the apps use their own deployed key, so this script needs no key and can't see the bill. It holds the cap by
counting: before a question is sent, the most it could cost is written to `sent.jsonl`, and a question that doesn't fit
under the cap is never sent. Each question is sent once. `run` again skips what was already answered, and asks a failed
one again only while it fits.

Exit codes: 0 every demo answered, 1 at least one didn't, 3 refused to start.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "reports" / "demo-check"
CAP_USD = 0.50
LABEL = "measured (real model run on synthetic data)"
MAIN = "[data-testid=stMainBlockContainer]"  # stMain is missing on a page with a chat box at the bottom
ALERT = f"{MAIN} [data-testid=stAlert]"
CHAT = "[data-testid=stChatInputTextArea]"
KEY = re.compile(r"sk-ant-[A-Za-z0-9_\-]+")


@dataclass(frozen=True)
class Demo:
    stage: str
    app: str
    path: str
    ask: str
    expected_usd: float  # from the app's own saved evaluation
    most_usd: float  # every turn it may take, at its token limit, on a long prompt
    done: str  # text that appears only when the app has finished
    judge: Callable[[str, int], str]  # (page text, new notices) -> "" when the model answered, else what is wrong
    wait_s: int = 120

    @property
    def url(self) -> str:
        return f"https://{self.app}.streamlit.app/~/+/{self.path}"  # the app itself, without the hosting frame


def judge_documents(text: str, notices: int) -> str:
    if "Answered from the documents" in text or "Check with a manager" in text:
        return ""
    return "a notice instead of an answer" if notices else "no answer from the documents"


def judge_agent(text: str, notices: int) -> str:
    if "safe holding reply and a task" in text:
        return "the model didn't finish: the app showed its safe holding reply"
    if "What the agent did" not in text:
        return "a notice instead of a draft" if notices else "no draft"
    return ""


def judge_model_calls(text: str, notices: int) -> str:
    found = re.findall(r"(\d+) model call\(s\)", text)
    if not found:
        return "a notice instead of an answer" if notices else "no answer"
    return "" if int(found[-1]) else "an answer without a model call"


def judge_brief(text: str, notices: int) -> str:
    findings, cost = (re.search(p, text) for p in (r"Sourced findings\s+(\d+)", r"Cost\s+\$([\d.]+)"))
    if not findings or not cost:
        return "a notice instead of a brief" if notices else "no brief"
    if float(cost[1]) == 0:
        return "a brief that cost nothing: a saved one"
    return "" if int(findings[1]) else "a brief without a sourced finding"


CALLS = r"\d+ model call\(s\)"
DEMOS = (
    Demo(
        "1",
        "hotel-ops-assistant",
        "",
        "What time is check-in?",
        0.0002,
        0.02,
        "Answered from the documents|Check with a manager",
        judge_documents,
    ),
    Demo(
        "2",
        "guest-request-agent",
        "write",
        "Hi, we arrive Friday with our dog. Is there a pet fee, and can we check out late?",
        0.0013,
        0.03,
        "What the agent did",
        judge_agent,
    ),
    Demo(
        "6",
        "resort-activities-concierge",
        "concierge",
        "Which activities are good for two children on a rainy day?",
        0.0008,
        0.03,
        CALLS,
        judge_model_calls,
    ),
    Demo(
        "8",
        "hotel-ops-analytics-agent",
        "",
        "What was total revenue at Beach Resort in October 2026?",
        0.0003,
        0.03,
        CALLS,
        judge_model_calls,
    ),
    Demo(
        "pre-sales",
        "fde-account-research-agent",
        "",
        "Club Med",
        0.135,
        0.35,
        "Quotes found on their page",
        judge_brief,
        420,
    ),
)


# ---------- the cap ----------


class Sent:
    """Every question that was sent, written before it goes out, so a crash can't lose one."""

    def __init__(self, path: Path, cap: float = CAP_USD) -> None:
        self.path, self.cap = path, cap

    def rows(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line]

    def held(self) -> float:
        return sum(r["most_usd"] for r in self.rows())

    def reserve(self, demo: Demo) -> bool:
        if round(self.held() + demo.most_usd, 6) > self.cap:
            return False
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"app": demo.app, "most_usd": demo.most_usd, "at": now()}) + "\n")
        return True


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------- the browser ----------


def open_page(browser, demo: Demo):
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.goto(demo.url, timeout=120_000)
    box, wake = input_of(page, demo), page.get_by_role("button", name=re.compile("get this app back up", re.I))
    box.or_(wake).first.wait_for(timeout=120_000)
    if wake.count():
        wake.first.click()
    box.wait_for(timeout=240_000)
    page.wait_for_timeout(2_000)  # a Streamlit page draws its parts one after another
    return page


def input_of(page, demo: Demo):
    if demo.stage == "2":
        return page.get_by_label("Guest email", exact=True)
    if demo.stage == "pre-sales":
        return page.get_by_label("Hotel or resort company", exact=True)
    return page.locator(CHAT)


def button_of(page, demo: Demo):
    names = {"2": "Run the agent", "pre-sales": "Research live"}
    return page.get_by_role("button", name=re.compile(names[demo.stage])) if demo.stage in names else None


def look(page, demo: Demo) -> str:
    """Without sending: is there a place to ask, and is it open?"""
    button = button_of(page, demo)
    if not input_of(page, demo).is_enabled():
        return "the input is closed"
    if button is not None and not button.first.is_enabled():
        return "the button is closed"
    return "the page already shows an answer" if re.search(demo.done, page.locator(MAIN).inner_text()) else ""


def ask(page, demo: Demo) -> tuple[str, str, float]:
    """Sends the question. Returns what is wrong ("" for nothing), the page's text and the seconds it took."""
    before, start = page.locator(ALERT).count(), time.perf_counter()
    box, button = input_of(page, demo), button_of(page, demo)
    box.fill(demo.ask)
    if button is None:
        box.press("Enter")
    else:
        box.press("Tab")
        page.wait_for_timeout(1_000)
        button.first.click()
    page.wait_for_function(
        "([main, alert, done, before]) => new RegExp(done).test(document.querySelector(main)?.innerText ?? '')"
        " || document.querySelectorAll(alert).length > before",
        arg=[MAIN, ALERT, demo.done, before],
        timeout=demo.wait_s * 1_000,
    )
    seconds = time.perf_counter() - start
    page.wait_for_timeout(2_000)
    text = page.locator(MAIN).inner_text()
    return demo.judge(text, page.locator(ALERT).count() - before), text, round(seconds, 1)


def check(browser, demo: Demo, sent: Sent | None) -> dict:
    """One app. With `sent` None nothing is typed or sent."""
    row = {"stage": demo.stage, "app": demo.app, "asked": demo.ask if sent else None, "at": now()}
    was_sent = False
    try:
        page = open_page(browser, demo)
        wrong = look(page, demo)
        if wrong or sent is None:
            return row | {"ok": not wrong, "wrong": wrong, "sent": False}
        if not sent.reserve(demo):
            return row | {"ok": False, "wrong": "not sent: it could pass the cap", "sent": False}
        was_sent = True
        wrong, text, seconds = ask(page, demo)
        cost = re.search(r"Cost\s+\$([\d.]+)", text) if demo.stage == "pre-sales" else None
        return row | {
            "ok": not wrong,
            "wrong": wrong,
            "sent": True,
            "seconds": seconds,
            "cost_shown_usd": float(cost[1]) if cost else None,
            "page_text": KEY.sub("[key removed]", text),
        }
    except Exception as e:  # noqa: BLE001 - one broken app must not hide the others
        first = (str(e).splitlines() or [""])[0]
        return row | {"ok": False, "wrong": KEY.sub("[key removed]", f"{type(e).__name__}: {first}"), "sent": was_sent}


# ---------- the report ----------


def report(rows: list[dict], held: float, label: str) -> str:
    known = sum(r.get("cost_shown_usd") or 0 for r in rows)
    lines = [
        "# Do the live demos still answer?",
        "",
        f"**{label}** · one question per app, asked in a browser",
        "",
        "| Stage | App | Result | Seconds | Cost the app shows |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        result = ("works" if r["sent"] else "ready, nothing sent") if r["ok"] else f"**{r['wrong']}**"
        cost = r.get("cost_shown_usd")
        shown = "-" if cost is None else f"${cost:.3f}"
        lines.append(f"| {r['stage']} | {r['app']} | {result} | {r.get('seconds', '-')} | {shown} |")
    lines += [
        "",
        f"{sum(r['ok'] for r in rows)} of {len(rows)} apps "
        f"{'answered' if any(r['sent'] for r in rows) else 'are ready'}. "
        f"Set aside at most ${held:.2f} of the ${CAP_USD:.2f} cap. The apps showed ${known:.3f}. "
        "The chat apps don't show their cost: the Claude Console has it.",
        "One question shows that an app works. It says nothing about how good its answers are.",
    ]
    return "\n".join(lines) + "\n"


def show_estimate() -> None:
    for d in DEMOS:
        print(f"  {d.stage:<10}{d.app:<30}about ${d.expected_usd:.4f}, at most ${d.most_usd:.2f}  {d.ask}")
    print(f"  expected ${sum(d.expected_usd for d in DEMOS):.2f}, set aside ${sum(d.most_usd for d in DEMOS):.2f}")
    print(f"  hard cap ${CAP_USD:.2f}")


def go(browser, out: Path, dry: bool) -> int:
    folder = out / ("dry" if dry else "real")
    folder.mkdir(parents=True, exist_ok=True)
    saved = folder / "results.json"
    earlier = {} if dry or not saved.exists() else {r["app"]: r for r in json.loads(saved.read_text(encoding="utf-8"))}
    sent = Sent(folder / "sent.jsonl")
    rows = []
    for demo in DEMOS:
        row = earlier.get(demo.app)
        if not (row and row["ok"]):
            row = check(browser, demo, None if dry else sent)
        rows.append(row)
        kept = rows + [earlier[d.app] for d in DEMOS[len(rows) :] if d.app in earlier]
        saved.write_text(json.dumps(kept, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"  {demo.app}: {'ok' if row['ok'] else row['wrong']}")
    text = report(rows, sent.held(), "dry run, no question was sent" if dry else LABEL)
    (folder / "report.md").write_text(text, encoding="utf-8")
    print("\n" + text + f"\nSaved: {folder / 'report.md'}")
    return 0 if all(r["ok"] for r in rows) else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="One real question to each live demo")
    parser.add_argument("command", choices=("estimate", "dry", "run"))
    command = parser.parse_args(argv).command
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    show_estimate()
    if command == "estimate":
        return 0
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Refused: Playwright is missing (pip install -r requirements-demo-check.txt)")
        return 3
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            return go(browser, OUT, dry=command == "dry")
        finally:
            browser.close()


if __name__ == "__main__":
    sys.exit(main())
