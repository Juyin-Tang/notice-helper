"""Measure how well the real AI model does on a small set of test messages.

The automated tests in tests/ use a fake AI, so they only check my code.
This script calls the REAL model and checks its answers against things I
know are true, for example which deadlines each message contains.

Run:  python evaluate.py
Needs LLM_API_KEY in .env. Makes about 16 API calls and takes 3-5 minutes.
Writes the results to evaluation/results.md and evaluation/answers.json.
"""

import json
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from llm import LLMError, explain_notice, is_demo_mode  # noqa: E402
from privacy import mask, restore  # noqa: E402
from samples import SAMPLES  # noqa: E402

RUNS = 2  # each message is sent twice, to see if the answers stay the same
PAUSE_SECONDS = 10  # wait between calls, so we do not hit the rate limit
RETRY_SECONDS = 30  # if a call fails, wait this long and try once more
OUTPUT_DIR = Path("evaluation")

# Each case: a message and what I know is true about it.
#   deadlines:   text that must appear in the deadline of some task
#   no_tasks:    True if the message asks the student to do nothing
#   needs_reply: True if the message expects an answer
#   finnish:     True if the message is in Finnish (then words are expected)
CASES = [
    {
        "name": "Course registration (sample 1)",
        "text": SAMPLES[0]["text"],
        "deadlines": ["13.12.2026 klo 23.59", "31.12.2026"],
        "no_tasks": False,
        "needs_reply": False,
        "finnish": True,
    },
    {
        "name": "Thesis info session (sample 2)",
        "text": SAMPLES[1]["text"],
        "deadlines": ["7.12."],
        "no_tasks": False,
        "needs_reply": False,
        "finnish": True,
    },
    {
        "name": "Campus closed (sample 3)",
        "text": SAMPLES[2]["text"],
        "deadlines": ["22.12."],
        "no_tasks": False,
        "needs_reply": False,
        "finnish": True,
    },
    {
        "name": "Meeting question from Anna",
        "text": "Hei! Tuletko torstain ryhmätapaamiseen klo 10? Vastaathan perjantaihin mennessä. T. Anna",
        "deadlines": ["perjantaihin"],
        "no_tasks": False,
        "needs_reply": True,
        "finnish": True,
    },
    {
        "name": "Library opening hours (no action)",
        "text": "Hei! Kirjasto on auki lauantaina klo 10–16.",
        "deadlines": [],
        "no_tasks": True,
        "needs_reply": False,
        "finnish": True,
    },
    {
        "name": "Assignment by e-mail, no year",
        "text": (
            "Palauta harjoitustyö sähköpostilla osoitteeseen opettaja@esimerkki.fi "
            "viimeistään 15.1. klo 12. Kysymyksiin vastaan puhelimessa 050 765 4321."
        ),
        "deadlines": ["15.1."],
        "no_tasks": False,
        "needs_reply": False,
        "finnish": True,
    },
    {
        "name": "English: report in Moodle",
        "text": "Hi! Please submit your project report in Moodle by Friday 11.12.2026 at 16:00.",
        "deadlines": ["11.12.2026"],
        "no_tasks": False,
        "needs_reply": False,
        "finnish": False,
    },
    {
        "name": "English: confirm lab session",
        "text": (
            "Hello, could you confirm by Wednesday 9.12. whether you will join "
            "the lab session on Thursday? Best regards, Laura"
        ),
        "deadlines": ["9.12."],
        "no_tasks": False,
        "needs_reply": True,
        "finnish": False,
    },
]


def explain_like_the_app(text):
    """Do the same steps as /api/explain: mask, ask the AI, restore."""
    masked_text, replacements = mask(text)
    answer = explain_notice(masked_text, "English")
    return restore(answer, replacements)


def explain_with_retry(text):
    """Free API plans allow only a few requests per minute, so retry once."""
    try:
        return explain_like_the_app(text)
    except LLMError as error:
        print(f"  ({error} Waiting {RETRY_SECONDS} s and trying again.)")
        time.sleep(RETRY_SECONDS)
        return explain_like_the_app(text)


