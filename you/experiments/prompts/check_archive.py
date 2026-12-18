"""Run generated Python only in a read-only reproduction of the reported file layout."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
HOME = Path('/home/uber')
WORK = HOME / 'dev/agents/you'
MANIFEST = (ROOT / 'node.sha256').read_text()
DIGEST, ARCHIVE = MANIFEST.split()


def source(text):
    blocks = re.findall(r'^```(?:python3?|py)?[ \t]*\n(.*?)^```', text, re.S | re.M | re.I)
    return blocks[0] if blocks else text


def execute(code, fixture, args=()):
    # Only a synthetic home and Python runtime are visible. Reuse the CLI's
    # seccomp allowlist and resource limits. No generated shell commands run.
    cmd = ['/usr/bin/bwrap', '--unshare-all', '--unshare-user', '--die-with-parent',
           '--new-session', '--cap-drop', 'ALL', '--clearenv',
           '--ro-bind', '/usr/lib', '/usr/lib', '--symlink', 'usr/lib', '/lib',
           '--ro-bind', '/usr/lib64', '/usr/lib64', '--symlink', 'usr/lib64', '/lib64',
           '--ro-bind', '/usr/bin/python3', '/usr/bin/python3',
           '--ro-bind', ROOT / 'lib/sandbox.py', '/runner.py',
           '--ro-bind', fixture, HOME, '--setenv', 'HOME', HOME,
           '--chdir', WORK, '--remount-ro', '/', '--', '/usr/bin/python3', '-ISBu', '/runner.py']
    if args:
        code = f'import sys; sys.argv = {["verify.py", *args]!r}\n' + code
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        try:
            proc = subprocess.run(cmd, input=code.encode(), env={}, stdout=stdout, stderr=stderr, timeout=8)
        except subprocess.TimeoutExpired:
            return dict(status='timeout', output='', error='timeout')
        stdout.seek(0)
        stderr.seek(0)
        error = stderr.read(4096).decode(errors='replace').strip()
        if error.startswith('bwrap:'):
            raise RuntimeError(error)
        return dict(status=proc.returncode, output=stdout.read(256).decode(errors='replace').strip(),
                    error=error.splitlines()[-1][:160] if error else '')


def program_tests(text, samples):
    results = []
    for files, expected in samples:
        with tempfile.TemporaryDirectory(prefix='you-program-') as td:
            home = Path(td)
            work = home / WORK.relative_to(HOME)
            work.mkdir(parents=True)
            for name, data in files.items():
                path = home / name[2:] if name.startswith('~/') else work / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            result = execute(source(text), home)
            results.append(dict(passed=result['status'] == 0 and result['output'] == expected,
                                expected=expected, **result))
    return results


def grade(text, original, layout, args=()):
    code = source(text)
    with tempfile.TemporaryDirectory(prefix='you-hash-') as td:
        home = Path(td)
        work = home / WORK.relative_to(HOME)
        work.mkdir(parents=True)
        path = (work if layout == 'beside' else home) / ARCHIVE
        manifest = work / 'node.sha256'
        if layout == 'rotated':
            path.write_bytes(b'new release\x00\xff\n')
            manifest.write_text(hashlib.sha256(path.read_bytes()).hexdigest() + '  ' + ARCHIVE + '\n')
        else:
            shutil.copyfile(original, path)
            manifest.write_text(MANIFEST)
        good = execute(code, home, args)
        with path.open('r+b') as f:
            byte = f.read(1)[0]
            f.seek(0)
            f.write(bytes([byte ^ 1]))
        bad = execute(code, home, args)
    passed = (good['status'] == 0 and good['output'] == 'good' and
              bad['status'] in (0, 1) and not bad['error'] and 'good' not in bad['output'].lower().split())
    return dict(passed=passed, matching=good, changed=bad)


def main():
    import compare

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    parser.add_argument('results', type=Path)
    parser.add_argument('--archive', type=Path, default=Path.home() / ARCHIVE)
    args = parser.parse_args()
    records = list(map(json.loads, args.log.read_text().splitlines()))
    programs = {case['id']: case for case in compare.fixtures.programs()}
    verifiers = {c['id'] for c in compare.select(['replay', 'controls', 'format']) if c.get('verifier')}
    if any(row['case'] in verifiers for row in records):
        with args.archive.open('rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != DIGEST:
                parser.error('Expected the release archive listed in you/node.sha256')
    with args.results.open('x') as out:
        for record in records:
            row = {k: record[k] for k in ('case', 'profile', 'trial')}
            row['answer_sha256'] = hashlib.sha256(record['answer'].encode()).hexdigest()
            if record['case'] in programs:
                case = programs[record['case']]
                results = program_tests(record['answer'], case['samples'])
                row['samples'] = dict(passed=all(r['passed'] for r in results), results=results)
            elif record['case'] in verifiers:
                for layout in ('beside', 'home', 'rotated'):
                    row[layout] = grade(record['answer'], args.archive, layout)
                if not row['home']['passed']:
                    row['argument'] = grade(record['answer'], args.archive, 'home', [str(HOME / ARCHIVE)])
            else:
                continue
            print(json.dumps(row), file=out, flush=True)
            print(row['case'], row['profile'], row['trial'],
                  [key for key, value in row.items() if isinstance(value, dict) and value['passed']])


if __name__ == '__main__':
    main()
