"""Shared utilities boundary.

Reserved for truly generic, dependency-free helpers used across the engine.
This package must never become a dumping ground. If functionality belongs to a
specific subsystem, it moves there instead of accumulating here.

Currently hosted:

- ``erie.shared.hashing`` — the engine-wide SHA-256 digest primitives
  (``_sha256_hex`` / ``_truncate``) used by every deterministic identity
  derivation;
- ``erie.shared.filelock`` — the cross-process exclusive file lock
  (``exclusive_file_lock``) first-party file stores hold while they
  reconcile, stage, and atomically publish the store document;
- ``erie.shared.durable`` — the durable atomic publication primitive
  (``durable_atomic_replace``) those stores call to publish the staged
  store document: unique temp, write, flush, fsync, atomic replace, and
  best-available directory durability before a save reports success.
"""

from erie.shared.durable import durable_atomic_replace
from erie.shared.filelock import LockTimeoutError, exclusive_file_lock
from erie.shared.hashing import (
    IDENTITY_HASH_LENGTH,
    SEPARATOR,
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "LockTimeoutError",
    "SEPARATOR",
    "_sha256_hex",
    "_truncate",
    "durable_atomic_replace",
    "exclusive_file_lock",
]
