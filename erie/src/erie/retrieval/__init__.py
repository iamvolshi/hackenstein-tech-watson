"""Retrieval subsystem — execution model.

Retrieval is composed from replaceable stages rather than implemented as one
monolithic retriever:

    request -> planning -> source selection -> candidate retrieval
             -> evidence normalization -> scoring -> ranking -> filtering
             -> evidence set

The pipeline orchestrates; stages perform work; strategies implement stages.
The public capability contract ``Retriever`` lives in ``erie.api``; this
package defines how retrieval is executed.
"""

from erie.api.retrieval import RetrievalRequest, RetrievalResult, Retriever
from erie.retrieval.context import RawCandidate, RetrievalContext, RetrievalPlan
from erie.retrieval.normalization import EvidenceNormalizer
from erie.retrieval.pipeline import RetrievalPipeline, SequentialRetrievalPipeline
from erie.retrieval.planner import RetrievalPlanner
from erie.retrieval.ranking import EvidenceRanker
from erie.retrieval.stages import (
    CandidateRetriever,
    EvidenceFilter,
    RetrievalStage,
    SourceSelector,
)

__all__ = [
    "CandidateRetriever",
    "EvidenceFilter",
    "EvidenceNormalizer",
    "EvidenceRanker",
    "RawCandidate",
    "Retriever",
    "RetrievalContext",
    "RetrievalPipeline",
    "RetrievalPlan",
    "RetrievalPlanner",
    "RetrievalRequest",
    "RetrievalResult",
    "RetrievalStage",
    "SequentialRetrievalPipeline",
    "SourceSelector",
]
