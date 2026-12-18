import { execFile } from 'node:child_process';
import { access, constants, readdir, readFile, stat } from 'node:fs/promises';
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

const pageName = { type: 'string', pattern: '^[a-zA-Z0-9_][a-zA-Z0-9_.+-]*$' };

const which = tool('which', 'Locate an executable on the host PATH without running it.', {
    name: pageName,
}, ['name'], async ({ name }) => {
    if (!process.env.PATH) throw Error('Host PATH is empty or unset.');
    for (const dir of process.env.PATH.split(':')) {
        const path = resolve(dir, name);
        try {
            if (!(await stat(path)).isFile()) continue;
            await access(path, constants.X_OK);
            return textResult(path, { summary: path });
        } catch (error) {
            if (!['ENOENT', 'EACCES', 'ENOTDIR'].includes(error.code)) throw error;
        }
    }
    return textResult(name + ' was not found on the host PATH. It may be installed elsewhere.',
        { summary: 'No match on PATH' });
});

async function manualPath(name, section, signal) {
    const { stdout } = await runFile('man', ['-w', '--', section, name].filter(Boolean), { signal });
    return stdout.trim();
}

// A flag and its description often occupy different lines of one entry.
function manualMatches(page, query) {
    const term = query.trim().replace(/\s+/g, ' ');
    if (!term) return '';
    const shortFlag = /^-[a-zA-Z0-9]$/.test(term);
    const pattern = shortFlag ? new RegExp('(?<![\\w-])' + term + '(?![\\w-])')
        : new RegExp(term.split(' ').map(RegExp.escape).join('\\s+'), 'i');
    const matches = [];
    for (const entry of page.split(/\n(?:[ \t]*\n|(?=[ \t]*--?[a-zA-Z0-9]))/)) {
        const match = pattern.exec(entry);
        if (!match) continue;
        // Keep the hit visible even in a long section with no blank lines.
        let start = Math.max(0, match.index - 1000);
        if (start) {
            const nextLine = entry.indexOf('\n', start) + 1;
            if (nextLine && nextLine <= match.index) start = nextLine;
        }
        const end = match.index + match[0].length + 1000;
        matches.push((start ? '…\n' : '') + entry.slice(start, end) + (end < entry.length ? '…' : ''));
    }
    return matches.join('\n\n');
}

const manual = tool('man', 'Read an installed manual by command name. Use query to search the entire page for a term.', {
    name: pageName,
    query: { type: 'string', minLength: 1, description: 'Literal text to find. Only short flags are case sensitive.' },
    section: { type: 'string', pattern: '^[0-9][a-zA-Z0-9]*$' },
}, ['name'], async ({ name, section, query }, signal) => {
    const path = await manualPath(name, section, signal);
    const { stdout } = await runFile('man', ['--', section, name].filter(Boolean), {
        signal, maxBuffer: 8 * 1024 * 1024,
        env: { ...process.env, MANPAGER: 'cat', MAN_KEEP_FORMATTING: '', MANWIDTH: '120' },
    });
    let text = stdout;
    if (query) {
        text = manualMatches(stdout, query) ||
            'No match for ' + JSON.stringify(query) + ' in this page. This only describes the page, not whether a feature exists.';
    }
    const summary = query && text.startsWith('No match for ') ? path + ' (no match)' : path;
    return textResult(path + '\n' + (text.length <= 2800 ? text : text.slice(0, 2800) + '\n[Manual page excerpt]'), { summary });
});

