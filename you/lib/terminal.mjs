import { createInterface } from 'node:readline';
import { styleText } from 'node:util';

export function label(text, color, stream = process.stderr) {
    if (!stream.isTTY || process.env.NO_COLOR || process.env.TERM === 'dumb') return text;
    return styleText(color, text, { stream });
}

// Pause streaming while a correction is being typed. A blank line resumes it.
export function terminal(onCorrection) {
    const { stdin, stderr } = process;
    const queue = [];
    let editing, processing, displayed;
    const input = stdin.isTTY && createInterface({
        input: stdin, output: stderr, terminal: true, prompt: label('steer>', 'yellow') + ' ',
    });

    function clear() {
        if (displayed !== undefined && process.env.TERM !== 'dumb') stderr.write('\r\x1b[2K');
        processing = displayed = undefined;
    }

    function showProcessing(tag) {
        if (!stderr.isTTY) return;
        processing = tag;
        if (editing || tag === displayed) return;
        if (displayed !== undefined && process.env.TERM !== 'dumb') stderr.write('\r\x1b[2K');
        displayed = tag;
        stderr.write(label('[processing]', 'cyan') + (tag ? ' ' + tag : '') + (process.env.TERM === 'dumb' ? '\n' : ''));
    }

    function write(text, stream = stderr) {
        clear();
        if (editing) queue.push({ stream, text });
        else stream.write(text);
    }

    function start(_text, key) {
        if (editing || key.ctrl || key.name === 'return' || key.name === 'enter') return;
        const pending = processing;
        clear();
        processing = pending;
        editing = Promise.withResolvers();
        stderr.write('\n');
        input.prompt();
    }

    function finish() {
        editing?.resolve();
        editing = undefined;
        for (const { stream, text } of queue.splice(0)) stream.write(text);
        if (processing !== undefined) showProcessing(processing);
    }

    if (input) {
        if (stderr.isTTY) stdin.prependListener('keypress', start);
        input.on('SIGINT', () => {
            clear();
            input.close();
            process.kill(process.pid, 'SIGINT');
        });
        input.on('line', line => {
            if (line.trim()) {
                onCorrection(line.trim());
                queue.length = 0;
            }
            finish();
        });
        input.on('close', () => {
            stdin.removeListener('keypress', start);
            if (editing) stderr.write('\n');
            finish();
        });
    }

    return {
        write, clear,
        processing: showProcessing,
        async wait() { while (editing) await editing.promise; },
        close() { clear(); if (input) input.close(); },
    };
}
