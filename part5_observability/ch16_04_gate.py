"""Fail the build when a change makes the assistant worse."""
import argparse
import json
import sys
from pathlib import Path
from ch12_08_agentic_rag import build_graph
from ch15_01_golden import local_examples
from ch16_03_experiment import rows_of, run, summarize

FLOORS = {"no_invented_source": 1.0, "refusal": 1.0,
          "cites_source": 0.85, "states_fact": 0.85}
CEILINGS = {"errors": 0, "avg_model_calls": 6,
            "avg_tokens": 4000, "p95_seconds": 20}
ALLOWED_DROP = 0.02

def check(now, baseline=None, floors=FLOORS,
          ceilings=CEILINGS):
    """Return the reasons to stop. An empty list is a pass."""
    problems = []
    for key, floor in floors.items():
        if key not in now:
            problems.append(f"{key}: not measured")
        elif now[key] < floor:
            problems.append(f"{key}: {now[key]} below {floor}")
    for key, ceiling in ceilings.items():
        if now.get(key, 0) > ceiling:
            problems.append(f"{key}: {now[key]} over {ceiling}")
    for key in floors:
        old = (baseline or {}).get(key)
        if old is not None and key in now \
                and now[key] < old - ALLOWED_DROP:
            problems.append(f"{key}: fell {old} -> {now[key]}")
    return problems

def newly_failing(before, after):
    """Questions that passed before and fail now."""
    old = {r["question"]: r["scores"] for r in before}
    return sorted(
        (r["question"], key)
        for r in after for key, score in r["scores"].items()
        if score < old.get(r["question"], {}).get(key, 0))

def main(argv=None, graph=None):
    args = argparse.ArgumentParser()
    args.add_argument("--split", choices=["smoke", "full"])
    args.add_argument("--baseline", default="baseline.json")
    args.add_argument("--save", action="store_true")
    options = args.parse_args(argv)
    path = Path(options.baseline)
    rows = rows_of(run(graph or build_graph(),
                       data=local_examples(options.split)))
    now = summarize(rows)
    old = json.loads(path.read_text()) if path.exists() else {}
    saved = old.get(options.split or "all", {})
    problems = check(now, saved.get("summary"))
    print(json.dumps(now, indent=2))
    for question, key in newly_failing(
            saved.get("rows", []), rows):
        print("NEW FAILURE", key, "|", question)
    for problem in problems:
        print("GATE", problem)
    if options.save and not problems:
        old[options.split or "all"] = {
            "summary": now, "rows": rows}
        path.write_text(json.dumps(old, indent=2))
    return 1 if problems else 0

if __name__ == "__main__":
    sys.exit(main())