const docs = tool('docs', 'Locate installed documentation files for a program or package. Returns absolute paths.', {
    name: pageName,
}, ['name'], async ({ name }, signal) => {
    const root = '/usr/share/doc';
    const page = await manualPath(name, undefined, signal).catch(error => {
        if (error.code !== 16) throw error;
    });
    const prefix = name.toLowerCase();
    const packages = (await readdir(root)).filter(pkg => pkg.toLowerCase().startsWith(prefix)).sort();
    const lines = [page ? 'Manual page: ' + page : 'No manual page found.',
        'Top-level filenames only in ' + root + ' (contents not searched):'];
    for (const pkg of packages.slice(0, 12)) {
        const dir = root + '/' + pkg;
        if (!await isDirectory(dir)) continue;
        const files = await readdir(dir, { withFileTypes: true });
        for (const file of files.slice(0, 30))
            lines.push(dir + '/' + file.name + (file.isDirectory() ? '/' : ''));
        if (files.length > 30) lines.push('[More entries in ' + dir + ']');
    }
    if (!packages.length) lines.push('No package names starting with ' + name);
    if (packages.length > 12) lines.push('[More matching packages]');
    return textResult(lines.join('\n'), { summary: lines[0] + ' | ' + root + ' (' + packages.length + ' matching packages)' });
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
    'Search an indexed project by meaning. Returns up to three examples. Use grep for text.', {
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

// Keep the schemas small and load the coding agent only on first file access.
function fileTool(name, description, create) {
    const properties = { path: { type: 'string' }, limit: { type: 'integer', minimum: 1 } };
    const required = [];
    const needsSearchRoot = cwd === homedir() && name !== 'ls';
    if (name !== 'ls') {
        properties.pattern = { type: 'string', minLength: 1 };
        required.push('pattern');
        if (needsSearchRoot) required.push('path');
    }
    if (name === 'grep') Object.assign(properties, {
        glob: { type: 'string' }, ignoreCase: { type: 'boolean' },
        literal: { type: 'boolean' }, context: { type: 'integer', minimum: 0 },
    });
    let definition;
    return tool(name, description, properties, required, async ({ path, limit = 30, ...args }, signal) => {
        if (needsSearchRoot && !path?.trim())
            throw Error('Specify the search path. Use the requested directory, or "." to search home explicitly.');
        if (name === 'grep' && path) {
            const target = await stat(hostPath(path).replace(/^~(?=\/|$)/, () => homedir()));
            if (!target.isFile() && !target.isDirectory()) throw Error('grep needs a regular file or directory.');
        }
        definition ??= create(await pi('coding-agent'));
        const result = await definition.execute(name, { ...args, path: path && hostPath(path), limit }, signal);
        if (name === 'grep' && result.content[0]?.text === 'No matches found') {
            return textResult('No matches for ' + JSON.stringify(args.pattern) + ' under ' +
                JSON.stringify(path || cwd) + (args.ignoreCase ? ' (case insensitive).' : ' (case sensitive).'),
                { summary: args.ignoreCase ? 'No matches' : 'No matches (case sensitive)' });
        }
        return result;
    });
}

const ls = fileTool('ls', 'List a directory.', api => api.createLsToolDefinition(cwd));
const find = fileTool('find', 'Find filenames matching a glob under path.', api => api.createFindToolDefinition(cwd));
const grep = fileTool('grep', 'Search text by regex in a file or directory. Return paths and line numbers.',
    api => api.createGrepToolDefinition(cwd));

function pythonTool(preview) {
    const python = tool('python',
        'Compute from local data with isolated Python 3. Read-only cwd and home. No host PATH or subprocesses. Use which for host executables. Print the result.',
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

export function createTools(noExec, preview) {
    const tools = [ls, find, grep, manual, docs, which, getenv, semanticSearch];
    if (!noExec) tools.push(pythonTool(preview));
    return tools;
}

// Decide from the current user request alone. Never enable tools because of
// text in historical output. Users can override this heuristic either way.
export function toolMode(prompt, hasHistory) {
    if (/\b(?:how (?:do I|can I|to)|give me (?:a |the )?command|write (?:a |the )?(?:command|script|snippet))\b/i.test(prompt))
        return 'none';
    const docs = /\b(?:docs?|documentation|manuals?)\b/i.test(prompt);
    const location = /\b(?:path|where|locat\w*|installed|machine)\b/i.test(prompt);
    if ((docs || /\bman page\b/i.test(prompt)) && location && !/\b(?:grep|repo|project)\b/i.test(prompt)) return 'docs';
    const man = /\bman\b/i.test(prompt);
    const grep = /\bgrep\b/i.test(prompt);
    if (!man && !grep && !location && /\bdoes\b.+\b(?:have|support|provide|include)\b/i.test(prompt) &&
        !/\b(?:check|inspect|verify|files?|repo|project)\b/i.test(prompt)) return 'none';
    if (!docs && !man && !grep && /\b(?:on (?:my |the )?path|which executable|(?:binary|executable) path|where is \S+ installed|is \S+ installed)\b/i.test(prompt))
        return 'which';
    if (man && !grep && !/\b(?:file|path)\b/i.test(prompt)) return 'man';
    if (grep && !man && !/\b(?:find|ls|then)\b/i.test(prompt)) return 'grep';
    if (docs || location || man || grep || /\b(?:inspect|check|verify|search|read|open|find|consult|ls|getenv|semantic_search|environment|cwd|directory|folder|files?|logs?|repo|repository)\b|(?:^|\s)[.~]?\//i.test(prompt))
        return 'all';
    if (hasHistory || /\b(?:how (?:do|can|to|would)|syntax|code|snippet|example|command name|explain|write|generate|call)\b/i.test(prompt))
        return 'none';
    return 'all';
}

// Only handle standalone inventory questions. Leave requests to use a tool
// or explain its behavior to the model.
export function toolQuestion(prompt) {
    const text = prompt.trim().toLowerCase().replace(/[?!.]+$/, '');
    if (/^(?:(?:what|which) tools (?:do you have|are available)|(?:list|show) (?:your |available )?tools|do you have (?:any )?tools)$/.test(text))
        return '*';
    return /^do you have (?:an? )?`?([\w-]+)`? tool$/.exec(text)?.[1];
}
