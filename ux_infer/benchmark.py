"""Load UI-Tau Bench data and build the inputs of the inference stages.

A data directory holds three files:
  tasks.jsonl      requests, tool ids, and the private reference action
  tools.jsonl      tool schemas, with Python code where the tool can be executed
  databases.jsonl  one database per domain, including its users
"""
import json
from pathlib import Path

DEFAULT_DATA = Path(__file__).resolve().parent.parent / "data" / "lite100"


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


class Benchmark:
    def __init__(self, data_dir=DEFAULT_DATA, limit=None):
        data_dir = Path(data_dir).resolve()
        self.database_path = data_dir / "databases.jsonl"
        if not self.database_path.is_file():
            raise SystemExit(f"No UI-Tau Bench data in {data_dir}. Pass its directory with --data.")
        self.databases = {db["domain"]: db for db in read_jsonl(self.database_path)}
        self.tools = {tool["id"]: tool for tool in read_jsonl(data_dir / "tools.jsonl")}
        self.tasks = read_jsonl(data_dir / "tasks.jsonl")[:limit]
        if not self.tasks:
            raise ValueError(f"No tasks in {data_dir}")
        self.users = {(domain, user["id"]): user
                      for domain, db in self.databases.items() for user in db["users"]}
        for task in self.tasks:
            self.reference_code(task)  # Fail early if a task cannot be scored.

    def action_tools(self, task):
        return {self.tools[i]["name"]: self.tools[i] for i in task["action_tools"]}

    def reference_code(self, task):
        name = task["gold_action"]["name"]
        code = self.action_tools(task)[name]["code"]
        if not code:
            raise ValueError(f"{task['task_id']}: the reference action {name} has no code")
        return code

    def stage_row(self, index):
        """One task in the format the inference stages read."""
        task = self.tasks[index]
        gold = task["gold_action"]
        return {
            "task_index": index,
            "task_id": task["task_id"],
            "domain": task["domain"],
            "user_id": task["user_id"],
            "user_task": task["user_task"],
            "user_data": self.users[task["domain"], task["user_id"]],
            "query_tool": [{"name": self.tools[i]["name"], "tool_schema": self.tools[i]["schema"],
                            "tool_string": self.tools[i]["code"]} for i in task["query_tools"]],
            # Schemas only: these go into the prompts of the evaluated model.
            "action_tool_candidates": [self.tools[i]["schema"] for i in task["action_tools"]],
            # Read only by the user simulator.
            "original_action_tool_calling": {"tool_calling": {
                "type": "function", "function": {"name": gold["name"], "arguments": gold["arguments"]}}},
        }
