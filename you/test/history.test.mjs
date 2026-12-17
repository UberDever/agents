import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { inline, resolveHistory, truncate } from '../lib/history.mjs';
import { chunk, formatRequest, prepareRequest } from '../lib/request.mjs';

test('middle truncation counts code points, including the marker', () => {
    const text = '🌱'.repeat(60) + '🍇'.repeat(40);
    assert.equal(truncate(text, 100), text);
    for (let limit = 1; limit < 100; limit++) {
        const cut = truncate(text, limit);
        assert.equal(Array.from(cut).length, limit);
        assert.ok(cut.isWellFormed());
        if (limit > 30) {
            const [, head, count, tail] = /^(🌱+)\n\[(\d+) characters omitted\]\n(🍇+)$/u.exec(cut);
            assert.equal(Array.from(head + tail).length + Number(count), 100);
        }
    }
});

test('balanced chunks and collision-free sentinels', () => {
    assert.equal(chunk('a{b{c}}\n(#)'), '{a{b{c}}\n(#)}');
    assert.equal(chunk('} END END1 {'), '[END2]} END END1 {END2');
    assert.equal(chunk('a{'), '[END]a{END');
});

test('compact framing keeps IDs distinct from sigils and preserves payload whitespace', () => {
    const records = [
        { id: 9, cwd: '/src', command: 'pwd', exit_code: 0, output: '' },
        { id: 10, request: 'x#y', output: '  first\n\n  second\t' },
        { parent_id: 10, tool_id: 1, name: 'python', arguments: { code: 'print(1)' }, output: '1\n', exit_code: 0 },
    ];
    assert.equal(formatRequest('why?', records, '[a]').split('inside it.\n')[1],
        '(context(manual{[a]})(entry 9 (cwd /src)(cmd pwd)(status 0)(out{}))' +
        '(entry 10(request{x#y})(answer{  first\n\n  second\t}))' +
        '(tool 10.1(name python)(code{print(1)})(status 0)(out{1\n})))\n(request {why?})');
});

test('punctuation, literal escapes, emails and invalid inline references', () => {
    assert.deepEqual(inline('(@4.2), @6! @8? @10.2. foo@5.com \\@17'), ['4.2', '6', '8', '10.2']);
    for (const bad of ['@0', '@6..', '@3.2.4', '@1.0', '@2a']) assert.throws(() => inline(bad));
});

test('expired, missing, malformed, huge and in-flight IDs fail before inference', async t => {
    const dir = mkdtempSync(join(tmpdir(), 'you-resolve-'));
    t.after(() => rmSync(dir, { recursive: true, force: true }));
    t.mock.property(process, 'env', { ...process.env, YOU_HISTORY: dir });
    for (const id of [3, 4, 5]) writeFileSync(join(dir, id + '.json'), JSON.stringify({ id }));
    mkdirSync(join(dir, '6.pending'));
    for (const bad of ['2..', '2', '3..6', '6', '3.2', '3-4', '4..3', '4...5', '4..999999999999999999'])
        await assert.rejects(prepareRequest('test', [bad]));
    assert.deepEqual(resolveHistory(['5', '3..4', '4..']), [{ id: 3 }, { id: 4 }, { id: 5 }]);
});

test('only inference ranges expand tools, once per call, without hiding invalid references', async t => {
    const dir = mkdtempSync(join(tmpdir(), 'you-range-'));
    t.after(() => rmSync(dir, { recursive: true, force: true }));
    t.mock.property(process, 'env', { ...process.env, YOU_HISTORY: dir, YOU_CONTEXT_LIMIT: '0' });
    const entry = { id: 2, request: 'check @1', output: 'yes' };
    const tool = { parent_id: 2, tool_id: 1, name: 'python', arguments: { code: 'print("}")' }, output: '}\n', exit_code: 0 };
    writeFileSync(join(dir, '2.json'), JSON.stringify({ ...entry, tools: [tool] }));
    assert.deepEqual(resolveHistory(['2..']), [entry]);
    assert.deepEqual(resolveHistory(['2'], { rangeTools: true }), [entry]);
    const request = await prepareRequest('why @2.1?', ['2..', '2..2']);
    assert.equal(request.match(/\(tool 2\.1\(/g).length, 1);
    assert.ok(request.includes('(code[END]print("}")END)'));
    await assert.rejects(prepareRequest('why @2.2?', ['2..']), /Missing tool/);
});