def check_answer(case, answer):
    """Compare one answer with what I know about the message."""
    deadlines = [item["deadline"] for item in answer["action_items"] if item["deadline"]]
    words = [term["finnish"] for term in answer["key_terms"]]
    return {
        "expected_found": sum(
            1 for expected in case["deadlines"] if any(expected in d for d in deadlines)
        ),
        "deadlines": len(deadlines),
        "not_copied": [d for d in deadlines if d not in case["text"]],
        "extra_tasks": len(answer["action_items"]) if case["no_tasks"] else 0,
        "words": len(words) if case["finnish"] else 0,
        "words_in_text": sum(1 for w in words if w.lower() in case["text"].lower()) if case["finnish"] else 0,
        "words_not_in_text": [w for w in words if w.lower() not in case["text"].lower()] if case["finnish"] else [],
        "words_for_english": len(words) if not case["finnish"] else 0,
        "reply_ok": (answer["reply_draft"] is not None) == case["needs_reply"],
        "deadline_set": sorted(deadlines),
    }


def main():
    if is_demo_mode():
        print("No LLM_API_KEY found. Evaluation needs the real model.")
        return

    OUTPUT_DIR.mkdir(exist_ok=True)
    all_answers = []
    totals = {
        "expected": 0, "expected_found": 0, "deadlines": 0, "not_copied": 0,
        "extra_tasks": 0, "words": 0, "words_in_text": 0, "words_for_english": 0,
        "reply_ok": 0, "answers": 0, "stable": 0, "compared": 0, "failed": 0,
    }
    problems = []

    for case in CASES:
        print(f"\n{case['name']}")
        deadline_sets = []
        for run in range(1, RUNS + 1):
            try:
                answer = explain_with_retry(case["text"])
            except LLMError as error:
                print(f"  run {run}: failed ({error})")
                totals["failed"] += 1
                continue
            finally:
                time.sleep(PAUSE_SECONDS)

            result = check_answer(case, answer)
            all_answers.append({"case": case["name"], "run": run, "answer": answer})
            deadline_sets.append(result["deadline_set"])

            totals["answers"] += 1
            totals["expected"] += len(case["deadlines"])
            totals["expected_found"] += result["expected_found"]
            totals["deadlines"] += result["deadlines"]
            totals["not_copied"] += len(result["not_copied"])
            totals["extra_tasks"] += result["extra_tasks"]
            totals["words"] += result["words"]
            totals["words_in_text"] += result["words_in_text"]
            totals["words_for_english"] += result["words_for_english"]
            totals["reply_ok"] += result["reply_ok"]

            print(
                f"  run {run}: deadlines {result['expected_found']}/{len(case['deadlines'])} found, "
                f"words in text {result['words_in_text']}/{result['words']}, "
                f"reply {'ok' if result['reply_ok'] else 'WRONG'}"
            )
            for d in result["not_copied"]:
                problems.append(f"{case['name']}, run {run}: deadline not copied exactly: \"{d}\"")
            for w in result["words_not_in_text"]:
                problems.append(f"{case['name']}, run {run}: word not in the message: \"{w}\"")
            if result["extra_tasks"]:
                problems.append(f"{case['name']}, run {run}: {result['extra_tasks']} task(s) for a message that needs no action")
            if not result["reply_ok"]:
                problems.append(f"{case['name']}, run {run}: reply draft {'missing' if case['needs_reply'] else 'not needed'}")

        if len(deadline_sets) == RUNS:
            totals["compared"] += 1
            if all(s == deadline_sets[0] for s in deadline_sets):
                totals["stable"] += 1

    t = totals
    table = [
        "| Check | Result |",
        "| --- | --- |",
        f"| Expected deadlines found | {t['expected_found']} / {t['expected']} |",
        f"| Deadlines copied exactly from the message | {t['deadlines'] - t['not_copied']} / {t['deadlines']} |",
        f"| Tasks invented for a message that needs no action | {t['extra_tasks']} |",
        f"| Finnish words that really appear in the message | {t['words_in_text']} / {t['words']} |",
        f"| Words listed for English messages (should be 0) | {t['words_for_english']} |",
        f"| Reply draft given only when needed | {t['reply_ok']} / {t['answers']} |",
        f"| Messages with the same deadlines in every run | {t['stable']} / {t['compared']} |",
        f"| Failed calls | {t['failed']} |",
    ]
    report = [
        "# Evaluation results",
        "",
        f"{len(CASES)} messages, {RUNS} runs each, explained in English. Created by `evaluate.py`.",
        "",
        *table,
        "",
        "## Problems found",
        "",
        *([f"- {p}" for p in problems] or ["- None"]),
        "",
    ]

    (OUTPUT_DIR / "results.md").write_text("\n".join(report), encoding="utf-8")
    (OUTPUT_DIR / "answers.json").write_text(
        json.dumps(all_answers, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("\n" + "\n".join(table))
    print(f"\n{len(problems)} problem(s). Saved to {OUTPUT_DIR}/results.md and {OUTPUT_DIR}/answers.json")


if __name__ == "__main__":
    main()
