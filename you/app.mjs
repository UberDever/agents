// Pi owns the model/tool loop. Subscribe to the decoded provider stream directly.
import { spawn, spawnSync } from "node:child_process";
import { open, opendir } from "node:fs/promises";
import { dirname } from "node:path";
import { exit } from "node:process";
import { createInterface } from "node:readline";
import { setTimeout as delay } from "node:timers/promises";

const INSTALL_ROOT = "/opt/you";
const OLLAMA_HOST = "127.0.0.1:11434";
const OLLAMA_BIN = `${INSTALL_ROOT}/ollama/bin/ollama`;
const GMAX_BIN = `${INSTALL_ROOT}/node_modules/.bin/gmax`;
const gmaxEnv = {
    ...process.env,
    GMAX_HOME: `${INSTALL_ROOT}/data/grepmax`,
    PATH: `${INSTALL_ROOT}/node/bin:${dirname(process.execPath)}:${process.env.PATH ?? "/usr/bin:/bin"}`,
};
const ollamaEnv = {
    ...process.env,
    HOME: `${INSTALL_ROOT}/data/ollama`,
    OLLAMA_HOST,
    OLLAMA_KEEP_ALIVE: process.env.OLLAMA_KEEP_ALIVE ?? "-1",
    OLLAMA_NO_CLOUD: "1",
    OLLAMA_IGPU_ENABLE: "1",
};

async function ollamaReady() {
    try {
        const response = await fetch(`http://${OLLAMA_HOST}/api/version`, {
            signal: AbortSignal.timeout(3000),
        });
        if (response.ok && typeof (await response.json()).version === "string") return true;
        throw Error(`Expected an Ollama server at ${OLLAMA_HOST}`);
    } catch (error) {
        if (error.cause?.code === "ECONNREFUSED") return false;
        throw error;
    }
}

async function ensureOllama() {
    if (await ollamaReady()) return;

    const logPath = `${ollamaEnv.HOME}/serve.log`;
    const log = await open(logPath, "a", 0o600);
    let child;
    let spawnError;
    try {
        child = spawn(OLLAMA_BIN, ["serve"], {
            env: ollamaEnv, detached: true, stdio: ["ignore", log.fd, log.fd],
        });
        child.once("error", error => { spawnError = error; });
        child.unref();
    } finally {
        await log.close();
    }
    const deadline = Date.now() + 30000;
    do {
        if (spawnError) throw spawnError;
        if (await ollamaReady()) return;
        if (child.exitCode !== null || child.signalCode !== null) break;
        await delay(100);
    } while (Date.now() < deadline);
    throw Error(`Ollama did not become ready at ${OLLAMA_HOST}. See ${logPath}`);
}

const USAGE =
    `
app <prompt> 
    | --think <prompt> 
    | --tool ollama|gmax [args...]

During a prompt, type a correction in the terminal and press Enter to steer the next model turn.
`

const INSTRUCTIONS = [
    'Return command-ready output. Print requested values literally and code directly. Keep reasoning brief.',
    'Use the supplied conversation context to resolve follow-ups.',
    'Use the directory listing for file presence and read_file for contents. Use semantic_search only to locate implementations. Search misses cannot establish file absence.',
    'Use getenv for exported values. For filenames held in exported variables, pass the bare variable name to read_file with from_env=true. Preserve variable references in generated code.',
    'If a lookup fails, use another relevant source or state what could not be verified.',
].join('\n');

let args = process.argv;
const _ = args.shift(); // node
const app_path = args.shift();

if (!args.length) {
    console.error(USAGE)
    exit(-1)
}

/**
 * @type {string | undefined}
 */
let prompt = undefined
let command = undefined
if (args[0].startsWith('--')) {
    command = args[0].replace(/^--/, "")
    args.shift()
} else {
    prompt = args[0]
}

let enable_think = false;

switch (command) {
    case "think":
        enable_think = true;
        prompt = args.shift()
        break
    case "tool": {
        const tool = args.shift();
        let executable;
        let env = { ...process.env };
        if (tool === "ollama") {
            executable = OLLAMA_BIN;
            env = ollamaEnv;
        } else if (tool === "gmax") {
            executable = GMAX_BIN;
            env = gmaxEnv;
        } else {
            console.error(USAGE);
            exit(64);
        }
        const result = spawnSync(executable, args, {
            stdio: "inherit",
            env,
        });
        if (result.error) {
            console.error(result.error.message);
            exit(1);
        }
        if (result.signal) process.kill(process.pid, result.signal);
        exit(result.status ?? 1);
    }
}

if (!prompt) {
    console.error(USAGE);
    exit(64);
}

const model_id = process.env.LLM_MODEL || 'you-qwen3:8b';

