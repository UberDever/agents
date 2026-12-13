import assert from 'node:assert/strict';
import test from 'node:test';
import { asBash } from '../lib/command.mjs';

test('Bash is plain text and syntax checks never run the command', () => {
    assert.equal(asBash('```bash\nexit 42\n```'), 'exit 42');
    assert.throws(() => asBash("echo 'unfinished"));
    assert.throws(() => asBash('cat <<EOF\nmissing end'));
    assert.throws(() => asBash('Here is code\n```bash\nid\n```'));
});

test('Python is a single quoted heredoc, even with shell metacharacters', () => {
    const source = 'print("$HOME `id` $(id)")\nraise SystemExit(42)';
    const expected = "python3 <<'EOF'\n" + source + '\nEOF';
    assert.equal(asBash(source, 'python'), expected);
    assert.equal(asBash('```python\n' + source + '\n```'), expected);
    assert.equal(asBash('python3 <<PY\n' + source + '\nPY'), expected);
    assert.equal(asBash(expected, 'python3'), expected);
    assert.throws(() => asBash('print(', 'python'));
    for (const raw of ['no', 'raylib.h', '0']) assert.throws(() => asBash(raw, 'python'));
});

test('an EOF line in a Python string cannot terminate the script', () => {
    const source = 'print("""\nEOF\nEOF_\n""")';
    assert.equal(asBash(source, 'python'), "python3 <<'EOF__'\n" + source + '\nEOF__');
});
