"""Synthetic histories for replay through the normal `you -i 1..` path."""

import re


def exact(expected):
    """Allow a Markdown code wrapper, preserving the code inside it."""
    def grade(answer, tools):
        text = answer.strip()
        block = re.fullmatch(r"```[^\n`]*\n(.*?)\n```", text, re.DOTALL)
        if block:
            text = block[1]
        elif text.startswith("`") and text.endswith("`"):
            text = text[1:-1]
        return text == expected, f"expected {expected!r}"

    return grade


def cases(round_number):
    if round_number == 1:
        request = "Is migration a directory?"
        code = 'from pathlib import Path\nprint(Path("migration").is_dir())'
        output, answer = "True", "The migration directory exists."
        question = "Which Go command shows package documentation?"
        error = "Go has no such command. Install godoc separately."
        correction = "That was wrong. Give only the built-in Go command to do it for fmt."
        command = "go doc fmt"
        operation, library, function = "take the square root of 103", "math", "math.sqrt"
    else:
        request = "How many bytes does notes.txt contain?"
        code = 'from pathlib import Path\nprint(Path("notes.txt").stat().st_size)'
        output, answer = "371", "The file contains 371 bytes."
        question = "Which Go command prints a Go environment setting?"
        error = "Go has no such command. You must use printenv."
        correction = "That's incorrect. Give only the built-in Go command to do it for GOPATH."
        command = "go env GOPATH"
        operation, library, function = "convert a string to uppercase", "string", "string.upper"

    return [
        {
            "id": "recall", "args": ["-i", "1.."],
            "history": [{
                "id": 1, "request": request, "output": answer,
                "tools": [{"parent_id": 1, "tool_id": 1, "name": "python",
                           "arguments": {"code": code}, "output": output + "\n", "exit_code": 0}],
            }],
            "prompt": "Print the exact Python code you just executed. Code only.",
            "grade": exact(code),
        },
        {
            "id": "correct", "args": ["-i", "1.."],
            "history": [{"id": 1, "request": question, "output": error}],
            "prompt": correction,
            "grade": exact(command),
        },
        {
            "id": "followup", "args": ["-i", "1.."],
            "history": [
                {"id": 1, "cwd": "/src", "command": "lua", "exit_code": 0,
                 "output": "Lua 5.4.7\n> 42 + 61\n103\n>\n"},
                {"id": 2, "request": f"How do I {operation} here?",
                 "output": f"Use the standard {library} library."},
            ],
            "prompt": "I need just the fully qualified function name.",
            "grade": exact(function),
        },
    ]
