"""Offline checks for what the real CLI sends to Ollama, including a live correction."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import compare

MOCK = r"""
import { writeFileSync } from 'node:fs';
let count = 0;
globalThis.fetch = async (url, opts) => {
    if (String(url).endsWith('/api/version')) return Response.json({ version: 'test' });
    writeFileSync(process.env.HOME + '/' + count + '.capture', opts.body);
    const pause = process.env.STEER && count === 0;
    count++;
    const stream = new ReadableStream({
        start(controller) {
            const delta = pause ? { reasoning_content: 'first token' } : { content: 'done' };
            const event = { choices: [{ index: 0, delta, finish_reason: pause ? null : 'stop' }] };
            controller.enqueue(Buffer.from('data: ' + JSON.stringify(event) + '\n\n'));
            if (pause) return;
            controller.enqueue(Buffer.from('data: [DONE]\n\n'));
            controller.close();
        }
    });
    return new Response(stream, { headers: { 'Content-Type': 'text/event-stream' } });
};
"""


def capture(profile, case, think=True):
    with tempfile.TemporaryDirectory(prefix='you-payload-') as td:
        home = Path(td)
        mock = home / 'mock.mjs'
        mock.write_text(MOCK)
        app = compare.variants.create(home, profile)
        for record in case['history']:
            (home / f"{record['id']}.json").write_text(json.dumps(record))
        cmd = [compare.run.NODE, '--import', mock, app, *(['--think'] if think else []),
               *case['args'], case['prompt']]
        env = dict(HOME=td, PATH='/usr/bin:/bin', YOU_HISTORY=td)
        if 'correction' in case:
            result = compare.corrected(cmd, home, dict(env, STEER='1'), case['correction'])
            assert b'[steer]' in result.stderr, result.stderr
        else:
            result = subprocess.run(cmd, cwd=home, env=env, capture_output=True, timeout=10)
        result.check_returncode()
        return [json.loads(p.read_text()) for p in sorted(home.glob('*.capture'))]


class Profiles(unittest.TestCase):
    def test_records_and_settings(self):
        case = compare.select(['archive'])[0]
        common = set()
        for profile in compare.variants.PROFILES + compare.variants.EXTRA:
            payload, = capture(profile, case)
            messages = payload.pop('messages')
            # Pi estimates the remaining token allowance from the prompt length.
            self.assertGreater(payload.pop('max_tokens'), 3500)
            common.add(json.dumps(payload, sort_keys=True))
            first = messages[1]['content'][0]['text']
            self.assertIn('(tool 15.2(name python)', first)
            self.assertIn(compare.fixtures.MANIFEST, first)
            self.assertNotIn('(entry 13', first)
            self.assertIn(case['prompt'], messages[-1]['content'][0]['text'])
            if profile in compare.variants.EXTRA:
                self.assertEqual([m['role'] for m in messages], ['system', 'user', 'user'])
                self.assertEqual(messages[-1]['content'][0]['text'], case['prompt'])
        self.assertEqual(len(common), 1)

    def test_original_steering_cannot_verify(self):
        case = compare.select(['steer'])[0]
        before, after = capture('base', case)
        self.assertFalse(before.get('tools'))
        self.assertFalse(after.get('tools'))
        self.assertIn(case['correction'], after['messages'][-1]['content'][0]['text'])


if __name__ == '__main__':
    unittest.main()
