import { spawn } from 'node:child_process';
import { constants } from 'node:fs';
import { homedir } from 'node:os';
import { open, readlink, realpath } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

const bootstrap = fileURLToPath(new URL('./sandbox.py', import.meta.url));
const python = '/usr/bin/python3';

export async function runPython(code, signal, workspace) {
    const home = await realpath(homedir());
    if (home === '/') throw Error('Refusing to mount / as home');
    const args = [
        '--unshare-all', '--unshare-user', '--disable-userns', '--die-with-parent',
        '--new-session', '--cap-drop', 'ALL', '--clearenv',
        '--ro-bind', '/usr/lib', '/usr/lib', '--symlink', 'usr/lib', '/lib',
        '--ro-bind', '/usr/lib64', '/usr/lib64', '--symlink', 'usr/lib64', '/lib64',
        '--ro-bind', python, python, '--ro-bind', bootstrap, '/runner.py',
        '--size', String(32 << 20), '--tmpfs', '/tmp',
        '--ro-bind', home, home, '--setenv', 'HOME', home,
        '--chdir', workspace ? '/workspace' : '/tmp',
    ];
    const dir = workspace && await open(workspace, constants.O_DIRECTORY | constants.O_NOFOLLOW);
    try {
        if (dir) {
            if (await readlink(`/proc/self/fd/${dir.fd}`) !== workspace) throw Error('Workspace changed');
            args.push('--ro-bind-fd', '3', '/workspace');
        }
        args.push('--remount-ro', '/', '--', python, '-ISBu', '/runner.py');
        signal?.throwIfAborted();
        const child = spawn('/usr/bin/bwrap', args, {
            env: {}, stdio: dir ? ['pipe', 'pipe', 'pipe', dir.fd] : 'pipe',
        });
        let remaining = 16384, reason;
        function stop(why) {
            reason ??= why;
            child.kill('SIGKILL');
        }
        const abort = () => stop('cancelled');
        const timer = setTimeout(() => stop('timeout'), 10000);
        signal?.addEventListener('abort', abort);
        const capture = stream => {
            const chunks = [];
            stream.on('data', chunk => {
                if (reason) return;
                chunks.push(chunk.subarray(0, remaining));
                remaining -= chunk.length;
                if (remaining < 0) stop('output limit');
            });
            return () => Buffer.concat(chunks).toString();
        };
        const stdout = capture(child.stdout), stderr = capture(child.stderr);
        try {
            const closed = new Promise((resolve, reject) => {
                child.once('error', reject);
                child.once('close', (exit_code, signal) => resolve({ exit_code, signal }));
            });
            child.stdin.on('error', () => {}); // Early setup failure can close the pipe.
            child.stdin.end(code);
            const result = await closed;
            return { ...result, reason, stdout: stdout(), stderr: stderr() };
        } finally {
            clearTimeout(timer);
            signal?.removeEventListener('abort', abort);
        }
    } finally {
        await dir?.close();
    }
}
