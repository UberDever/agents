import { execFileSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { existsSync, readFileSync, rmSync, unlinkSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { stripVTControlCharacters } from 'node:util';
import { ids, positive, resolveHistory, save, store, truncate } from './lib/history.mjs';

function tmux(...args) {
    return execFileSync('tmux', args, { encoding: 'utf8', maxBuffer: 32 * 1024 * 1024, timeout: 3000 });
}

function capture(coords, anchor, entry) {
    const target = process.env.TMUX_PANE;
    const [history, y, width, x, alternate, version] = coords.split(' ').map(Number);
    if (!anchor || x || alternate || !Number.isInteger(history + y)) throw Error('command boundary lost');

    // tmux 3.2 needs numeric ranges. Reject a stale position if the pane moved.
    const legacy = version === 32;
    const position = '#{history_size} #{cursor_y} #{pane_width} #{alternate_on} #{cursor_x}';
    const initial = legacy ? tmux('display-message', '-p', '-t', target, position).trim() : '';
    const [size, end] = initial.split(' ').map(Number);
    const relative = offset => legacy ? String(history + offset - size) : '#{e|-|:' + (history + offset) + ',#{history_size}}';
    const pane = ['capture-pane', '-p', '-J', '-t', target];
    const display = ['display-message', '-p', '-t', target];
    const separator = randomUUID() + '\n';
    let snapshot = tmux(...display, position, ';',
        ...pane, '-S', relative(-32), '-E', relative(y - 1), ';',
        ...display, separator.trim(), ';',
        ...pane, '-S', relative(y), '-E', legacy ? String(end) : '#{cursor_y}');
    if (legacy) {
        if (!snapshot.startsWith(initial + '\n')) throw Error('command boundary changed');
        snapshot = snapshot.replace(/ +$/gm, '');
    }
    const [now, row, columns, alt, column] = snapshot.split('\n', 1)[0].split(' ').map(Number);
    // A successful standalone clear erases its own anchor and homes the cursor.
    // Compound commands may have lost real output and still need the warning.
    if (entry.exit_code === 0 && entry.command.trim() === 'clear' &&
        alt === 0 && width === columns && row === 0 && column === 0) return '';
    const [before, output] = snapshot.split(separator);
    if (alt || width !== columns || history + y > now + row || !before.endsWith(anchor + '\n'))
        throw Error('command boundary changed');
    // The final synthetic newline belongs to capture-pane, even on an empty row.
    return output.slice(0, -1);
}

function finish(status, end) {
    const id = positive(process.env.YOU_ACTIVE_ID);
    const dir = store(), pending = join(dir, id + '.pending');
    try {
        if (existsSync(join(pending, 'discard'))) return;
        const [time, cwd, coords, anchor] = readFileSync(join(pending, 'start'), 'utf8').split('\0');
        const timestamp = Number(time.replace(',', '.'));
        const command = anchor.slice(('@' + id + ' > ').length)
            .replace(new RegExp('\\n[^\\n]*?@' + id + ' \\x7c ', 'g'), '\n');
        const entry = { id, timestamp, cwd, command, exit_code: Number(status),
            duration: Number(end.replace(',', '.')) - timestamp, output: '' };
        const structured = join(pending, 'assistant');
        if (existsSync(structured)) {
            const assistant = JSON.parse(readFileSync(structured, 'utf8'));
            Object.assign(entry, assistant);
            if (assistant.output === undefined) entry.incomplete = 'no final answer';
        } else {
            try { entry.output = truncate(capture(coords, anchor, entry)); }
            catch (error) {
                entry.incomplete = error.message.split('\n')[0];
                console.error('ctx: incomplete @' + id + ' (' + entry.incomplete + ')');
            }
        }
        const count = positive(process.env.YOU_HISTORY_COUNT ?? 200);
        save(join(dir, id + '.json'), entry);
        const all = ids();
        for (const old of all.slice(0, Math.max(0, all.length - count))) unlinkSync(join(dir, old + '.json'));
    } finally {
        rmSync(pending, { recursive: true, force: true });
    }
}

function main(action, ...args) {
    const dir = store();
    if (!existsSync(join(dir, '.session'))) throw Error('Invalid history directory');
    if (action === '--finish' && args.length === 2) return finish(...args);
    if (['clear', 'pause', 'resume', 'list'].includes(action) && args.length)
        throw Error('Unexpected arguments to ctx ' + action);
    if (action === 'clear') {
        for (const id of ids()) unlinkSync(join(dir, id + '.json'));
        const pending = join(dir, positive(process.env.YOU_ACTIVE_ID) + '.pending');
        if (existsSync(pending)) writeFileSync(join(pending, 'discard'), '');
        return;
    }
    if (action === 'pause') return writeFileSync(join(dir, 'paused'), '');
    if (action === 'resume') return rmSync(join(dir, 'paused'), { force: true });
    const list = action === 'list';
    const specs = list ? ids().slice(-20).map(String) : ['-o', '-c', '-a', '--json'].includes(action) ? args : [action, ...args];
    if (!list && !specs.length) throw Error('Expected a history reference');
    const entries = resolveHistory(specs);
    if (action === '--json') return console.log(JSON.stringify(entries));
    for (const entry of entries) {
        const id = entry.id ?? entry.parent_id + '.' + entry.tool_id;
        const command = entry.command ?? entry.name + ' ' + JSON.stringify(entry.arguments);
        if ((action === '-o' || action === '-a') && entry.incomplete)
            throw Error('Incomplete @' + id + ': ' + entry.incomplete);
        if (action === '-c' || action === '-a') {
            const code = entry.name === 'python' && entry.arguments?.code;
            if (typeof code !== 'string') console.log(command);
            else {
                const source = process.stdout.isTTY ? stripVTControlCharacters(code) : code;
                process.stdout.write(source + (source.endsWith('\n') ? '' : '\n'));
            }
            if (action === '-c') continue;
        }
        if (action === '-o' || action === '-a') {
            process.stdout.write(entry.output);
            if (action === '-a' && entry !== entries.at(-1) && entry.output && !entry.output.endsWith('\n'))
                process.stdout.write('\n');
        } else if (list) console.log('@' + id, entry.incomplete ? '?' : entry.exit_code, command.split('\n')[0]);
        else {
            console.log(process.stdout.isTTY ? '@' + id + ' ' + command : command);
            if (entry.incomplete) console.error('[incomplete] ' + entry.incomplete);
            if (entry.output) process.stdout.write(entry.output + (entry.output.endsWith('\n') ? '' : '\n'));
        }
    }
}
try { main(...process.argv.slice(2)); }
catch (error) { console.error('ctx: ' + error.message); process.exitCode = 1; }
