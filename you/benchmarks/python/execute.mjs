import { readFileSync } from 'node:fs';
import { runPython } from '../../lib/sandbox.mjs';

// The benchmark executes only the Python body. Never pass model output to a shell.
const script = readFileSync(0, 'utf8');
const block = /^python3 <<'(EOF_*)'\n([\s\S]+)\n\1\n?$/.exec(script);
if (!block || block[2].split('\n').includes(block[1])) throw Error('Expected a single Python heredoc');
// Bubblewrap clears the environment. Restore just the synthetic test variable.
const init = `import os\nos.environ["YOU_BENCH_SOCKET"] = ${JSON.stringify(process.env.YOU_BENCH_SOCKET)}\n`;
const result = await runPython(init + block[2], undefined, process.cwd());
if (result.stderr.startsWith('bwrap:')) throw Error(result.stderr);
console.log(JSON.stringify({
    status: result.reason ?? result.signal ?? result.exit_code,
    answer: result.stdout, error: result.stderr.trim().split('\n').at(-1) || null,
}));
