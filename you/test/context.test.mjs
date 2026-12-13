import assert from 'node:assert/strict';
import test from 'node:test';
import { compactHistory } from '../lib/context.mjs';

const user = content => ({ role: 'user', content });
const turn = (id, text) => [
    { role: 'assistant', content: [{ type: 'thinking' }, { type: 'toolCall', id }] },
    { role: 'toolResult', toolCallId: id, content: [{ type: 'text', text }] },
];

test('tight budgets keep the request, corrections and newest complete tool turn', () => {
    const messages = [user('request'), ...turn('a', 'old'), user('correction'), ...turn('b', '🦊'.repeat(500))];
    const { messages: kept, dropped } = compactHistory(messages, 500);
    assert.equal(dropped, 1);
    assert.deepEqual(kept.slice(0, 2), [messages[0], messages[3]]);
    assert.deepEqual(kept[2].content, [{ type: 'toolCall', id: 'b' }]);
    assert.equal(kept[3].toolCallId, 'b');
    assert.match(kept[3].content[0].text, /^🦊+\n\[Truncated/u);
    assert.equal(messages.at(-1).content[0].text, '🦊'.repeat(500));
});

test('repeated evidence is shown in full only at its latest occurrence', () => {
    const { messages } = compactHistory([...turn('a', 'same'), ...turn('b', 'same')], 8192);
    assert.match(messages[1].content[0].text, /Repeated result/);
    assert.equal(messages[3].content[0].text, 'same');
});
