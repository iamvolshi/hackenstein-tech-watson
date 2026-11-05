"""ERIE Docket.

The first-class immutable provenance record of a specific evidence/retrieval
compilation assembled during an investigation:

    Source -> Evidence -> Docket -> Output

A Docket closes the provenance gap between "ERIE found evidence" and "an
answer or report used that evidence." It does not own or copy evidence: it
records the assembled relationship between a retrieval target, its member
evidence ids, source references, retrieval context, known unresolved areas,
derived output references, parent/child Docket relationships, and a revision
identity. Its id is deterministic from those structural inputs.

This slice creates the object and its deterministic identity first. Storage,
revision history, traversal, retrieval backing, and downstream display are
later OCMEs.

This object is not a court docket, a legal filing, or legal advice — it is a
retrieval compilation object owned by ERIE. A future legal vertical may rename
the public surface while keeping the same internal architecture.

Architecture:
  - ``erie.docket`` (this package) — the immutable Docket model, deterministic
    ``docket_`` identity, pure composition, and non-raising validation.
    Consumes nothing but its own models.
"""

from __future__ import annotations

from erie.docket.answers import (
    DocketedAnswer,
    attach_docket_id_to_answer,
    attach_docket_to_answer,
)
from erie.docket.custody import (
    CustodyEdge,
    CustodyEdgeKind,
    CustodyNode,
    CustodyNodeKind,
    DocketCustodyChain,
    build_docket_custody_chain,
    build_docket_lineage_chain,
    validate_docket_custody_chain,
)
from erie.docket.dockets import create_docket
from erie.docket.exceptions import (
    DocketCompositionError,
    DocketConflictError,
    DocketError,
    DocketIdentityError,
    DocketLineageCycleError,
    DocketNotFoundError,
    DocketRepositoryError,
    DocketTraversalError,
    DocketValidationError,
)
from erie.docket.file_repository import FileDocketRepository
from erie.docket.identity import (
    DOCKET_PREFIX,
    IDENTITY_HASH_LENGTH,
    SCHEMA_VERSION,
    SEPARATOR,
    canonical_docket_id,
    is_docket_id,
)
from erie.docket.inspection import DocketedAnswerProvenance, inspect_docketed_answer
from erie.docket.link_validation import validate_docket_links
from erie.docket.links import DocketLink, DocketLinkKind, docket_links
from erie.docket.models import Docket
from erie.docket.repository import DocketRepository
from erie.docket.retrieval import (
    create_docket_from_retrieved_refs,
    docket_from_retrieval_result,
    evidence_id_from_reference,
    save_docket_from_retrieval,
)
from erie.docket.serialization import docket_from_record, docket_to_record
from erie.docket.validation import (
    ValidationIssue,
    ValidationResult,
    validate_docket,
)

__all__ = [
    # Identity
    "DOCKET_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "canonical_docket_id",
    "is_docket_id",
    # Models
    "Docket",
    # Links
    "DocketLink",
    "DocketLinkKind",
    "docket_links",
    # Composition
    "create_docket",
    # Custody traversal
    "CustodyNode",
    "CustodyNodeKind",
    "CustodyEdge",
    "CustodyEdgeKind",
    "DocketCustodyChain",
    "build_docket_custody_chain",
    "build_docket_lineage_chain",
    "validate_docket_custody_chain",
    # Repository
    "DocketRepository",
    "FileDocketRepository",
    "docket_from_record",
    "docket_to_record",
    # Retrieval bridge
    "create_docket_from_retrieved_refs",
    "docket_from_retrieval_result",
    "evidence_id_from_reference",
    "save_docket_from_retrieval",
    # Answer bridge
    "DocketedAnswer",
    "attach_docket_id_to_answer",
    "attach_docket_to_answer",
    # Inspection
    "DocketedAnswerProvenance",
    "inspect_docketed_answer",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_docket",
    "validate_docket_links",
    # Exceptions
    "DocketError",
    "DocketIdentityError",
    "DocketCompositionError",
    "DocketRepositoryError",
    "DocketConflictError",
    "DocketTraversalError",
    "DocketNotFoundError",
    "DocketLineageCycleError",
    "DocketValidationError",
]