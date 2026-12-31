#!/usr/bin/env python3
"""Score runs by state exact match and report Pass@k and Avg@k.

For each task and run, the proposed action and the reference action execute on
separate copies of the initial database. A run succeeds only if the action
executes and the entire resulting database equals the target (Appendix A.1 of
the paper). Tasks without a valid terminal action count as failures.
"""
import argparse
from copy import deepcopy
import inspect
import json
from pathlib import Path
import typing

from benchmark import DEFAULT_DATA, Benchmark, read_jsonl


def execute(code, action, database):
    """Run one action tool on a copy of the database and return the new state."""
    database = deepcopy(database)
    namespace = {name: getattr(typing, name) for name in ("Any", "Dict", "List", "Optional", "Union")}
    exec(code, namespace)  # Tool code ships with the benchmark.
    invoke = namespace[action["name"]].invoke
    database_parameter, *parameters = inspect.signature(invoke).parameters
    arguments = {k: v for k, v in action["arguments"].items() if k in parameters}
    invoke(**{database_parameter: database}, **deepcopy(arguments))
    return database


def score(bench, task, action):
    """Return (state_em, note) for one task."""
    if not action:
        return 0, "no terminal action"
    initial = bench.databases[task["domain"]]
    target = execute(bench.reference_code(task), task["gold_action"], initial)
    tool = bench.action_tools(task).get(action["name"])
    if not tool or not tool["code"]:
        return 0, "wrong tool"
    try:
        state = execute(tool["code"], action, initial)
    except Exception as error:  # Any tool error is a failed execution.
        return 0, f"execution failed: {error!r}"
    return (1, "success") if state == target else (0, "state mismatch")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path, help="Output directory of run_inference.py")
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    args = p.parse_args()
    bench = Benchmark(args.data)
    tasks = {task["task_id"]: task for task in bench.tasks}
    files = sorted(args.output.glob("run_*/proposed_actions.jsonl"))
    if not files:
        p.error(f"No run_*/proposed_actions.jsonl in {args.output}")
    outcomes = {}
    for path in files:
        rows = read_jsonl(path)
        results = []
        for row in rows:
            value, note = score(bench, tasks[row["task_id"]], row["action"])
            outcomes.setdefault(row["task_id"], []).append(value)
            results.append({"task_id": row["task_id"], "state_em": value,
                            "note": note if row["action"] else row["status"]})
        with (path.parent / "state_em.jsonl").open("w", encoding="utf-8") as f:
            f.writelines(json.dumps(result, ensure_ascii=False) + "\n" for result in results)
        print(f"{path.parent.name}: {sum(r['state_em'] for r in results)}/{len(results)}")
    k, n = len(files), len(outcomes)
    if any(len(values) != k for values in outcomes.values()):
        p.error("The runs do not cover the same tasks")
    print(f"Tasks: {n}")
    print(f"Pass@{k}: {100 * sum(map(max, outcomes.values())) / n:.2f}")
    print(f"Avg@{k}: {100 * sum(map(sum, outcomes.values())) / (k * n):.2f}")


if __name__ == "__main__":
    main()
