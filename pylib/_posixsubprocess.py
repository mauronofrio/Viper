"""Starts a program on Linux, for subprocess."""
import os

import _proc


def _bytes(x):
    r = os.fsencode(x)
    if b"\0" in r:
        raise ValueError("embedded null byte")
    return r


def fork_exec(args, executable_list, close_fds, pass_fds, cwd, env_list, p2cread, p2cwrite, c2pread, c2pwrite, errread, errwrite, errpipe_read, errpipe_write,
              restore_signals, call_setsid, pgid_to_set, gid, extra_groups, uid, child_umask, preexec_fn, allow_vfork, /):
    if close_fds and errpipe_write < 3:
        raise ValueError("errpipe_write must be >= 3")
    if env_list is None:
        env_list = [os.fsencode(k) + b"=" + os.fsencode(v) for k, v in os.environ.items()]      # with the changes made by the program
    return _proc.fork_exec([_bytes(x) for x in args], [_bytes(x) for x in executable_list], bool(close_fds), list(pass_fds), None if cwd is None else _bytes(cwd), [_bytes(x) for x in env_list],
                           [p2cread, p2cwrite, c2pread, c2pwrite, errread, errwrite, errpipe_read, errpipe_write], bool(restore_signals), bool(call_setsid), pgid_to_set,
                           gid, None if extra_groups is None else list(extra_groups), uid, child_umask, preexec_fn)
