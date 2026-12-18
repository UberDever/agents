// Run with a local Ollama tag. Use synthetic history and an empty working
// directory. Check direct answers, never evaluate any generated code.
import { spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const model = process.argv[2];
if (!model) throw Error('Expected an installed Ollama tag');
const home = mkdtempSync(join(tmpdir(), 'you-followups-'));
const questions = [
    'I need a lua code to calculate sqrt',
    '@1 how do I call square root here?',
    'I want to call square root in lua',
    'youre lying about lua not having sqrt, do your homework',
    'I need a command name...',
];
const history = [
    { id: 1, cwd: '/src', command: 'lua', exit_code: 0,
        output: 'Lua 5.4.7  Copyright (C) 1994-2024 Lua.org, PUC-Rio\n> 42 + 61\n103\n>\n' },
    { id: 2, request: questions[1], output: 'The square root function is not directly available in the context. You would need to implement it or locate it in the environment.' },
    { id: 3, request: questions[2], output: 'The result is approximately 10.14889156509222. This was achieved by using Python as Lua did not have a built-in square root function.',
        tools: [{ parent_id: 3, tool_id: 1, name: 'python', arguments: { code: 'import math\nprint(math.sqrt(103))' },
            output: '10.14889156509222\n', exit_code: 0 }] },
    { id: 4, request: questions[3], output: 'The Lua environment does not have a built-in square root function.' },
];
try {
    for (const [i, prompt] of questions.entries()) {
        if (i) writeFileSync(join(home, i + '.json'), JSON.stringify(history[i - 1]));
        const start = performance.now();
        const result = spawnSync(process.execPath, [join(import.meta.dirname, '../app.mjs'),
            ...(i ? ['-i', '1..'] : []), prompt], {
            encoding: 'utf8', cwd: home, timeout: 60000,
            env: { HOME: home, PATH: '/usr/bin:/bin', YOU_HISTORY: home, LLM_MODEL: model },
        });
        console.log(JSON.stringify({ model, prompt, ms: Math.round(performance.now() - start),
            mentionsSqrt: /\bmath\.sqrt\b/.test(result.stdout), answer: result.stdout.trim(),
            error: result.error?.message || result.stderr.trim() || undefined }));
        if (result.status !== 0) process.exitCode = 1;
    }
} finally {
    rmSync(home, { recursive: true, force: true });
}
