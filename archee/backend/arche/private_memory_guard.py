"""Private memory guard.

Shared systems may receive conclusions.
They must not receive private memories.
"""

FORBIDDEN_SHARED_FIELDS = (
    "raw_transcript",
    "private_memory",
    "identity_state",
    "personal_secret",
)