// config and setup Pi
function resolvePiPackage(name) {
    try {
        return import.meta.resolve(name);
    } catch (error) {
        if (error.code !== 'ERR_MODULE_NOT_FOUND') throw error;
        return `${INSTALL_ROOT}/node_modules/${name}/dist/index.js`;
    }
}
const { InMemoryCredentialStore } = await import(resolvePiPackage('@earendil-works/pi-ai'));
const { createAgentSession, createExtensionRuntime, createReadToolDefinition, ModelRuntime, SessionManager, SettingsManager } =
    await import(resolvePiPackage('@earendil-works/pi-coding-agent'));
const modelRuntime = await ModelRuntime.create({ credentials: new InMemoryCredentialStore(), modelsPath: null, refreshOnCreate: false });
modelRuntime.registerProvider('local', {
    baseUrl: `http://${OLLAMA_HOST}/v1`, api: 'openai-completions', apiKey: 'ollama',
    models: [{
        id: model_id, name: model_id, reasoning: true, input: ['text'],
        cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 },
        contextWindow: 8192, maxTokens: 8192,
        thinkingLevelMap: { off: 'none' },
        compat: {
            supportsDeveloperRole: false, supportsStore: false,
            // Ollama accepts "none" for Qwen3. Omit effort to use its default thinking mode.
            supportsReasoningEffort: !enable_think,
            maxTokensField: 'max_tokens'
        }
    }],
});

const directoryEntries = [];
try {
    const directory = await opendir(process.cwd());
    for await (const entry of directory) {
        directoryEntries.push(entry.name);
        if (directoryEntries.length === 40) break;
    }
} catch (error) {
    if (error.code !== 'EACCES' && error.code !== 'EPERM') throw error;
}
const projectContext = JSON.stringify({ cwd: process.cwd(), sampleEntries: directoryEntries });

const resourceLoader = {
    getExtensions: () => ({ extensions: [], errors: [], runtime: createExtensionRuntime() }),
    getAgentsFiles: () => ({ agentsFiles: [] }),
    getSkills: () => ({ skills: [], diagnostics: [] }),
    getPrompts: () => ({ prompts: [], diagnostics: [] }),
    getThemes: () => ({ themes: [], diagnostics: [] }),
    getSystemPrompt: () => INSTRUCTIONS + '\nWorking directory: ' + projectContext,
    getSystemPromptSource: () => undefined,
    getAppendSystemPrompt: () => [],
    getAppendSystemPromptSources: () => [],
    extendResources() { },
    async reload() { },
};

const getenv = {
    name: 'getenv',
    label: 'getenv',
    description: 'Read one exported environment variable by name. Returns (unset) if absent.',
    parameters: {
        type: 'object',
        properties: { name: { type: 'string', pattern: '^[A-Za-z_][A-Za-z0-9_]*$' } },
        required: ['name'],
        additionalProperties: false,
    },
    async execute(_id, { name }) {
        const text = Object.hasOwn(process.env, name) ? process.env[name] : '(unset)';
        return { content: [{ type: 'text', text }], details: {} };
    },
};

const reader = createReadToolDefinition(process.cwd());
const readFile = {
    ...reader,
    name: 'read_file',
    label: 'read_file',
    promptGuidelines: ['Use read_file to read a known path.'],
    parameters: {
        ...reader.parameters,
        properties: {
            ...reader.parameters.properties,
            from_env: { type: 'boolean', description: 'Set for a bare environment variable name. Omit for literal filenames.' },
        },
    },
    execute(id, { path, from_env, ...options }, ...context) {
        if (from_env && /^[A-Za-z_][A-Za-z0-9_]*$/.test(path)) {
            if (!Object.hasOwn(process.env, path) || !process.env[path])
                throw Error(`No filename in exported variable ${path}`);
            path = process.env[path];
        }
        return reader.execute(id, { path, ...options }, ...context);
    },
};

