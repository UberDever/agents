import { spawn, spawnSync } from 'node:child_process';
import { once } from 'node:events';
import { open } from 'node:fs/promises';
import { dirname } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';

const root = '/opt/you';
const host = '127.0.0.1:11434';
export const url = `http://${host}`;
export const modules = `${root}/node_modules`;
export const gmax = {
    bin: `${modules}/.bin/gmax`,
    env: {
        ...process.env,
        GMAX_HOME: `${root}/data/grepmax`,
        PATH: `${root}/node/bin:${dirname(process.execPath)}:${process.env.PATH ?? '/usr/bin:/bin'}`,
    },
};
const ollama = {
    bin: `${root}/ollama/bin/ollama`,
    env: {
        ...process.env,
        HOME: `${root}/data/ollama`,
        OLLAMA_HOST: host,
        OLLAMA_KEEP_ALIVE: process.env.OLLAMA_KEEP_ALIVE ?? '-1',
        OLLAMA_MAX_LOADED_MODELS: '1',
        OLLAMA_NUM_PARALLEL: '1',
        OLLAMA_NO_CLOUD: '1',
        OLLAMA_IGPU_ENABLE: '1',
    },
};

export function runTool(name, args) {
    const { bin, env } = name === 'ollama' ? ollama : gmax;
    const result = spawnSync(bin, args, { stdio: 'inherit', env });
    if (result.error) console.error(result.error.message);
    if (result.signal) process.kill(process.pid, result.signal);
    process.exit(result.status ?? 1);
}

export function pi(pkg, entry = '') {
    const name = `@earendil-works/pi-${pkg}`;
    try {
        return import(import.meta.resolve(entry ? `${name}/${entry}` : name));
    } catch (error) {
        if (error.code !== 'ERR_MODULE_NOT_FOUND') throw error;
        return import(`${modules}/${name}/dist/${entry || 'index'}.js`);
    }
}

async function ready() {
    try {
        const response = await fetch(`${url}/api/version`, { signal: AbortSignal.timeout(3000) });
        if (response.ok && typeof (await response.json()).version === 'string') return true;
        throw Error(`Expected an Ollama server at ${host}`);
    } catch (error) {
        if (error.cause?.code === 'ECONNREFUSED') return false;
        throw error;
    }
}

export async function ensureOllama() {
    if (await ready()) return;
    const path = `${ollama.env.HOME}/serve.log`;
    const log = await open(path, 'a', 0o600);
    let server;
    try {
        server = spawn(ollama.bin, ['serve'], {
            env: ollama.env, detached: true, stdio: ['ignore', log.fd, log.fd],
        });
        await once(server, 'spawn');
        server.unref();
    } finally {
        await log.close();
    }
    const deadline = Date.now() + 30000;
    while (Date.now() < deadline) {
        if (await ready()) return;
        if (server.exitCode !== null || server.signalCode !== null) break;
        await delay(100);
    }
    throw Error(`Ollama did not become ready at ${host}. See ${path}`);
}
