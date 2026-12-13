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
    let editing, processing;
    const input = stdin.isTTY && createInterface({
        input: stdin, output: stderr, terminal: true, prompt: label('steer>', 'yellow') + ' ',
    });

    function clear() {
        if (processing) stderr.write('\r\x1b[2K');
        processing = false;
    }

    function write(text, stream = stderr) {
        clear();
        if (editing) queue.push({ stream, text });
        else stream.write(text);
    }

    function start(_text, key) {
        if (editing || key.ctrl || key.name === 'return' || key.name === 'enter') return;
        clear();
        editing = Promise.withResolvers();
        stderr.write('\n');
        input.prompt();
    }

    function finish() {
        editing?.resolve();
        editing = undefined;
        for (const { stream, text } of queue.splice(0)) stream.write(text);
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
        processing(tag) {
            if (!stderr.isTTY || editing || processing || process.env.TERM === 'dumb') return;
            processing = true;
            stderr.write(label('[processing]', 'cyan') + ' ' + tag);
        },
        async wait() { while (editing) await editing.promise; },
        close() { clear(); if (input) input.close(); },
    };
}
