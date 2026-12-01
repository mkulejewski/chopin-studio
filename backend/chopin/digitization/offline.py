"""Linux worker entry point. Forbid socket creation, then replace this process."""

import ctypes
import errno
import os
import resource
import sys


def main():
    lib = ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = ctypes.c_void_p
    ctx = ctypes.c_void_p(lib.seccomp_init(0x7FFF0000))  # SCMP_ACT_ALLOW
    if not ctx:
        raise RuntimeError("Cannot initialize offline engine policy")
    # Deny new network connections, including through a proxy. Local file IO is sufficient.
    for name in (b"connect", b"sendto", b"sendmsg", b"sendmmsg", b"io_uring_setup"):
        number = lib.seccomp_syscall_resolve_name(name)
        if number >= 0 and lib.seccomp_rule_add(ctx, 0x50000 | errno.EPERM, number, 0):
            raise RuntimeError("Cannot install offline engine policy")
    if lib.seccomp_load(ctx):
        raise RuntimeError("Cannot activate offline engine policy")
    lib.seccomp_release(ctx)
    resource.setrlimit(resource.RLIMIT_FSIZE, (512 << 20, 512 << 20))
    os.execv(sys.argv[1], sys.argv[1:])


if __name__ == "__main__":
    main()
