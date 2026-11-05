"""Durable atomic publication for first-party file stores.

OCME 014's commit boundary: when a store's ``save()`` reports success, the
implementation must have performed every platform-supported durability
operation ERIE requires — not merely handed bytes to the page cache.

The pre-OCME-014 sequence in all three first-party stores was exactly
``write temp → os.replace → return success``: atomic, crash-consistent for
*readers*, and cross-process coordinated (OCMEs 012–013) — but with no
``flush``, no ``os.fsync`` of the contents, and no directory-metadata
durability step anywhere.  A success acknowledgment therefore did not
establish a software-level durable commit.

``durable_atomic_replace`` owns the publication mechanics only:

  unique temp creation → write → flush → file fsync (durable file)
  → atomic replace → best-available directory durability

It deliberately does NOT own serialization, repository conflict policy,
record semantics, or locking policy — those remain with their boundaries.

Honest durability claims:

- **File contents:** ``os.fsync`` flushes the file's data and metadata
  through the OS to the storage device boundary (``FlushFileBuffers`` on
  Windows, ``fsync(2)`` on POSIX).  This is the standard software-level
  durable-commit operation; no software can promise survival of every
  physical hardware failure.
- **Directory metadata:** POSIX performs a real directory ``fsync`` so the
  rename itself is durable; filesystems that reject directory fsync with
  ``EINVAL`` are tolerated (metadata durability is then not claimed).
  Windows exposes no supported directory-flush operation through the
  Python boundary — the rename's metadata durability is NOT claimed there
  and nothing is invented to fake it.
"""

from __future__ import annotations

import errno
import os
import stat
import sys
import tempfile
import time
from contextlib import suppress
from pathlib import Path

from erie.shared.filelock import _replace_with_bounded_retry

__all__ = ["durable_atomic_replace", "read_published_text"]


def _preserve_mode(target: "Path", temporary: "Path") -> None:
    """Keep the published store's permission mode on POSIX (best effort).

    ``tempfile.mkstemp`` creates the temporary file owner-only (0600).
    Replacing an existing store would silently tighten its mode; copying
    the current destination mode keeps published permissions stable.  New
    stores stay at 0600 — strictly tighter than the historical default.
    Windows is skipped: its ``chmod`` models little beyond read-only and
    the default mkstemp attributes replace cleanly.
    """
    if sys.platform != "posix":
        return  # Windows mkstemp attributes replace cleanly; nothing to copy
    try:
        os.chmod(temporary, stat.S_IMODE(os.stat(target).st_mode))
    except OSError:
        pass  # best effort only; publication must not fail on this


def _persist_directory(directory: "Path") -> None:
    """Make the just-completed rename durable where the platform allows.

    POSIX: ``fsync`` the containing directory so the rename metadata
    reaches the device.  ``EINVAL`` means the filesystem does not support
    directory fsync — tolerated, with metadata durability unclaimed.
    Every other error propagates: after a successful replace the record
    *is published*, so a failed durability confirmation must fail the
    save honestly rather than acknowledge an unconfirmed commit.

    Windows: the Python boundary exposes no supported directory-flush
    operation; the rename metadata is not claimed durable there and no
    substitute is invented.
    """
    if sys.platform == "win32":
        return  # no supported directory-flush operation; see module docstring
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    dir_fd = os.open(str(directory), flags)
    try:
        os.fsync(dir_fd)
    except OSError as exc:
        if exc.errno == errno.EINVAL:
            return  # directory fsync unsupported here; not claimed
        raise
    finally:
        os.close(dir_fd)


# A bounded, deterministic retry for the reader-side half of the one
# Windows ``os.replace`` collision: a reader opening the destination
# while a replace is in flight can be denied with a sharing violation
# (``PermissionError``/``Errno 13``).  Symmetric with the writer's
# bounded replace retry; every other failure propagates immediately.
_READ_RETRY_COUNT = 4
_READ_RETRY_BASE_DELAY = 0.01


def read_published_text(path: "Path") -> str:
    """Read a whole published document, tolerating the replace transient.

    Publication makes every successful open observe either the old or
    the new whole document (atomicity).  On Windows an open racing an
    in-flight replace can still be *refused* with a sharing violation;
    that refusal is transient and deterministic — bounded retry, then
    fail loudly.  Non-transient errors (missing file, real permission
    problems on POSIX, malformed content) are not retried.
    """
    last: PermissionError | None = None
    for attempt in range(_READ_RETRY_COUNT):
        try:
            return path.read_text(encoding="utf-8")
        except PermissionError as exc:
            if os.name != "nt":
                raise
            last = exc
            time.sleep(_READ_RETRY_BASE_DELAY * (2**attempt))  # 10/20/40ms
    assert last is not None  # only reachable on Windows after retries
    raise last


def durable_atomic_replace(target: "Path", data: bytes) -> None:
    """Publish ``data`` at ``target`` as a durable, atomic replacement.

    Sequence (each step's failure leaves ``target`` exactly as it was):

    1. create a unique temporary file beside ``target`` (per-writer
       exclusive, per OCME 012 — never a shared ``.tmp``);
    2. write ``data``, ``flush`` it, and ``fsync`` the file so the
       contents are durable *before* publication;
    3. atomically replace ``target`` (bounded retry for the one Windows
       reader-collision transient, per OCME 012/013);
    4. best-available directory durability (POSIX only, see above);
    5. remove the temporary file on any pre-publication failure.

    If directory durability fails *after* a successful replace, the
    record is published but this function raises: the caller must not
    report a confirmed durable commit it did not obtain.
    """
    fd, temporary_name = tempfile.mkstemp(
        dir=str(target.parent), prefix=f"{target.name}.", suffix=".tmp"
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        _preserve_mode(target, temporary)
        _replace_with_bounded_retry(temporary, target)
    except BaseException:
        with suppress(OSError):
            temporary.unlink()
        raise
    _persist_directory(target.parent)
