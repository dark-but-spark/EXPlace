"""Run a subprocess-isolated call and report a crash instead of dying.

OpenTimer (the ``timing_cpp`` extension used by DREAMPlace) can segfault while it
builds the RC tree for a pathological placement. A SIGSEGV cannot be caught in
Python, so the only way to keep an RL run alive is to let the call die in a
**child process** and treat that as "this evaluation is unavailable".

Typical use (see ``ProblemInstance.evaluate_timing``)::

    try:
        tns, wns = run_isolated(lambda: timing_call(pos_cpu), timeout_s=300)
    except OpenTimerCrash as error:
        ...   # mark this evaluation invalid, keep training

Design notes
------------
* ``os.fork`` is used instead of ``multiprocessing`` so the callable can close
  over the OpenTimer handle without pickling it. The callable must stay on the
  CPU (it must not touch CUDA after the fork: the parent already initialised
  the CUDA context).
* The child writes ``struct.pack("dd", tns, wns)`` and exits 0 on success. Any
  other exit path -- signal, non-zero status, timeout, short/garbage payload,
  non-finite numbers -- becomes ``OpenTimerCrash``.
* ``OPENTIMER_SIMULATE_CRASH=1`` makes the child exit with 139 (SIGSEGV-like) so
  the recovery path can be tested without a real crash.

MEASURED RESULT (2026-11-30, EXPlace + DREAMPlace + OpenTimer, CUDA initialised)
------------------------------------------------------------------------------
* Crash path: works. With ``OPENTIMER_SIMULATE_CRASH=1`` the run keeps going and
  every evaluation is recorded as ``valid=0, opentimer_signal:11``.
* Normal path: **hangs**. After ``fork()`` from a process that already holds a
  CUDA context and OpenMP threads, the OpenTimer call inside the child never
  returns (observed ``opentimer_timeout:120s`` on every evaluation), so enabling
  ``opentimer_isolated`` turns *all* evaluations invalid.

=> This helper is kept for reference/experiments only. Do **not** enable
``opentimer_isolated`` for production runs. Practical mitigations instead:
  1. treat the crashing (config, seed) pair as unrunnable and use another seed;
  2. run with ``async_evaluation: 1`` so the evaluation lives in a Ray actor
     (separate process) -- a crash there is a catchable exception, not a core dump;
  3. longer term: a dedicated evaluator process with restart (QUEUE P1).
"""

import math
import os
import select
import struct
import time

PAYLOAD_SIZE = 16                     # two float64
CRASH_ENV = "OPENTIMER_SIMULATE_CRASH"
DEFAULT_TIMEOUT_S = 300.0


class OpenTimerCrash(RuntimeError):
    """The isolated timing evaluation failed; the caller should skip this eval."""


def _child_entry(call, write_fd):
    try:
        if os.environ.get(CRASH_ENV) == "1":
            os._exit(139)             # emulate SIGSEGV
        result = call()
        tns, wns = float(result[0]), float(result[1])
        os.write(write_fd, struct.pack("dd", tns, wns))
        os.close(write_fd)
        os._exit(0)
    except BaseException:             # noqa: BLE001 - the child must never return
        os._exit(70)


def run_isolated(call, timeout_s=DEFAULT_TIMEOUT_S, poll_s=0.5):
    """Return ``call()[0:2]`` computed in a forked child.

    Raises :class:`OpenTimerCrash` if the child crashes, times out, or returns
    something that is not two finite floats.
    """
    if not hasattr(os, "fork"):          # Windows: no fork -> run in-process
        tns, wns = call()
        tns, wns = float(tns), float(wns)
        if not (math.isfinite(tns) and math.isfinite(wns)):
            raise OpenTimerCrash("opentimer_non_finite")
        return tns, wns

    read_fd, write_fd = os.pipe()
    pid = os.fork()
    if pid == 0:                                   # ---- child
        os.close(read_fd)
        _child_entry(call, write_fd)
        os._exit(70)                               # not reachable

    # ---- parent
    os.close(write_fd)
    chunks = b""
    deadline = time.time() + max(float(timeout_s), 1.0)
    timed_out = False
    try:
        while len(chunks) < PAYLOAD_SIZE:
            remaining = deadline - time.time()
            if remaining <= 0:
                timed_out = True
                break
            ready, _, _ = select.select([read_fd], [], [], min(poll_s, remaining))
            if not ready:
                continue
            try:
                data = os.read(read_fd, PAYLOAD_SIZE - len(chunks))
            except OSError:
                break
            if not data:
                break
            chunks += data
    finally:
        os.close(read_fd)

    if timed_out:
        try:
            os.kill(pid, 9)
        except OSError:
            pass
        os.waitpid(pid, 0)
        raise OpenTimerCrash(f"opentimer_timeout:{timeout_s}s")

    _, status = os.waitpid(pid, 0)
    if len(chunks) == PAYLOAD_SIZE and os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0:
        tns, wns = struct.unpack("dd", chunks)
        if math.isfinite(tns) and math.isfinite(wns):
            return tns, wns
        raise OpenTimerCrash("opentimer_non_finite")
    if os.WIFSIGNALED(status):
        raise OpenTimerCrash(f"opentimer_signal:{os.WTERMSIG(status)}")
    if os.WIFEXITED(status) and os.WEXITSTATUS(status) == 139:
        raise OpenTimerCrash("opentimer_signal:11")
    code = os.WEXITSTATUS(status) if os.WIFEXITED(status) else "unknown"
    raise OpenTimerCrash(f"opentimer_exit:{code}")
