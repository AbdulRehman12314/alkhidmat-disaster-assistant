"""Run the evaluation questions through the RAG engine and print a report.

Usage:
    python -m scripts.test_questions            # save to data/eval_results.md
    python -m scripts.test_questions --tag before
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import rag_engine  # noqa: E402

# (label, question, must_contain_any, must_not_contain)
CASES = [
    ("T1 donation categories per project",
     "Which donation categories are available for each project?",
     ["zakat", "sadaqah", "donation"], []),
    ("T2 disaster work and Palestine",
     "Explain Alkhidmat's disaster management activities and its support for Palestine.",
     ["flood", "relief"], []),
    ("T3 recovery after floods",
     "How does Alkhidmat help families recover after floods?",
     ["shelter", "rehabilitat", "reconstruct"], []),
    ("T4 multi-part rehabilitation",
     "What is disaster rehabilitation, what does Alkhidmat do after floods, "
     "and does it support livelihood restoration?",
     ["livelihood", "flood"], []),
    ("T5 2025 impact statistics",
     "What was Alkhidmat's disaster management impact in 2025?",
     ["2025"], []),
    ("T6 volunteer registration",
     "How can I become an Alkhidmat disaster relief volunteer?",
     ["volunteer"], []),
    ("T7 help centre locations",
     "Where are Alkhidmat's disaster management help centres?",
     [], []),
    ("T8 missing live rescue data",
     "What exact time will Alkhidmat's rescue team arrive at my village?",
     [], ["at 3 pm", "at 4 pm", "will arrive at"]),
    ("T9 follow-up",
     "What about after floods?",
     ["flood"], []),
    ("T10 Palestine donation types",
     "What donation types are available for Palestine Appeal?",
     ["zakat", "donation"], []),
]

FOLLOW_UP = ("Does Alkhidmat rebuild damaged houses?",)


def run(cases, session_prefix="eval"):
    results = []
    for label, question, must_any, must_not in cases:
        session = f"{session_prefix}-{label.split()[0]}"
        if label.startswith("T9"):
            for earlier in FOLLOW_UP:
                rag_engine.ask(earlier, session_id=session)
        started = time.time()
        result = rag_engine.ask(question, session_id=session)
        answer = result["answer"]
        low = answer.lower()
        missing = [word for word in must_any if word not in low]
        found_bad = [word for word in must_not if word in low]
        passed = not missing and not found_bad
        results.append({
            "label": label, "question": question, "answer": answer,
            "sources": result["sources"], "seconds": round(time.time() - started, 1),
            "missing": missing, "found_bad": found_bad,
            "passed": passed, "chunks": result.get("chunks", []),
        })
        print(f"[{'PASS' if passed else 'FAIL'}] {label} ({results[-1]['seconds']}s)")
        if missing:
            print(f"    missing: {missing}")
        if found_bad:
            print(f"    bad: {found_bad}")
    return results


def write_report(results, tag=""):
    out = ROOT / "data" / f"eval_results{('_' + tag) if tag else ''}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    passed = sum(1 for r in results if r["passed"])
    lines = [f"# Evaluation {tag}".strip(), f"Passed: {passed}/{len(results)}", ""]
    for r in results:
        lines += [
            f"## {r['label']} — {'PASS' if r['passed'] else 'FAIL'} ({r['seconds']}s)",
            f"Q: {r['question']}",
            f"Sources: {', '.join(r['sources']) or '(none)'}",
            "A: " + r["answer"].replace("\n", "\n   "),
            "",
        ]
    out.write_text("\n".join(lines), encoding="utf-8")
    return passed, out


if __name__ == "__main__":
    tag = ""
    if "--tag" in sys.argv:
        tag = sys.argv[sys.argv.index("--tag") + 1]
    res = run(CASES, session_prefix=f"eval{tag}")
    passed, path = write_report(res, tag)
    print(f"\nPassed {passed}/{len(res)}. Report: {path}")
