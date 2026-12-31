#!/usr/bin/env python3
"""Run GenUI-Harness on UI-Tau Bench with the paper's evaluation settings.

Each task runs three times by default. A run ends with the proposed terminal
action of each task; evaluate.py executes and scores it.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from benchmark import DEFAULT_DATA, Benchmark, read_jsonl
import config

ROOT = Path(__file__).resolve().parent


def run_stage(script, **kwargs):
    cmd = [sys.executable, str(ROOT / script)]
    for key, value in kwargs.items():
        cmd.extend([f"--{key}", str(value)])
    subprocess.run(cmd, check=True)


INPUT, OUTPUT = object(), object()


def parse_action(text, candidates):
    """Return the terminal action as {name, arguments}.

    The prompt asks for name and arguments at the top level; models that keep the
    query-tool format nest them under "function". Both are accepted.
    """
    action = json.loads(text)
    if isinstance(action, dict) and isinstance(action.get('function'), dict):
        action = action['function']
    names = {tool.get('function', tool).get('name') for tool in candidates}
    if not isinstance(action, dict) or action.get('name') not in names:
        raise ValueError('Terminal action is not one of the task\'s action tools')
    if not isinstance(action.get('arguments'), dict):
        raise ValueError('Terminal action has no arguments object')
    return {'name': action['name'], 'arguments': action['arguments']}


class Run:
    """One complete run. A task that fails a stage stops there and is recorded."""

    def __init__(self, bench, out, args):
        self.db, self.out, self.args = bench.database_path, out, args
        self.tasks = [bench.stage_row(i) for i in range(len(bench.tasks))]
        self.failed = {}
        out.mkdir(parents=True)
        self.save('input', self.tasks)

    def save(self, name, rows):
        self.rows, self.current = rows, self.out / f'{name}.jsonl'
        with self.current.open('w', encoding='utf-8') as f:
            f.writelines(json.dumps(row, ensure_ascii=False) + '\n' for row in rows)

    def stage(self, name, script, ok=lambda row: row.get('processing_status') == 'success', **kwargs):
        """Run one stage on the remaining tasks and keep those that succeed."""
        if not self.rows:
            return
        dest = self.out / f'{name}.jsonl'
        run_stage(script, **{k: dest if v is OUTPUT else self.current if v is INPUT else v
                             for k, v in kwargs.items()})
        rows = sorted(read_jsonl(dest), key=lambda row: row['task_index'])
        if [r['task_index'] for r in rows] != [r['task_index'] for r in self.rows]:
            raise RuntimeError(f'Task set changed at {dest}; inspect the stage log')
        kept = [row for row in rows if ok(row)]
        self.failed.update({row['task_index']: name for row in rows if not ok(row)})
        if len(kept) == len(rows):
            self.rows, self.current = rows, dest
        else:
            print(f'{name}: {len(rows) - len(kept)} task(s) failed, {len(kept)} remaining')
            self.save(f'{name}_kept', kept)

    def model_stage(self, name, script, model, **extra):
        self.stage(name, script, model=model, prompt_path=INPUT, result_path=OUTPUT,
                   num_threads=self.args.threads, max_retries=config.REQUEST_ATTEMPTS - 1, **extra)

    def observe(self, name):
        self.stage(name, 'src/agent/api/observation.py', input_path=INPUT, result_path=OUTPUT,
                   domain_database=self.db, num_threads=self.args.threads)

    def browser_stage(self, name, script, **kwargs):
        self.stage(name, script, input=INPUT, **{
            'output-dir': self.out / name, 'output-file': OUTPUT,
            'threads': self.args.threads, 'timeout': config.BROWSER_TIMEOUT_S}, **kwargs)

    def execute(self):
        args = self.args
        for turn in range(1, config.MAX_QUERY_TURNS + 1):
            self.model_stage(f'pre_{turn}', 'src/agent/api/thought_action.py', args.tool_model,
                             domain_db_path=self.db)
            self.observe(f'pre_{turn}_observed')
        self.model_stage('reflection', 'src/agent/api/reflection_ui.py', args.code_model)
        self.model_stage('tsx', 'src/show_ui/api/tsx_gen.py', args.code_model)
        self.browser_stage('render', 'src/show_ui/tsx_render.py')
        self.model_stage('user_script', 'src/show_ui/api/playwright_gen_local.py', args.user_model)
        self.browser_stage('interaction', 'src/show_ui/user_sim_exec_static.py',
                           ok=lambda row: bool(row.get('interaction_json')))
        self.stage('post_input', 'src/agent/api/post_agent_preprocess.py', input=INPUT, output=OUTPUT)
        # Up to five query turns, then the terminal action.
        last = config.MAX_QUERY_TURNS + 1
        for turn in range(1, last + 1):
            self.model_stage(f'post_{turn}', 'src/agent/api/thought_action_post.py', args.tool_model,
                             domain_db_path=self.db, max_turns=last, current_turn=turn)
            if all(row.get('terminate_flag') == 1 for row in self.rows):
                break
            if turn < last:
                self.observe(f'post_{turn}_observed')
        self.write_actions()

    def write_actions(self):
        final = {row['task_index']: row for row in self.rows}
        path = self.out / 'proposed_actions.jsonl'
        proposed = 0
        with path.open('w', encoding='utf-8') as f:
            for i, task in enumerate(self.tasks):
                action, status = None, f'failed_at_{self.failed.get(i)}'
                if i in final:
                    status = 'missing_terminal_action'
                    if final[i].get('terminate_flag') == 1:
                        try:
                            action = parse_action(final[i]['agent_history'][-1]['action'],
                                                  task['action_tool_candidates'])
                            status = 'proposed'
                            proposed += 1
                        except (ValueError, TypeError, AttributeError):
                            status = 'invalid_terminal_action'
                f.write(json.dumps({'task_id': task['task_id'], 'status': status, 'action': action},
                                   ensure_ascii=False) + '\n')
        print(f'{path}: {proposed} of {len(self.tasks)} task(s) reached a terminal action')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, default=DEFAULT_DATA, help='Directory with tasks, tools, and databases')
    p.add_argument('--limit', type=int, help='Run only the first N tasks')
    p.add_argument('--output', type=Path, required=True, help='New or empty directory')
    p.add_argument('--tool-model', default=os.environ.get('TOOL_MODEL'))
    p.add_argument('--code-model', default=os.environ.get('CODE_MODEL'))
    p.add_argument('--user-model', default=os.environ.get('USER_MODEL', config.USER_MODEL))
    p.add_argument('--runs', type=int, default=config.RUNS, help='Complete runs per task (paper: 3)')
    p.add_argument('--threads', type=int, default=1)
    p.add_argument('--check-inputs', action='store_true', help='Load the data without model or browser calls')
    args = p.parse_args()
    try:
        bench = Benchmark(args.data, args.limit)
        if args.threads < 1 or args.runs < 1:
            raise ValueError('--threads and --runs must be positive')
        if args.check_inputs:
            print(f'Loaded {len(bench.tasks)} task(s); no model or browser calls made.')
            return
        for role in ('tool', 'code', 'user'):
            if not getattr(args, f'{role}_model'):
                raise ValueError(f'Set --{role}-model or {role.upper()}_MODEL')
            for suffix in ('BASE_URL', 'API_KEY'):
                if not (os.environ.get(f'{role.upper()}_{suffix}') or os.environ.get(f'OPENAI_{suffix}')):
                    raise ValueError(f'Set {role.upper()}_{suffix} or OPENAI_{suffix}')
        if args.output.exists() and any(args.output.iterdir()):
            raise ValueError('Output directory must be empty; use a new one for each experiment')
    except (OSError, KeyError, ValueError) as e:
        p.error(repr(e))
    for k in range(1, args.runs + 1):
        Run(bench, args.output.resolve() / f'run_{k}', args).execute()


if __name__ == '__main__':
    main()
