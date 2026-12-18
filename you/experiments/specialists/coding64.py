"""Short code-reading and repair tasks. Grade text only, never run model output."""
import re

from programming import source


def task(name, prompt, expected, *alternatives):
    def tokens(text):
        # Ignore layout outside quoted strings, and an optional final semicolon.
        return re.findall(r'''"[^"]*"|'[^']*'|\w+|[^\s]''', text.strip().removesuffix(";"))

    accepted = [tokens(text) for text in (expected, *alternatives)]

    def grade(answer, tools):
        actual = source(answer).strip("`")
        return tokens(actual) in accepted, f"expected {expected!r}"

    return dict(id="code_" + name, args=["--no-tools"], expected=expected,
                prompt=prompt, grade=grade)


def cases():
    return [
        task("go_append", "What does this Go snippet print? Give only the output.\n"
             "a := []int{1,2,3}\nb := append(a[:1], 9)\nfmt.Println(a[1], len(b))", "9 2"),
        task("go_defer", "In Go what integer does f() return? Just the integer.\n"
             "func f() (n int) { defer func() { n *= 2 }(); return 7 }", "14"),
        task("go_map", "Go map m has string keys. Retrieve key \"port\" and detect its presence "
             "in one short variable declaration with variables v and ok. Output just that line.",
             'v, ok := m["port"]'),
        task("go_timeout", "Go has imports context and time. Derive a context from parent with "
             "a 250 millisecond timeout using context.WithTimeout. Use := to name the results "
             "ctx and cancel, then defer cancellation. Return just those two statements.",
             "ctx, cancel := context.WithTimeout(parent, 250*time.Millisecond)\ndefer cancel()",
             "ctx, cancel := context.WithTimeout(parent, time.Millisecond*250)\ndefer cancel()"),
        task("lua_returns", "What two values does Lua 5.4 print? Give only the numbers in order.\n"
             "local function f() return 7,8,9 end\nlocal a,b,c=f(),f()\nprint(b,c)", "7 8"),
        task("lua_sub", 'Lua 5.4 prints what here? Return just the printed text.\n'
             'print(string.sub("release.tar.gz", -6, -4))', "tar"),
        task("lua_dot", "In Lua, replace every literal dot in s with an underscore. "
             "Use string.gsub with a percent escape and double quotes. Output the call only.",
             'string.gsub(s, "%.", "_")'),
        task("py_alias", "Python 3 prints what? Give only the output.\n"
             "a = [[0] * 2] * 3\na[1][0] = 4\nprint(sum(map(sum, a)))", "12"),
        task("py_default", "Python 3 prints what? Output only the numbers in order.\n"
             "def add(x, buf=[]):\n    buf.append(x)\n    return len(buf)\n"
             "print(add(1), add(2, []), add(3))", "1 1 2"),
        task("py_closure", "Fix Python late binding in funcs = [lambda: i for i in range(4)] "
             "by adding a default parameter named i. Output only the corrected assignment.",
             "funcs = [lambda i=i: i for i in range(4)]",
             "funcs = [(lambda i=i: i) for i in range(4)]"),
        task("py_sort", "Give only a Python sorted call for rows, sorting by descending numeric "
             "score then ascending name. Use lambda r, tuple key, unary minus and double-quoted dict keys.",
             'sorted(rows, key=lambda r: (-r["score"], r["name"]))'),
        task("js_closure", "JavaScript prints what? Reply only with the output.\n"
             "const jobs = []; for (var i = 0; i < 3; i++) jobs.push(() => i);\n"
             "console.log(jobs.map(f => f()).join('-'));", "3-3-3"),
        task("js_port", "JavaScript config may be null. Return config.server.port when set, "
             "including zero. Either nested property can be missing. Default to 8080. "
             "Use optional chaining, dot notation and nullish coalescing. Expression only.",
             "config?.server?.port ?? 8080", "(config?.server?.port) ?? 8080"),
        task("c_size", "In C17, what numbers print in order? Output numbers only.\n"
             r'char s[] = "ab\0cd"; printf("%zu %zu", sizeof s, strlen(s));', "6 2"),
        task("c_alloc", "In C17 allocate n uninitialized elements for p with malloc and "
             "sizeof *p. Use no casts and declare p as pointer to struct item in that line. "
             "Return only the declaration.", "struct item *p = malloc(n * sizeof *p);",
             "struct item *p = malloc(n * sizeof(*p));", "struct item *p = malloc(sizeof *p * n);",
             "struct item *p = malloc(sizeof(*p) * n);"),
        task("rust_borrow", "In Rust fix the move so s stays usable afterwards. Borrow s without "
             "cloning and use a string slice parameter. Output just the corrected two lines.\n"
             "fn size(x: String) -> usize { x.len() }\nlet n = size(s);",
             "fn size(x: &str) -> usize { x.len() }\nlet n = size(&s);",
             "fn size(x: &str) -> usize { x.len() }\nlet n = size(s.as_str());"),
    ]
