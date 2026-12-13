import { spawnSync } from 'node:child_process';

const python = /^(python3?|py)$/i;

export function commandPrompt(language) {
    if (python.test(language)) {
        return 'Return only a standalone Python 3 program. Use relative paths and the standard library. '
            + 'Read the requested inputs and compute the answer. Print only the requested output. '
            + 'If asked for a shell command, print it without executing it.';
    }
    return 'Return only runnable Bash. No prose or Markdown. '
        + "For Python, use one python3 <<'EOF' block ending with EOF on its own line."
        + (language ? ' Use ' + language + '.' : '');
}

function checkSyntax(bin, args, input) {
    const result = spawnSync(bin, args, { input, env: {}, encoding: 'utf8', timeout: 3000 });
    if (result.status !== 0 || (bin === '/bin/bash' && result.stderr)) throw Error('Generated script failed validation: ' +
        (result.error?.message || result.stderr.trim().split('\n').at(-1)));
}

export function asBash(answer, language) {
    answer = answer.replace(/\r\n/g, '\n');
    const fence = /^```([^\n]*)\n([\s\S]*?)\n```$/.exec(answer);
    const body = (fence?.[2] ?? answer).trim();
    if (!body || body.includes('\0') || /^```/m.test(body)) throw Error('Expected one script');
    const block = /^python3?[ \t]*<<[ \t]*(['"]?)(\w+)\1\n([\s\S]+)\n\2$/.exec(body);
    if (block || python.test(language) || python.test(fence?.[1].trim())) {
        const source = block?.[3] ?? body;
        checkSyntax('/usr/bin/python3', ['-ISB', '-c', `import ast, sys
tree = ast.parse(sys.stdin.read())
compile(tree, "<script>", "exec")
if not tree.body or all(isinstance(s, ast.Expr) and isinstance(s.value, (ast.Name, ast.Attribute, ast.Constant)) for s in tree.body):
    sys.exit("Expected a Python program, got a bare answer")`], source);
        const lines = new Set(source.split('\n'));
        let end = 'EOF';
        while (lines.has(end)) end += '_';
        return `python3 <<'${end}'\n${source}\n${end}`;
    }
    checkSyntax('/bin/bash', ['--noprofile', '--norc', '-n'], body);
    return body;
}
