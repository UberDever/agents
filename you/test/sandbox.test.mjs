import assert from 'node:assert/strict';
import test from 'node:test';
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { runPython } from '../lib/sandbox.mjs';

test('isolated Python without a workspace', async () => {
    const result = await runPython(`
import os, socket
assert not os.path.exists('/etc')
assert not os.path.exists('/workspace')
assert os.path.isdir(os.environ['HOME']) and 'PATH' not in os.environ
for operation in [lambda: open('/host-test','w'), socket.socket, os.fork]:
    try:
        operation()
    except OSError:
        continue
    raise AssertionError('unexpected access')
open('scratch', 'w').write('temporary')
print(sum(chr(i) not in '()[]{}#' for i in range(ord('!'), ord('~')+1)))
`);
    assert.equal(result.exit_code, 0, result.stderr);
    assert.equal(result.stdout, '87\n');
    assert.equal((await runPython("import os; print(os.path.exists('/tmp/scratch'))")).stdout, 'False\n');
});

test('memory and combined output caps', async () => {
    assert.match((await runPython('x = bytearray(300 << 20)')).stderr, /MemoryError/);
    const r = await runPython("import sys; print('a'*10000); print('b'*10000,file=sys.stderr)");
    assert.equal(r.reason, 'output limit');
    assert.equal(r.stdout.length + r.stderr.length, 16384);
});

test('steering cancellation, CPU and wall limits', async () => {
    const sleep = 'import time; time.sleep(60)';
    assert.equal((await runPython(sleep, AbortSignal.timeout(200))).reason, 'cancelled');
    const busy = await runPython('while True: pass');
    assert.ok(busy.exit_code !== 0 && !busy.reason && !busy.stderr, JSON.stringify(busy));
    assert.equal((await runPython(sleep)).reason, 'timeout');
});

test('workspace and hidden home files are read-only', async t => {
    const home = await mkdtemp('/tmp/you-home-');
    const previous = process.env.HOME;
    t.after(async () => {
        if (previous === undefined) delete process.env.HOME;
        else process.env.HOME = previous;
        await rm(home, { recursive: true });
    });
    process.env.HOME = home;
    await mkdir(home + '/.config');
    await writeFile(home + '/.config/example', 'setting');
    const result = await runPython(`
from pathlib import Path
assert Path.cwd() == Path('/workspace')
assert Path('app.mjs').is_file()
assert Path('/workspace/app.mjs').is_file()
assert not Path('/workspace/../agents').exists()
config = Path('~/.config/example').expanduser()
assert config.read_text() == 'setting'
for path in [config, Path('app.mjs')]:
    try:
        path.open('r+')
    except OSError:
        continue
    raise AssertionError(f'writable: {path}')
print('read-only')
`, undefined, process.cwd());
    assert.equal(result.exit_code, 0, result.stderr);
    assert.equal(result.stdout, 'read-only\n');
});
