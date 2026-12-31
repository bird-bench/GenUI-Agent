#!/usr/bin/env python3
"""Run the inference preview on caller-supplied tasks and databases.

Stops at the proposed terminal action. Task-specific mutation and benchmark
state-exact-match evaluation are not part of this preview.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def read_rows(path):
    with path.open(encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    if not rows or not all(isinstance(row, dict) for row in rows):
        raise ValueError(f"Expected nonempty JSONL objects: {path}")
    return rows


def validate_input(tasks, databases):
    domains = {row.get("domain") for row in databases}
    if None in domains or len(domains) != len(databases):
        raise ValueError('Supply exactly one database object per named domain')
    for i, row in enumerate(tasks):
        for key in ("domain", "user_id", "user_task", "user_data", "query_tool",
                    "action_tool_candidates", "original_action_tool_calling"):
            if key not in row:
                raise ValueError(f"Task {i}: missing {key}")
        if row["domain"] not in domains:
            raise ValueError(f"Task {i}: domain absent from supplied databases")
        if not isinstance(row['query_tool'], list) or not all(
            isinstance(t, dict) and all(k in t for k in ('name', 'tool_schema', 'tool_string'))
            for t in row['query_tool']
        ):
            raise ValueError(f"Task {i}: invalid query_tool definitions")
        if not isinstance(row['original_action_tool_calling'], dict) or not row['original_action_tool_calling'].get('tool_calling'):
            raise ValueError(f"Task {i}: user simulation requires a private reference tool_calling")
        if not isinstance(row['action_tool_candidates'], list) or not all(isinstance(t, dict) for t in row['action_tool_candidates']):
            raise ValueError(f'Task {i}: invalid action_tool_candidates')
        if row.get('agent_history') or row.get('terminate_flag'):
            raise ValueError(f"Task {i}: supply a fresh task without a previous trajectory")


def run_stage(script, **kwargs):
    cmd = [sys.executable, str(ROOT / script)]
    for key, value in kwargs.items():
        cmd.extend([f"--{key}", str(value)])
    subprocess.run(cmd, check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--tasks', type=Path, required=True)
    p.add_argument('--databases', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True, help='New or empty directory')
    p.add_argument('--tool-model', default=os.environ.get('TOOL_MODEL'))
    p.add_argument('--code-model', default=os.environ.get('CODE_MODEL'))
    p.add_argument('--user-model', default=os.environ.get('USER_MODEL'))
    p.add_argument('--threads', type=int, default=1)
    p.add_argument('--check-inputs', action='store_true', help='Validate inputs without model or browser calls')
    args = p.parse_args()
    try:
        tasks = read_rows(args.tasks)
        validate_input(tasks, read_rows(args.databases))
        if args.threads < 1:
            raise ValueError('--threads must be positive')
        if args.check_inputs:
            print(f'Validated {len(tasks)} task(s); no model or browser calls made.')
            return
        for role in ('tool', 'code', 'user'):
            if not getattr(args, f'{role}_model'):
                raise ValueError(f'Set --{role}-model or {role.upper()}_MODEL')
            for suffix in ('BASE_URL', 'API_KEY'):
                if not (os.environ.get(f'{role.upper()}_{suffix}') or os.environ.get(f'OPENAI_{suffix}')):
                    raise ValueError(f'Set {role.upper()}_{suffix} or OPENAI_{suffix}')
        if args.output.exists() and any(args.output.iterdir()):
            raise ValueError('Output directory must be empty; use a new directory per run')
    except (OSError, ValueError) as e:
        p.error(str(e))
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    db = args.databases.resolve()
    current = args.tasks.resolve()

    def check_rows(path):
        rows = read_rows(path)
        if len(rows) != len(tasks):
            raise RuntimeError(f'Row count changed at {path}; inspect stage logs')
        return rows

    def agent_stage(script, name, model, **extra):
        nonlocal current
        dest = out / f'{name}.jsonl'
        run_stage(script, model=model, prompt_path=current, result_path=dest,
                  num_threads=args.threads, max_retries=2, **extra)
        rows = check_rows(dest)
        if any(r.get('processing_status') != 'success' for r in rows):
            raise RuntimeError(f'Generation failed; inspect {dest}')
        current = dest

    def observe(name):
        nonlocal current
        dest = out / f'{name}.jsonl'
        run_stage('src/agent/api/observation.py', input_path=current, result_path=dest,
                  domain_database=db, num_threads=args.threads)
        check_rows(dest)
        current = dest

    for turn in range(1, 6):
        agent_stage('src/agent/api/thought_action.py', f'pre_{turn}', args.tool_model,
                    domain_db_path=db)
        observe(f'pre_{turn}_observed')
    agent_stage('src/agent/api/reflection_ui.py', 'reflection', args.code_model)
    agent_stage('src/show_ui/api/tsx_gen.py', 'tsx', args.code_model)
    dest = out / 'render.jsonl'
    run_stage('src/show_ui/tsx_render.py', input=current, **{
        'output-dir': out / 'render', 'output-file': dest, 'threads': args.threads})
    rows = check_rows(dest)
    if any(r.get('processing_status') != 'success' for r in rows):
        raise RuntimeError(f'Rendering failed; inspect {dest}')
    current = dest
    agent_stage('src/show_ui/api/playwright_gen_local.py', 'user_script', args.user_model)
    dest = out / 'interaction.jsonl'
    run_stage('src/show_ui/user_sim_exec_static.py', input=current, **{
        'output-dir': out / 'interaction', 'output-file': dest, 'threads': args.threads})
    rows = check_rows(dest)
    if any(not r.get('interaction_json') for r in rows):
        raise RuntimeError(f'No valid submitted user input; inspect {dest}')
    current = out / 'post_input.jsonl'
    run_stage('src/agent/api/post_agent_preprocess.py', input=dest, output=current)
    check_rows(current)
    # Five read-only turns followed by one terminal proposal, or stop earlier.
    for turn in range(1, 7):
        agent_stage('src/agent/api/thought_action_post.py', f'post_{turn}', args.tool_model,
                    domain_db_path=db, max_turns=6, current_turn=turn)
        if turn < 6:
            observe(f'post_{turn}_observed')
        if all(r.get('terminate_flag') == 1 for r in check_rows(current)):
            break
    with (out / 'proposed_actions.jsonl').open('w', encoding='utf-8') as f:
        for row in check_rows(current):
            final = row.get('agent_history', [{}])[-1]
            action = None
            status = 'missing_terminal_action'
            if row.get('terminate_flag') == 1:
                try:
                    action = json.loads(final.get('action', ''))
                    function = action['function']
                    names = {t.get('function', t).get('name') for t in row['action_tool_candidates']}
                    if function.get('name') not in names or not isinstance(function.get('arguments'), dict):
                        raise ValueError('Invalid terminal tool call')
                    status = 'proposed'
                except (ValueError, KeyError, TypeError, AttributeError):
                    status = 'invalid_terminal_action'
                    action = None
            result = {'domain': row['domain'], 'user_id': row['user_id'],
                      'status': status, 'action': action}
            f.write(json.dumps(result, ensure_ascii=False) + '\n')
    print(f'Preview finished: {out / "proposed_actions.jsonl"}. Actions have not been executed or scored.')


if __name__ == '__main__':
    main()
