import { existsSync, readFileSync, readdirSync, renameSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { stripVTControlCharacters } from 'node:util';

export function store() {
    const dir = process.env.YOU_HISTORY;
    if (!dir) throw Error('No numbered history. Source history.bash in tmux.');
    return dir;
}

export function ids() {
    return readdirSync(store()).filter(f => /^[1-9]\d*\.json$/.test(f))
        .map(f => Number(f.slice(0, -5))).sort((a, b) => a - b);
}

export function positive(value) {
    if (!/^[1-9]\d*$/.test(value) || !Number.isSafeInteger(Number(value)))
        throw Error('Expected a positive integer, got ' + value);
    return Number(value);
}

export function truncate(text, limit = positive(process.env.YOU_HISTORY_LIMIT ?? 5000)) {
    if (text.length <= limit) return text;
    // Keep allocation proportional to the limit even for a full scrollback.
    let length = 0;
    for (const _ of text) length++;
    if (length <= limit) return text;
    let marker = '', next = '…';
    while (marker.length !== next.length) {
        marker = next;
        next = '\n[' + (length - limit + marker.length) + ' characters omitted]\n';
    }
    if (next.length > limit) next = '…';
    const keep = limit - next.length;
    const head = Math.ceil(keep / 2), tail = Math.floor(keep / 2);
    return Array.from(text.slice(0, head * 2)).slice(0, head).join('') + next +
        (tail ? Array.from(text.slice(-tail * 2)).slice(-tail).join('') : '');
}

export function save(path, data) {
    writeFileSync(path + '.tmp', JSON.stringify(data), { mode: 0o600 });
    renameSync(path + '.tmp', path);
}

// Only a foreground invocation with an open command can attach results.
// Claim once so simultaneous pipeline stages cannot mix their tool records.
export function assistant(request) {
    const { YOU_HISTORY: dir, YOU_ACTIVE_ID: id } = process.env;
    if (!dir || !/^[1-9]\d*$/.test(id)) return;
    const path = join(dir, id + '.pending', 'assistant');
    if (!existsSync(join(dir, id + '.pending', 'start'))) return;
    try {
        writeFileSync(path, '', { flag: 'wx', mode: 0o600 });
    } catch (error) {
        if (error.code === 'EEXIST' || error.code === 'ENOENT') return;
        throw error;
    }
    const data = { request, tools: [] };
    function commit() {
        try { save(path, data); }
        catch (error) { if (error.code !== 'ENOENT') throw error; }
    }
    commit();
    return {
        start(name, args) {
            const tool = { parent_id: Number(id), tool_id: data.tools.length + 1,
                name, arguments: args, output: '', exit_code: null };
            data.tools.push(tool);
            commit();
            return tool;
        },
        finish(tool, output, status) {
            tool.output = truncate(stripVTControlCharacters(output));
            tool.exit_code = status;
            commit();
        },
        answer(text) {
            data.output = truncate(stripVTControlCharacters(text));
            commit();
        },
    };
}

export function inline(request) {
    const refs = [];
    // A backslash quotes an @. Leave the user's text intact, including escapes.
    for (const match of request.matchAll(/(?<![\p{L}\p{N}_.+%\\-])@(\d[\p{L}\p{N}_.-]*)/gu)) {
        const ref = match[1].replace(/(?<!\.)\.$/, '');
        if (!/^[1-9]\d*(?:\.[1-9]\d*)?$/.test(ref)) throw Error('Invalid reference @' + ref);
        refs.push(ref);
    }
    return refs;
}

// Snapshot completed IDs once. Never expand a range by looping up to an
// untrusted endpoint, or search for further references inside a record.
export function resolveHistory(specs, { rangeTools = false, all = false } = {}) {
    if (!all && !specs.length) return [];
    const available = ids(), wanted = new Map(), full = new Set();
    function add(id, tool = 0) {
        if (!wanted.has(id)) wanted.set(id, new Set());
        wanted.get(id).add(tool);
    }
    for (const spec of specs) {
        const match = /^(\d+)(?:\.(\d+)|\.\.(\d*))?$/.exec(spec);
        if (!match) throw Error('Invalid reference ' + spec);
        const first = positive(match[1]);
        const last = match[3] === undefined ? first : match[3] ? positive(match[3]) : available.at(-1);
        if (match[3] && last < first) throw Error('Reversed range ' + spec);
        const start = available.indexOf(first);
        if (start < 0 || available[start + (last - first)] !== last)
            throw Error('Missing or expired reference ' + spec);
        for (let id = first; id <= last; id++) {
            add(id, match[2] ? positive(match[2]) : 0);
            if (rangeTools && match[3] !== undefined) full.add(id);
        }
    }
    const selected = [];
    for (const id of available) {
        if (all) add(id);
        if (!wanted.has(id)) continue;
        const { tools = [], ...entry } = JSON.parse(readFileSync(join(store(), id + '.json'), 'utf8'));
        if (all || full.has(id)) {
            for (let i = 1; i <= tools.length; i++) add(id, i);
        }
        for (const index of [...wanted.get(id)].sort((a, b) => a - b)) {
            if (!index) selected.push(entry);
            else if (tools[index - 1]) selected.push(tools[index - 1]);
            else throw Error('Missing tool @' + id + '.' + index);
        }
    }
    return selected;
}
