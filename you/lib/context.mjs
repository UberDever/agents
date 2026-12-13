import { open } from 'node:fs/promises';

export async function readContext() {
    const { YOU_CONTEXT: path, YOU_CONTEXT_LIMIT } = process.env;
    if (!path) return '';
    const limit = Number(YOU_CONTEXT_LIMIT || 8000);
    if (!Number.isSafeInteger(limit) || limit < 0)
        throw Error('YOU_CONTEXT_LIMIT must be a nonnegative integer');
    if (!limit) return '';

    // Read at most four bytes per Unicode code point, even for large files.
    const file = await open(path, 'r');
    try {
        const { size } = await file.stat();
        if (!size) return '';
        const start = Math.max(0, size - limit * 4);
        const stream = file.createReadStream({ start, end: size - 1, encoding: 'utf8', autoClose: false });
        let text = '';
        for await (const chunk of stream) text += chunk;
        return Array.from(text).slice(-limit).join('');
    } finally {
        await file.close();
    }
}

function assistantContent(content, older) {
    const calls = content.filter(p => p.type === 'toolCall');
    if (!calls.length) return content.filter(p => p.type !== 'thinking');
    if (!older) return calls;
    return calls.map(call => {
        const code = call.arguments?.code;
        return typeof code === 'string' && code.length > 1024
            ? { ...call, arguments: { code: code.slice(0, 512) + '\n# [script truncated]' } }
            : call;
    });
}

// Keep instructions and corrections. Fit the newest complete tool turns first.
export function compactHistory(messages, window) {
    const history = [], results = [], seen = new Set();
    let remaining = Math.floor(window * 0.7 * 2.5);
    for (const { role, content, sections, toolsAdded } of messages) {
        if (role !== 'assistant' && role !== 'toolResult')
            remaining -= 100 + Buffer.byteLength(JSON.stringify([content, sections, toolsAdded]));
    }

    let dropped = 0, kept = 0, reserved = 0;
    for (let i = messages.length - 1; i >= 0; i--) {
        const message = messages[i];
        if (message.role === 'toolResult') continue;
        if (message.role !== 'assistant') {
            history.unshift(message);
            continue;
        }
        const content = assistantContent(message.content, kept);
        if (!content.length) continue;
        const batch = [], texts = [];
        let cost = 100 + Buffer.byteLength(JSON.stringify(content));
        for (let j = i + 1; messages[j]?.role === 'toolResult'; j++) {
            const result = messages[j];
            cost += 100;
            const parts = result.content.map(part => {
                if (part.type !== 'text') {
                    cost += 4000;
                    return part;
                }
                const text = result.isError ? part.text.split('\nReceived arguments:')[0] : part.text;
                if (seen.has(text)) return { ...part, text: '[Repeated result, see later call]' };
                seen.add(text);
                const copy = { ...part, text };
                texts.push({ part: copy, size: Buffer.byteLength(text) });
                return copy;
            });
            batch.push({ ...result, content: parts });
        }
        const reserve = texts.reduce((n, t) => n + Math.min(t.size, 512), 0);
        if (dropped || (kept && cost + reserve + reserved > remaining)) {
            dropped++;
            continue;
        }
        kept++;
        remaining -= cost;
        reserved += reserve;
        results.push(...texts);
        history.unshift({ ...message, content }, ...batch);
    }

    // Fit small results in full before dividing the remaining bytes among large ones.
    results.sort((a, b) => a.size - b.size);
    for (const [i, { part, size }] of results.entries()) {
        const limit = Math.min(3000, Math.floor(Math.max(0, remaining) / (results.length - i)));
        if (size > limit) {
            part.text = Buffer.from(part.text).subarray(0, limit).toString().replace(/\uFFFD$/, '')
                + '\n[Truncated. Read the next slice if needed.]';
        }
        remaining -= Math.min(limit, size);
    }
    return { messages: history, dropped };
}
