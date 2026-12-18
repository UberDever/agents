"""Fresh read-only tool tasks with fixture-specific evidence requirements."""
import hashlib
import shutil

from history import exact


def lookup(name, prompt, expected, proof, files=None, **extra):
    # For each required tool, verify a successful result containing the
    # fixture-specific evidence. Calls can arrive in either order.
    def supported(calls):
        for tool, fragments in proof.items():
            text = "\n".join(c["output"] for c in calls
                             if c["name"] == tool and c["exit_code"] == 0)
            if not all(s in text for s in fragments):
                return False
        return True

    return dict(id="lookup_" + name, prompt=prompt, files=files or {}, expected=expected,
                grade=exact(expected), proof=supported, **extra)


def cases():
    tool_path = shutil.which("sha256sum", path="/usr/bin:/bin")
    payload = "alpha\nbeta\n42\n"
    digest = hashlib.sha256(payload.encode()).hexdigest()[:12]
    return [
        lookup("binary", "Which executable path is used for sha256sum on my PATH? "
               "Check with which. Reply with the absolute path only.",
               tool_path, {"which": [tool_path]}),
        lookup("manual", "Consult man tail. Which two long options together are equivalent "
               "to -F? Return only the two options in manual order separated by one space.",
               "--follow=name --retry", {"man": ["--follow=name --retry"]}),
        lookup("width", "Use man wc. Which long option prints the maximum display width? "
               "Return only the long option, including both dashes.",
               "--max-line-length", {"man": ["--max-line-length"]}),
        lookup("export", "Use getenv to read the exported variable QUEUE_LABEL. "
               "Return just its exact value including spaces.", "violet batch 7",
               {"getenv": ["violet batch 7"]}, env={"QUEUE_LABEL": "violet batch 7"}),
        lookup("literal", "Grep audit.log for the literal string a.b[0]. "
               "Return only the ticket ID on that line.", "KX-17", {"grep": ["a.b[0]", "KX-17"]},
               {"audit.log": "KX-81 axb0\nKX-17 a.b[0]\nKX-39 a.b0\n"}),
        lookup("selector", "Grep events.log for request id=91 and report only its final "
               "state in file order. Ignore other IDs.", "dropped", {"grep": ["id=91 state=dropped"]},
               {"events.log": "id=91 state=queued\nid=91 state=dropped\nid=910 state=sent\n"}),
        lookup("suffix", "Grep only *.ini files under settings for theme=. "
               "Return the theme value only.", "cobalt", {"grep": ["theme=cobalt"]},
               {"settings/base.ini": "theme=cobalt\n", "settings/base.ini.old": "theme=cyan\n",
                "settings/notes": "theme=gray\n"}),
        lookup("search", "Use the find tool under the current directory to locate the only "
               "file ending in .proto. Return only its relative path without ./.",
               "api/v3/wire.proto", {"find": ["wire.proto"]},
               {"api/v3/wire.proto": "syntax = \"proto3\";\n", "api/old.proto.bak": ""}),
        lookup("listing", "Use ls on releases. Which directory name has the largest numeric "
               "build suffix? Return the name only, without a trailing slash.", "build-103",
               {"ls": ["build-9", "build-82", "build-103"]},
               {f"releases/build-{n}/VERSION": str(n) for n in (82, 9, 103)}),
        lookup("owner", "Use grep to look up the team for worker-7 in hosts.txt and "
               "the on-call alias for that team in owners.txt. Return only the alias.",
               "relay-b", {"grep": ["worker-7 blue", "blue relay-b"]},
               {"hosts.txt": "worker-1 green\nworker-7 blue\nworker-70 green\n",
                "owners.txt": "green relay-g\nblue relay-b\n"}, args=["--tools"]),
        lookup("csv", "Use Python to read jobs.csv. Sum the seconds column of rows whose "
               "status is done. Print and return only the decimal total.", "83", {"python": ["83"]},
               {"jobs.csv": 'label,status,seconds\n"docs, html",done,46\napi,failed,90\nunit,done,37\n'}),
        lookup("json", "Use Python to read pool.json. Among enabled nodes, print and return "
               "only the name of the one with the smallest numeric latency.", "quay",
               {"python": ["quay"]},
               {"pool.json": '[{"name":"bow","enabled":false,"latency":1},'
                             '{"name":"pier","enabled":true,"latency":11},'
                             '{"name":"quay","enabled":true,"latency":8}]'}),
        lookup("digest", "Use Python to hash the raw bytes of seed.txt with SHA-256. "
               "Print and return only the first 12 lowercase hex digits.", digest,
               {"python": [digest]}, {"seed.txt": payload}),
        lookup("duplicates", "Use Python to read ids.txt. Strip whitespace, ignore case and "
               "empty lines. Which ID occurs exactly twice? Print and return just that lowercase ID.",
               "prism", {"python": ["prism"]}, {"ids.txt": "Zen\n PRISM\nzen\n\nflux\nprism \nZEN\n"}),
        lookup("diff", "Use Python to read before.txt and after.txt. Which single line is "
               "present in before.txt and absent in after.txt? Print and return only that line.",
               "ember", {"python": ["ember"]},
               {"before.txt": "owl\nember\nreef\n", "after.txt": "reef\nowl\nvine\n"}),
        lookup("two_sources", "Use getenv to read ACTIVE_ZONE and grep zones.txt for the "
               "endpoint of that zone. Reply with only the hostname.", "lake.internal",
               {"getenv": ["east-3"], "grep": ["east-3 lake.internal"]},
               {"zones.txt": "east-1 hill.internal\neast-3 lake.internal\nwest-3 wave.internal\n"},
               env={"ACTIVE_ZONE": "east-3"}, args=["--tools"]),
    ]
