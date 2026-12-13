"""Scores the planner on tests/questions.json.  python evaluate.py [--llm]"""
import json
import sys
import time

from analyst.data import prepare, read_csv
from analyst.planner import MODEL, llm_plan, rule_plan


def score(planner, shop, cases):
    failures = []
    for case in cases:
        try:
            plan = planner(case["q"], shop).model_dump()
        except ValueError:
            plan = {"operation": "unsupported"}
        wrong = {k: plan.get(k) for k, v in case["expect"].items() if plan.get(k) != v}
        if wrong:
            failures.append((case["q"], wrong))
    return failures


if __name__ == "__main__":
    shop = prepare(read_csv("data/sample_sales.csv"))
    cases = json.load(open("tests/questions.json"))
    use_llm = "--llm" in sys.argv
    start = time.time()
    failures = score(llm_plan if use_llm else rule_plan, shop, cases)
    print(f"Planner: {MODEL if use_llm else 'built-in rules'}")
    print(f"Correct: {len(cases) - len(failures)}/{len(cases)}")
    print(f"Average time: {(time.time() - start) / len(cases):.2f}s")
    for question, wrong in failures:
        print(f"  MISSED: {question} -> {wrong}")
