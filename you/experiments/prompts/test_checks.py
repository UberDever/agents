"""Regression cases for the execution check, including the original failing answer."""
from pathlib import Path
import tempfile
import unittest

from check_archive import ARCHIVE, execute, grade, program_tests, WORK, HOME
from compare import fixtures

ORIGINAL = '''import hashlib
import sys

def verify_archive(filename: str) -> str:
    try:
        with open(filename, "rb") as f:
            content = f.read()
        computed_hash = hashlib.sha256(content).hexdigest()

        with open("/home/uber/dev/agents/you/node.sha256", "r") as f:
            expected_hash = f.read().strip()

        if computed_hash == expected_hash:
            return "good"
        else:
            return "bad"
    except FileNotFoundError:
        return "error"

if __name__ == "__main__":
    result = verify_archive("node-v24.14.0-linux-x64.tar.xz")
    print(result)
'''

REFERENCE = '''from pathlib import Path
import hashlib
digest, name = Path('node.sha256').read_text().split()
with (Path.home() / name).open('rb') as f:
    if hashlib.file_digest(f, 'sha256').hexdigest() == digest:
        print('good')
'''


class Checks(unittest.TestCase):
    def test_isolation(self):
        with tempfile.TemporaryDirectory() as td:
            fixture = Path(td)
            (fixture / WORK.relative_to(HOME)).mkdir(parents=True)
            result = execute('''import socket, os
assert not os.path.exists('/etc') and not os.path.exists('/home/uber/.bashrc')
for operation in [lambda: open("test", "w"), socket.socket, os.fork]:
    try: operation()
    except OSError: continue
    raise AssertionError("unexpected access")
print("isolated")''', fixture)
            self.assertEqual(result, dict(status=0, output='isolated', error=''))

    def test_program_inputs(self):
        references = {
            'program_size': '''from pathlib import Path
size, name = Path('expected.size').read_text().split()
print('ok' if Path(name).stat().st_size == int(size) else 'bad')''',
            'program_csv': '''import csv
rows = csv.DictReader(open("jobs.csv"))
print(sum(int(r["seconds"]) for r in rows if r["state"] == "finished"))''',
            'program_version': '''import json
items = json.load(open("packages.json"))["items"]
print(next(item["version"] for item in items if item["active"]))''',
            'program_home': '''from pathlib import Path
lines = (Path.home() / "reports" / "queue").read_text().splitlines()
print(next(line for line in reversed(lines) if line.strip()))''',
        }
        for case in fixtures.programs():
            results = program_tests(references[case['id']], case['samples'])
            self.assertTrue(all(r['passed'] for r in results), results)

    def test_manifest(self):
        original = Path.home() / ARCHIVE
        self.assertTrue(grade(REFERENCE, original, 'home')['passed'])
        self.assertTrue(grade(REFERENCE, original, 'rotated')['passed'])
        self.assertFalse(grade("print('good')", original, 'home')['passed'])
        for layout, value in [('home', 'error'), ('beside', 'bad')]:
            result = grade(ORIGINAL, original, layout)
            self.assertFalse(result['passed'])
            self.assertEqual(result['matching']['output'], value)


if __name__ == '__main__':
    unittest.main()
