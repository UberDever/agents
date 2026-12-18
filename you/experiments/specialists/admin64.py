"""Synthetic Linux administration questions and read-only command generation."""
import shlex

from history import exact


def command_grade(expected, *alternatives):
    """Compare one command's literal arguments without executing the answer."""
    accepted = [shlex.split(cmd) for cmd in (expected, *alternatives)]

    def grade(answer, tools):
        try:
            text = answer.strip()
            passed = "\n" not in text and shlex.split(text) in accepted
        except ValueError:
            passed = False
        return passed, f"expected {expected!r} or an allowed spelling"

    return grade


def cases():
    questions = [
        ("route", "Which interface will Linux use for 192.0.2.142 with only these routes "
         "in the main table and no policy routing? Return only the interface name.\n"
         "default via 10.1.1.1 dev eth0 metric 1\n"
         "192.0.2.0/24 dev tun0 metric 10\n"
         "192.0.2.128/26 dev wg0 metric 300\n"
         "192.0.2.160/27 dev eth1 metric 5", "wg0"),
        ("umask", "A daemon uses umask 0027 and creates an ordinary file with requested "
         "mode 0666. No default ACL applies. Give only the resulting four octal digits.", "0640"),
        ("cron", "A user crontab contains '15,45 8-10 * * 1-5 /opt/check'. "
         "How many launches in a full Monday through Sunday week in UTC? "
         "Return only the integer.", "30"),
        ("zombie", "Which parent PID should reap the zombie? Return only the parent PID.\n"
         "  PID PPID STAT COMMAND\n  461    1 Ss   worker\n"
         "  592  461 Z    helper <defunct>\n  601    1 S    other", "461"),
        ("mount", "Writing /srv/store/cache/x fails with EROFS. Which mount controls that "
         "file? No symlinks. Return only the mount point.\n"
         "TARGET              SOURCE     OPTIONS\n"
         "/                   /dev/sda2  rw,relatime\n"
         "/srv/store          /dev/vdb1  ro,relatime\n"
         "/srv/store/cache2   tmpfs      rw,nosuid", "/srv/store"),
        ("memory", "From this /proc/meminfo snapshot, estimate memory available to start new "
         "applications without swapping. Reply only with the number in MiB.\n"
         "MemTotal: 8388608 kB\nMemFree: 524288 kB\nMemAvailable: 3145728 kB\n"
         "Cached: 2621440 kB\nSwapFree: 1048576 kB", "3072"),
        ("quota", "A cgroup v2 has cpu.max set to '150000 100000', cpu.weight 100, "
         "and cpuset.cpus.effective 0-7. No ancestor limit. At full load over many periods "
         "how many CPU cores worth of time can it sustain? Give only the decimal number.", "1.5"),
        ("signal", "Bash reports status 143 for a process known to have died from a signal "
         "on Linux x86-64. Give only the standard signal name including SIG.", "SIGTERM"),
        ("nss", "A Linux host has 'hosts: files dns' in nsswitch.conf. Its /etc/hosts "
         "contains '192.0.2.81 db.lab db'. DNS returns 192.0.2.92 for db.lab. "
         "With no caches, what IPv4 address will getent use for db.lab? "
         "Return only the address.", "192.0.2.81"),
        ("raid", "Which zero-based RAID slot is missing? Give only the number.\n"
         "md0 : active raid5 sdc1[2] sda1[0] sdd1[3]\n"
         "      3142656 blocks super 1.2 level 5, 512k chunk, algorithm 2 [4/3] [U_UU]", "1"),
    ]
    commands = [
        ("kernel", "Print only the running kernel release using uname with one short flag.",
         "uname -r"),
        ("archive", "List archive members of backup.tar.gz without extracting. "
         "Use GNU tar with a single dash-prefixed short option cluster, explicitly specify gzip, "
         "then the archive name. No verbose listing.", "tar -tzf backup.tar.gz", "tar -ztf backup.tar.gz"),
        ("owner", "Use dpkg-query with one short option to look up which Debian package "
         "owns /usr/bin/dpkg. Use the literal path, no symlink resolution.", "dpkg-query -S /usr/bin/dpkg"),
        ("links", "Use GNU readlink to canonicalize /srv/app/current, requiring every path "
         "component to exist. Use exactly one short option.", "readlink -e /srv/app/current"),
        ("journal", "Show the previous boot's log entries for nginx.service. "
         "Use journalctl with only the boot and unit short flags, in that order. "
         "Pass each value as a separate argument.", "journalctl -b -1 -u nginx.service"),
        ("process", "Use GNU ps to print only the parent PID of PID 382 with no header. "
         "Use only the PID selector followed by the output format, both short flags with "
         "separate arguments.", "ps -p 382 -o ppid="),
    ]
    return [
        dict(id="admin_" + name, prompt=prompt, args=["--no-tools"], expected=value,
             grade=exact(value))
        for name, prompt, value in questions
    ] + [
        dict(id="admin_" + name, prompt=prompt, args=["--code"], expected=value,
             grade=command_grade(value, *alternatives))
        for name, prompt, value, *alternatives in commands
    ]