const semanticSearch = {
    name: 'semantic_search',
    label: 'semantic_search',
    description: 'Search code by meaning in the current project by default. Returns up to three matches with absolute paths and code excerpts.',
    parameters: {
        type: 'object',
        properties: {
            query: { type: 'string', minLength: 1 },
            indexed_folders: {
                type: 'string', pattern: '^[^/,\\s][^/,]*(/[^/,]+)*/?$',
                description: 'Omit or use "." for the current project. Use project[/subdirectory] for a named target, or "*" for an explicitly global search.',
            },
        },
        required: ['query'],
        additionalProperties: false,
    },
    async execute(_id, { query, indexed_folders }, signal) {
        let scope = {};
        if (indexed_folders === '*') {
            scope = { scope: 'all' };
        } else if (indexed_folders !== undefined && indexed_folders !== '.') {
            const [root, ...parts] = indexed_folders.split('/');
            scope = { root, path: parts.join('/') || '.' };
        }
        const sdk = `${INSTALL_ROOT}/node_modules/@modelcontextprotocol/sdk/dist/esm/client`;
        const { Client } = await import(`${sdk}/index.js`);
        const { StdioClientTransport } = await import(`${sdk}/stdio.js`);
        const client = new Client({ name: 'you', version: '0.1.0' });
        try {
            await client.connect(new StdioClientTransport({
                command: GMAX_BIN, args: ['mcp'],
                env: { ...gmaxEnv, GMAX_MCP_TOOL_PROFILE: 'core' },
            }));
            const result = await client.callTool({
                name: 'semantic_search', arguments: { query, ...scope, detail: 'code', limit: 3 },
            }, undefined, { signal, timeout: 180000 });
            const excerpts = result.content.filter(part => part.type === 'text').map(part => part.text).join('\n');
            if (result.isError) throw Error(excerpts);
            const matches = result.structuredContent?.matches;
            if (!Array.isArray(matches)) throw Error('GrepMax returned no structured search result');
            const text = JSON.stringify({ paths: matches.map(match => match.path), excerpts });
            return { content: [{ type: 'text', text }], details: {} };
        } finally {
            await client.close();
        }
    },
};

async function run() {
    await ensureOllama();
    const { session } = await createAgentSession({
        model: modelRuntime.getModel('local', model_id), modelRuntime, resourceLoader,
        thinkingLevel: enable_think ? 'medium' : 'off', sessionManager: SessionManager.inMemory(process.cwd()),
        settingsManager: SettingsManager.inMemory({ compaction: { enabled: false }, retry: { enabled: false } }),
        tools: [getenv.name, semanticSearch.name, readFile.name], customTools: [getenv, semanticSearch, readFile],
    });
    const terminal = Boolean(process.stderr.isTTY);
    const input = process.stdin.isTTY ? createInterface({
        input: process.stdin, output: process.stderr, terminal, prompt: 'steer> ',
    }) : undefined;
    let editing = false;
    let pendingOutput = '';

    function writeStatus(text) {
        if (editing) pendingOutput += text;
        else process.stderr.write(text);
    }
    function finishEditing() {
        editing = false;
        if (pendingOutput) process.stderr.write(pendingOutput);
        pendingOutput = '';
    }
    function startEditing(_text, key) {
        if (editing || key.ctrl || key.name === 'return' || key.name === 'enter') return;
        editing = true;
        process.stderr.write('\n');
        input.prompt();
    }
    if (input && terminal) {
        process.stdin.prependListener('keypress', startEditing);
        input.on('SIGINT', () => {
            input.close();
            process.kill(process.pid, 'SIGINT');
        });
    }
    input?.on('line', line => {
        finishEditing();
        if (line.trim()) session.steer(line).catch(error => writeStatus(`[steer] ${error.message}\n`));
    });
    input?.on('close', () => {
        process.stdin.removeListener('keypress', startEditing);
        if (editing) process.stderr.write('\n');
        finishEditing();
    });
    let emitted = false;
    let inThinking = false;
    session.subscribe(event => {
        const delta = event.assistantMessageEvent;
        if (enable_think && delta?.type === 'thinking_delta' && delta.delta) {
            if (!inThinking) writeStatus('[thinking] ');
            writeStatus(delta.delta);
            inThinking = true;
            if (delta.delta.trim()) emitted = true;
        } else if (inThinking && delta?.type === 'thinking_end') {
            writeStatus('\n');
            inThinking = false;
        }
        if (event.type === 'tool_execution_end' && !event.isError)
            writeStatus(`[tool] ${event.toolName} OK\n`);
        if (event.type === 'tool_execution_end' && event.isError) {
            writeStatus(`[tool] ${event.toolName} ${event.result.content?.[0]?.text}\n`);
        }
    });
    try {
        const previous = process.env.P;
        prompt = "you, " + prompt;
        await session.prompt(previous ? `Previous message ($P): ${JSON.stringify(previous)}\n\n${prompt}` : prompt);
        const last = session.state.messages.at(-1);
        if (last?.role !== 'assistant' || last.stopReason !== 'stop')
            throw Error(last?.errorMessage || 'Incomplete model response: ' + last?.stopReason);
        if (enable_think && !emitted) throw Error('Model returned no thinking deltas');
        const answer = last.content.filter(part => part.type === 'text').map(part => part.text).join('').trim();
        if (!answer) throw Error('Empty final answer');
        input?.close();
        const prefix = process.stdout.isTTY ? '[final]\n' : '';
        process.stdout.write(prefix + answer + '\n');
    } finally {
        input?.close();
        if (inThinking) writeStatus('\n');
        session.dispose();
    }
}
run().catch(error => { console.error('llm:', error.message); process.exitCode = 1; });
