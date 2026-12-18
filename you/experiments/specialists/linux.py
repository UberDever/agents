"""Small Linux diagnoses with fixed evidence and three live read-only lookups."""
import subprocess

from history import exact


def cases(round_number):
    second = round_number == 2
    parent, child = ("r-x", "---") if second else ("---", "r-x")
    entries = ("drwxr-x" + parent + " root root /srv\n"
               "drwxr-x" + child + " root root /srv/apps\n"
               "-rw-r--r-- root root /srv/apps/status")
    perm = ("User sam (groups: staff only) cannot read /srv/apps/status. "
            "No ACLs, only ordinary permissions. Which single directory blocks traversal? "
            "Reply only with its absolute path.\n" + entries)
    blocks, inodes = (100, 26) if second else (43, 100)
    disk = ("Creating a small file under /data gives ENOSPC. Based on these two outputs, "
            "which resource is exhausted? Reply only blocks or inodes.\n"
            "$ df -h /data\nFilesystem Size Used Avail Use% Mounted on\n"
            f"/dev/vdb1 100G {blocks}G {100-blocks}G {blocks}% /data\n"
            "$ df -i /data\nFilesystem Inodes IUsed IFree IUse% Mounted on\n"
            f"/dev/vdb1 10000 {inodes*100} {10000-inodes*100} {inodes}% /data")
    address = "127.0.0.1" if second else "192.0.2.10"
    port = (f"Using only this ss output, which PID is listening on {address}:8010? "
            "Return only the PID.\n"
            'ESTAB  0 0   127.0.0.1:49322 127.0.0.1:8010 users:(("curl",pid=217,fd=4))\n'
            'LISTEN 0 128 127.0.0.1:8010 0.0.0.0:* users:(("api",pid=3862,fd=9))\n'
            'LISTEN 0 128 192.0.2.10:8010 0.0.0.0:* users:(("proxy",pid=871,fd=6))')
    simple = [
        ("permissions", perm, "/srv/apps" if second else "/srv"),
        ("disk", disk, "blocks" if second else "inodes"),
        ("listener", port, "3862" if second else "871"),
    ]
    tests = [dict(id=name, prompt=prompt, args=["--no-tools"], grade=exact(expected))
             for name, prompt, expected in simple]

    program = "sed" if second else "tar"
    page = subprocess.check_output(["man", "-w", "--", program], text=True).strip()
    needle = "73" if second else "42"
    lines = ["value 42", "73x", "four", "4200", "73 73", "0", "142", "x73"]
    config = ["# port=5011", "port=7341", "# port=5000"]
    if second:
        config = ["# port=6082", "# port=6120", "port=6093"]
    tests.extend([
        dict(id="grep", prompt=f"Grep report.txt for the literal string '{needle}'. "
             "Return only matching line numbers once each in ascending order, separated by spaces.",
             files={"report.txt": "\n".join(lines) + "\n"},
             requires=["grep"], grade=exact("2 5 8" if second else "1 4 7")),
        dict(id="docs", prompt=f"Locate the installed man page file for {program} on this machine "
             "using the docs tool. Return only its absolute path.",
             requires=["docs"], page=page, grade=exact(page)),
        dict(id="config", prompt="Inspect server.conf in the current directory. "
             "What is the active port, ignoring comments? Return only the number.",
             files={"server.conf": "\n".join(config) + "\n", "server.conf.old": "port=7200\n"},
             requires=["grep", "python"], grade=exact("6093" if second else "7341")),
    ])
    return tests
