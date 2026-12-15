import { execFile } from 'node:child_process';
import { readFile, stat } from 'node:fs/promises';
import { homedir } from 'node:os';
import { isAbsolute, relative, resolve } from 'node:path';
import { promisify } from 'node:util';
import { gmax, modules, pi } from './runtime.mjs';
import { runPython } from './sandbox.mjs';

const cwd = process.cwd();
const workspace = cwd === '/' ? undefined : cwd;
const runFile = promisify(execFile);

export const isDirectory = path => stat(path).then(s => s.isDirectory(), () => false);

function hostPath(path) {
    if (workspace) path = path.replace(/^\/workspace(?=\/|$)/, () => workspace);
    return path.replace(/^\s+~\//, '~/');
}

function tool(name, description, properties, required, execute) {
    return {
        name, label: name, description,
        parameters: { type: 'object', properties, required, additionalProperties: false },
        async execute(_id, args, signal) {
            const result = await execute(args, signal);
            return typeof result === 'string' ? textResult(result) : result;
        },
    };
}

function textResult(text, details = {}) {
    return { content: [{ type: 'text', text }], details };
}

const getenv = tool('getenv', 'Read an exported variable.', {
    name: { type: 'string', pattern: '^[A-Za-z_][A-Za-z0-9_]*$' },
}, ['name'], ({ name }) => Object.hasOwn(process.env, name) ? process.env[name] : '(unset)');

const manual = tool('man', 'Unix manual page.', {
    name: { type: 'string', pattern: '^[a-zA-Z0-9_][a-zA-Z0-9_.+-]*$' },
    section: { type: 'string', pattern: '^[0-9][a-zA-Z0-9]*$' },
}, ['name'], async ({ name, section }, signal) => {
    const { stdout } = await runFile('man', ['--', section, name].filter(Boolean), {
        signal, maxBuffer: 8 * 1024 * 1024,
        env: { ...process.env, MANPAGER: 'cat', MAN_KEEP_FORMATTING: '' },
    });
    return stdout.length <= 4000 ? stdout : stdout.slice(0, 4000) + '\n[Manual page excerpt]';
});

async function searchScope(folder = '.') {
    if (folder === '*') return { scope: 'all' };
    const path = hostPath(folder);
    const target = resolve(path.replace(/^~(?=\/|$)/, () => homedir()));
    if (!await isDirectory(target))
        throw Error(`Search skipped. Expected one directory, got ${JSON.stringify(target)}. Omit indexed_folders to search the current directory.`);
    const projects = await readFile(`${gmax.env.GMAX_HOME}/projects.json`, 'utf8').then(JSON.parse).catch(() => []);
    const root = projects.map(p => p.root)
        .filter(base => typeof base === 'string' && isAbsolute(base) && !/^\.\.(\/|$)/.test(relative(base, target)))
        .sort((a, b) => b.length - a.length)[0];
    if (!root) throw Error(`No GrepMax index covers ${target}. Inspect the files directly.`);
    return { root, path: relative(root, target) || '.' };
}

const semanticSearch = tool('semantic_search',
    'Locate relevant source files by meaning. Results are limited to three examples. For an exhaustive count, inspect the registry or implementation they point to. Omit indexed_folders to search cwd recursively.', {
        query: { type: 'string', minLength: 1 },
        indexed_folders: { type: 'string', minLength: 1, description: 'One relative or absolute directory per call, or * for all indexes.' },
    }, ['query'], async ({ query, indexed_folders }, signal) => {
        const scope = await searchScope(indexed_folders);
        const sdk = `${modules}/@modelcontextprotocol/sdk/dist/esm/client`;
        const { Client } = await import(`${sdk}/index.js`);
        const { StdioClientTransport } = await import(`${sdk}/stdio.js`);
        const client = new Client({ name: 'you', version: '0.1.0' });
        try {
            await client.connect(new StdioClientTransport({
                command: gmax.bin, args: ['mcp'], env: { ...gmax.env, GMAX_MCP_TOOL_PROFILE: 'core' },
            }));
            const result = await client.callTool({
                name: 'semantic_search', arguments: { query, ...scope, detail: 'code', limit: 3 },
            }, undefined, { signal, timeout: 180000 });
            const excerpts = result.content.filter(p => p.type === 'text').map(p => p.text).join('\n');
            if (result.isError) throw Error(excerpts);
            const matches = result.structuredContent?.matches;
            if (!Array.isArray(matches)) throw Error('GrepMax returned no structured search result');
            return JSON.stringify({ paths: matches.map(m => m.path), excerpts });
        } finally {
            await client.close();
        }
    });

function fileTool(definition, description) {
    const parameters = definition.parameters;
    const needsSearchRoot = cwd === homedir() && ['find', 'grep'].includes(definition.name);
    return {
        ...definition, description,
        parameters: needsSearchRoot ? { ...parameters, required: [...parameters.required, 'path'] } : parameters,
        execute(id, { path, limit = 30, ...args }, ...context) {
            if (needsSearchRoot && !path?.trim())
                throw Error('Specify the search path. Use the requested directory, or "." to search home explicitly.');
            return definition.execute(id, { ...args, path: path && hostPath(path), limit }, ...context);
        },
    };
}

function pythonTool(preview) {
    const python = tool('python',
        'Offline Python 3 for exact matches and exhaustive searches. Read-only cwd and home. Use Path(path).expanduser() for ~. '
        + 'List directories with iterdir(). Print the checked path and compact results. Silence never proves absence.',
        { code: { type: 'string', minLength: 1, maxLength: 16384 } }, ['code'],
        async ({ code }, signal) => {
            const { exit_code, reason, signal: killed, stderr, stdout } = await runPython(code, signal, workspace);
            const empty = !stdout.trim();
            if (!empty && !signal?.aborted) {
                preview(stdout.replace(/\r?\n$/, '').split(/\r?\n/, 5).join('\n')
                    .replace(/[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]/g,
                        ch => '\\u' + ch.charCodeAt(0).toString(16).padStart(4, '0')));
            }
            if (exit_code !== 0 || reason) throw Error(reason || killed || stderr.trim() || `Exit ${exit_code}`);
            const text = (empty ? '[No stdout. Use print().]' : stdout) + (stderr ? '\n[stderr]\n' + stderr : '');
            return textResult(text, { empty });
        });
    return { ...python, executionMode: 'sequential' };
}

export async function createTools(noExec, preview) {
    const common = [manual, getenv, semanticSearch];
    if (!noExec) return [...common, pythonTool(preview)];
    const { createLsToolDefinition, createFindToolDefinition, createGrepToolDefinition } = await pi('coding-agent');
    return [
        fileTool(createLsToolDefinition(cwd), 'List directory entries.'),
        fileTool(createFindToolDefinition(cwd), 'Find filenames under path. Returned names are relative to that directory.'),
        fileTool(createGrepToolDefinition(cwd), 'Search contents by regex. For a known file, pass its full filename as path. For a glob, pass the same directory used by find as path.'),
        ...common,
    ];
}
