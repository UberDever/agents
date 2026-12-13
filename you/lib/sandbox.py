"""Trusted bootstrap. Run only inside Bubblewrap."""
import ctypes as c
import resource
import sys

for kind, limit in (
    (resource.RLIMIT_AS, 256 << 20), (resource.RLIMIT_CPU, 5),
    (resource.RLIMIT_FSIZE, 32 << 20), (resource.RLIMIT_NOFILE, 64),
    (resource.RLIMIT_CORE, 0),
):
    resource.setrlimit(kind, (limit, limit))

# Allow one interpreter only. Default EPERM also denies sockets and exec.
lib = c.CDLL("libseccomp.so.2")
lib.seccomp_init.restype = c.c_void_p
ctx = c.c_void_p(lib.seccomp_init(0x00050001))
if not ctx:
    raise RuntimeError("seccomp initialization failed")
for name in b"""
read write readv writev close lseek pread64 pwrite64 fstat newfstatat statx
openat access faccessat getdents64 readlink readlinkat getcwd chdir fchdir
mkdir mkdirat rmdir unlink unlinkat rename renameat renameat2 ftruncate
fsync fdatasync fcntl ioctl dup dup2 dup3
brk mmap mprotect munmap mremap madvise futex
rt_sigaction rt_sigprocmask rt_sigreturn sigaltstack
getpid gettid getuid geteuid getgid getegid uname getrandom
clock_gettime clock_nanosleep nanosleep gettimeofday getrusage times
exit exit_group
""".split():
    nr = lib.seccomp_syscall_resolve_name(name)
    if nr < 0 or lib.seccomp_rule_add(ctx, 0x7fff0000, nr, 0):
        raise RuntimeError(f"seccomp rule failed: {name!r}")
if lib.seccomp_load(ctx):
    raise RuntimeError("seccomp installation failed")
lib.seccomp_release(ctx)
exec(compile(sys.stdin.read(), "<python>", "exec"), {"__name__": "__main__"})
