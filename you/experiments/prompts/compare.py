"""Interleave CLI prompt profiles against the same histories using the installed Ollama preset."""
import argparse
import json
import os
from pathlib import Path
import pty
import re
import selectors
import subprocess
import sys
import tempfile
import time

import variants
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'specialists'))
import run
import fixtures


def suites():
    cases = run.probes64()
    return {
        'replay': fixtures.archive_cases(),
        'controls': fixtures.user_controls(),
        'format': fixtures.format_controls(),
        'steering': [dict(fixtures.archive_cases()[-1], id='steer', correction='I need this archive verified')],
        'history': [c for c in cases if c['id'].startswith('hist_')],
        'boundary': fixtures.boundary_cases(),
        'programs': fixtures.programs(),
        'followups': fixtures.followups(),
        'mixed': fixtures.mixed(cases),
        'lookups': [c for c in cases if c['id'].startswith('lookup_')],
    }


def select(keys):
    groups = suites()
    cases = {c['id']: c for group in groups.values() for c in group}
    out = []
    for key in keys:
        if key in groups:
            out.extend(groups[key])
        elif key in cases:
            out.append(cases[key])
        else:
            raise ValueError(f'Unknown group or case: {key}')
    if len({c['id'] for c in out}) != len(out):
        raise ValueError('Overlapping cases')
    return out


def corrected(command, work, env, correction):
    # stdin must be a terminal for the real CLI correction handler to run.
    master, slave = pty.openpty()
    try:
        with subprocess.Popen(command, cwd=work, env=env, stdin=slave, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, bufsize=0) as proc:
            prefix = bytearray()
            try:
                with selectors.DefaultSelector() as selector:
                    selector.register(proc.stderr, selectors.EVENT_READ)
                    deadline = time.monotonic() + 30
                    while b'[thinking]' not in prefix:
                        if not selector.select(deadline - time.monotonic()):
                            raise TimeoutError('No thinking stream to interrupt')
                        data = proc.stderr.read(1024)
                        if not data:
                            raise RuntimeError('No thinking stream to interrupt')
                        prefix.extend(data)
                os.write(master, (correction + '\n').encode())
                out, err = proc.communicate(timeout=240)
            finally:
                if proc.poll() is None:
                    proc.kill()
            return subprocess.CompletedProcess(command, proc.returncode, out, bytes(prefix) + err)
    finally:
        os.close(slave)
        os.close(master)


def measure(app, model, case, think):
    with tempfile.TemporaryDirectory(prefix='you-prompt-') as directory:
        root = Path(directory)
        work = root / 'project'
        work.mkdir()
        for name, contents in case.get('files', {}).items():
            file = work / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(contents)
        entries = case.get('history', [])
        for record in entries:
            (root / f"{record['id']}.json").write_text(json.dumps(record))
        current = str(max((e['id'] for e in entries), default=0) + 1)
        pending = root / (current + '.pending')
        pending.mkdir()
        (pending / 'start').touch()
        env = dict(PATH=f'{Path.home()}/.pi/agent/bin:/usr/bin:/bin', HOME=directory,
                   YOU_BENCH='1', YOU_HISTORY=directory, YOU_ACTIVE_ID=current,
                   LLM_MODEL=model, NO_COLOR='1', LANG='C.UTF-8')
        env.update(case.get('env', {}))
        if 'manual' in case:
            manual = root / 'manual'
            manual.write_text(case['manual'])
            env['YOU_CONTEXT'] = str(manual)
        args = (['--think'] if think else []) + case.get('args', [])
        start = time.monotonic()
        try:
            command = [run.NODE, app, *args, case['prompt']]
            if 'correction' in case:
                proc = corrected(command, work, env, case['correction'])
            else:
                proc = subprocess.run(command, cwd=work, env=env, stdin=subprocess.DEVNULL,
                                      capture_output=True, timeout=240 if think else 60)
            status, out, err = proc.returncode, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as exc:
            status, out, err = 'timeout', exc.stdout or b'', exc.stderr or b''
        seconds = time.monotonic() - start
        path = pending / 'assistant'
        calls = json.loads(path.read_text().replace(directory, '<home>'))['tools'] if path.exists() else []
        answer = out.decode(errors='replace').strip().replace(directory, '<home>')
        trace = err.decode(errors='replace').replace(directory, '<home>')
    # Store aggregate diagnostics, never the model's reasoning stream.
    correction = {}
    if 'correction' in case:
        correction.update(correction=case['correction'], steered='[steer]' in trace)
    return dict(case=case['id'], prompt=case['prompt'], args=args, seconds=round(seconds, 3), **correction,
                status=status, answer=answer, calls=calls, limit='[retry] Thinking limit reached' in trace,
                retries=trace.count('[retry]'), thinking='[thinking]' in trace,
                tokens=sum(map(int, re.findall(r'^\[tokens\] (\d+)', trace, re.M))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    parser.add_argument('--profiles', nargs='+', choices=variants.PROFILES + variants.EXTRA + ['live'], default=variants.PROFILES)
    parser.add_argument('--cases', nargs='+', default=['archive'], help='Case names or groups: ' + ', '.join(suites()))
    parser.add_argument('--repeat', type=int, default=1)
    parser.add_argument('--think', action='store_true')
    args = parser.parse_args()
    cases = select(args.cases)
    if not args.think and any('correction' in case for case in cases):
        parser.error('Interactive correction requires --think')
    model = run.MODELS[0]
    with tempfile.TemporaryDirectory(prefix='you-cli-') as tmp, args.log.open('x') as out:
        apps = {name: variants.create(Path(tmp), name) for name in args.profiles}
        meta = run.load(model)
        for rep in range(args.repeat):
            for i, case in enumerate(cases):
                # Rotate which profile starts each block.
                k = (rep + i) % len(args.profiles)
                for name in args.profiles[k:] + args.profiles[:k]:
                    row = dict(profile=name, trial=rep + 1, model=model, **meta,
                               **measure(apps[name], model, case, args.think))
                    print(json.dumps(row), file=out, flush=True)
                    print(row['case'], name, row['trial'], row['status'], row['seconds'],
                          'limit' if row['limit'] else '-', len(row['answer']), flush=True)


if __name__ == '__main__':
    main()
