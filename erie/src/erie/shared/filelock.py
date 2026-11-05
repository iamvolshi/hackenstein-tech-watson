"""Cross-process exclusive lock for first-party file stores.

OCME 013's invariant — a successful save must not silently delete another
successfully persisted, non-conflicting record written by another
repository instance — cannot hold for stores that rewrite a whole JSON
document from constructor-time memory, unless writers serialize on
something every independent instance agrees on.  The only thing two
repository instances necessarily share is the store file itself, so
coordination uses an exclusive lock file beside it:

  lock current durable state → reconcile → stage → atomic replace

The mechanism is deliberately minimal:

- ``msvcrt.locking`` on Windows, ``fcntl.flock`` on POSIX — exclusive,
  kernel-mediated, no spins on busy hardware, no sleeps outside the
  bounded poll;
- a bounded **blocking** acquire with a deadline, so a wedged holder
  fails loudly instead of hanging a caller forever;
- the lock is released by closing the handle (in a ``finally``), so a
  process that dies mid-save releases it — no orphaned locks;
- a saved-then-released lock file that remains on disk is inert — the
  next acquirer re-opens (and re-creates) it.  A stale lock *file*
  never blocks anyone.

This is repository-local coordination, not a concurrency framework.
"""

from __future__ import annotations

import os
import sys
import time
from contextlib import contextmanager, suppress
from typing import TYPE_CHECKING, Iterator

_WIN = sys.platform == "win32"

if TYPE_CHECKING:
    from pathlib import Path

__all__ = ["LockTimeoutError", "exclusive_file_lock"]

# Deadline for acquiring the exclusive lock.  Writers inside the lock do
# short, bounded work (serialize + replace one JSON document), so a
# healthy contender waits milliseconds.  Generous but finite.
_LOCK_DEADLINE_SECONDS = 30.0

# Poll interval while waiting for the lock: short enough that a
# contended save waits milliseconds, bounded enough to fail loudly.
_POLL_INTERVAL = 0.005

# A bounded, deterministic retry for one narrow transient: even with
# publication serialized by the lock, Windows can refuse ``os.replace``
# when another *reader* (which never takes the lock) still holds the
# destination open mid-read.  Only that is retried; every other failure
# propagates immediately.
_RETRY_COUNT = 4
_RETRY_BASE_DELAY = 0.01


class LockTimeoutError(TimeoutError):
    """A writer waited past the deadline for the exclusive store lock."""


def _try_lock(handle: int) -> bool:
    """One non-blocking exclusive-lock attempt on ``handle`` byte 0."""
    if sys.platform == "win32":
        import msvcrt

        try:
            msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False
    else:
        import fcntl  # POSIX only; typeshed exposes it per-platform

        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False


def _unlock(handle: int) -> None:
    if sys.platform == "win32":
        import msvcrt

        with suppress(OSError):
            msvcrt.locking(handle, msvcrt.LK_UNLCK, 1)
        return
    import fcntl  # POSIX only; typeshed exposes it per-platform

    with suppress(OSError):
        fcntl.flock(handle, fcntl.LOCK_UN)


def _retryable(exc: OSError) -> bool:
    """The one transient ``os.replace`` collision worth retrying.

    Windows reports a replace refused because another handle still has
    the destination open as ``PermissionError`` (``WinError 5``).  POSIX
    replaces do not fail for this reason, so nothing is retried there.
    """
    return os.name == "nt" and isinstance(exc, PermissionError)


def _replace_with_bounded_retry(source: "Path", destination: "Path") -> None:
    last: OSError | None = None
    for attempt in range(_RETRY_COUNT):
        try:
            os.replace(source, destination)
            return
        except OSError as exc:
            if not _retryable(exc):
                raise
            last = exc
            time.sleep(_RETRY_BASE_DELAY * (2**attempt))  # 10/20/40ms
    raise last if last is not None else AssertionError("unreachable")  # pragma: no cover


@contextmanager
def exclusive_file_lock(path: "Path") -> Iterator[None]:
    """Hold an exclusive cross-process lock on ``path``'s first byte.

    Creates ``path`` (with its parent directories) if missing.  The lock
    file itself is never written to or deleted: a surviving empty lock
    file is inert and never blocks a later acquirer.  Nested acquisition
    from one process raises the OS conflict immediately (verified: a
    second exclusive lock on the same path conflicts even across
    handles within one process on Windows).
    """
    deadline = time.monotonic() + _LOCK_DEADLINE_SECONDS
    handle = os.open(str(path), os.O_CREAT | os.O_RDWR)
    try:
        while not _try_lock(handle):
            if time.monotonic() >= deadline:
                raise LockTimeoutError(
                    f"timed out waiting for the exclusive lock on {path}."
                ) from None
            time.sleep(_POLL_INTERVAL)
        yield
    finally:
        _unlock(handle)
        os.close(handle)
