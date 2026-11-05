"""Wikipedia retrieval provider — ERIE's first-party reference provider.

One bounded, real external retrieval integration.  It lives OUTSIDE
``src/erie`` and implements ERIE's existing public ``RetrievalAdapter``
protocol (from ``erie.target.retrieval``) — no new provider abstraction.

The adapter maps a planned ``RetrievalStep`` (its query terms) onto
Wikipedia's public MediaWiki search API (no credentials) and hands ERIE
normal ``EvidenceCandidate`` objects carrying real ``Evidence`` with
Wikipedia provenance: source title, the article URL the excerpt came
from, and a bounded excerpt of the article's own intro text.  ERIE's
cognition path is unchanged: planning, binding, sufficiency, readiness,
answer, and docket all run exactly as proven in OCME 001.

Authority boundary (OCME 031): the provider retrieves material; ERIE
decides what can be concluded from it.  Relevance filtering below is an
honesty obligation about what gets *offered* as candidate evidence, not
a sufficiency judgment — ERIE's binding, sufficiency, and readiness
machinery stays the only judge.  The provider never sets epistemic
metadata flags (``contradicts``/``stale``/``ambiguous``/
``disambiguated``) on its own: it does not read the material closely
enough to justify them, and fabricating them would be a second
sufficiency engine.

Proposition assertions (OCME 032): ERIE's sufficiency contract counts a
candidate as supporting only when the provider explicitly declares that
the candidate establishes the step's proposition — the ``asserts``
metadata key, a non-empty claim string.  This adapter emits ``asserts``
honestly and narrowly: for authorship-shaped steps ("who wrote ...") it
reiterates the attribution sentence it actually found in the candidate's
own excerpt — verbatim from that excerpt, never from the article title
alone.  An excerpt that mentions the same subject without stating an
attribution asserts nothing; an excerpt whose only attribution statement
is negated or framed as a mere attribution claim asserts nothing.  For
any other proposition shape the provider asserts nothing: it does not
generally understand the question, and inventing a claim string would be
fabricated support.  ERIE remains the only judge of sufficiency; these
assertions are declarations the provider is willing to stand behind,
not a second sufficiency engine.

Failure semantics follow the protocol: any provider failure (network,
timeout, HTTP error status, invalid JSON, malformed payload) raises
``RetrievalError``, which ERIE's executor records as a FAILED step.
Failed steps contribute no candidates, so ERIE can never manufacture
support from a broken provider — the run surfaces ``RunState.PARTIAL``
and ``retrieval_failures``, and the consumer can distinguish "provider
failed" from "evidence says no".  A valid response with no hits is NOT
a failure: it is an honest empty result.

The HTTP transport is injectable so automated regression runs without
network access; frozen MediaWiki response fixtures drive the
deterministic tests.

Usage:

    python examples/wikipedia_provider.py ask "Who wrote the novel Moby-Dick?"
    python examples/wikipedia_provider.py ask --api-url https://invalid.invalid/w/api.php "Any question"
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any

from erie.api.evidence import Evidence, EvidenceReference
from erie.target.retrieval import (
    EvidenceCandidate,
    RetrievalError,
    RetrievalStep,
    canonical_candidate_id,
)

__all__ = [
    "API_URL",
    "MAX_CANDIDATES_PER_STEP",
    "MAX_EXCERPT_CHARS",
    "REQUEST_TIMEOUT_SECONDS",
    "USER_AGENT",
    "WIKI_BASE_URL",
    "WikipediaRetrievalAdapter",
    "article_url",
    "build_query",
    "main",
    "specific_terms",
]

API_URL = "https://en.wikipedia.org/w/api.php"
WIKI_BASE_URL = "https://en.wikipedia.org/wiki/"
MAX_CANDIDATES_PER_STEP = 5
REQUEST_TIMEOUT_SECONDS = 10.0
MAX_EXCERPT_CHARS = 280
USER_AGENT = (
    "erie-reference-provider/1.0 "
    "(ERIE first-party reference provider; OCME 031)"
)

# Search over-fetch: MediaWiki search matches terms loosely, so the
# relevance filter drops some raw hits; fetch a bounded multiple first,
# then filter, then enforce the candidate bound.
SEARCH_OVERFETCH = 4
# MediaWiki's anonymous gsrlimit ceiling.
MAX_GSRLIMIT = 50
MAX_RESPONSE_BYTES = 1_048_576

# Question words and generic tokens that make poor search queries.
_STOPWORDS = frozenset(
    {
        "the", "and", "for", "was", "were", "did", "does", "that", "this",
        "with", "from", "have", "has", "had", "are", "who", "what", "when",
        "where", "which", "why", "how", "his", "her", "its", "their",
    }
)
_MIN_TERM_LENGTH = 3
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

Transport = Callable[[str], dict[str, Any]]
Clock = Callable[[], datetime]


def article_url(title: str) -> str:
    """The canonical article URL for a page title.

    Derived mechanically from the title the API returned — never
    fabricated: spaces become underscores and every reserved character
    is percent-encoded (parentheses stay readable, as MediaWiki itself
    renders them), so the URL resolves to the article the excerpt came
    from.
    """
    return f"{WIKI_BASE_URL}{urllib.parse.quote(title.strip().replace(' ', '_'), safe='()')}"


def _http_get_json(url: str, *, timeout: float) -> dict[str, Any]:
    """One bounded HTTP GET returning parsed JSON — or a RetrievalError.

    Every transport-layer mishap (HTTP error status, connection failure,
    timeout, undecodable body, invalid JSON, non-object root) raises
    :class:`RetrievalError`.  A network problem is never silently
    converted into empty successful retrieval.
    """
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise RetrievalError(
                    f"wikipedia: response exceeds {MAX_RESPONSE_BYTES} byte limit"
                )
    except urllib.error.HTTPError as exc:
        raise RetrievalError(
            f"wikipedia: HTTP {exc.code} from {exc.url}"
        ) from None
    except TimeoutError as exc:
        raise RetrievalError(
            f"wikipedia: request timed out after {timeout}s"
        ) from exc
    except urllib.error.URLError as exc:
        raise RetrievalError(
            f"wikipedia: connection failure: {getattr(exc, 'reason', exc)}"
        ) from None
    try:
        text = body.decode(charset)
    except (UnicodeDecodeError, LookupError) as exc:
        raise RetrievalError(
            f"wikipedia: undecodable response body ({charset}): {exc}"
        ) from None
    try:
        payload = json.loads(text)
    except ValueError as exc:
        raise RetrievalError(
            f"wikipedia: invalid JSON in response: {exc}"
        ) from None
    if not isinstance(payload, dict):
        raise RetrievalError(
            "wikipedia: unexpected response root: expected object, "
            f"got {type(payload).__name__}"
        )
    return payload


def specific_terms(step: RetrievalStep) -> tuple[str, ...]:
    """The step's specific, searchable terms, derived honestly.

    The planner's ``query_terms`` can drop the question's anchor tokens
    (e.g. ``Moby-Dick``), so terms come from the full evidence description —
    the semantic content of what is sought — with question words and short
    tokens removed, deduplicated, in first-seen order.
    """
    text = step.evidence_description.strip() or " ".join(step.query_terms)
    tokens = _TOKEN_RE.findall(text.lower())
    return tuple(
        dict.fromkeys(
            token
            for token in tokens
            if len(token) >= _MIN_TERM_LENGTH and token not in _STOPWORDS
        )
    )


def build_query(step: RetrievalStep) -> str:
    """Turn a retrieval step into an honest search query.

    Generic short tokens match everything and would feed ERIE meaningless
    bindings, so only specific terms are searched.  An empty result means
    the step has nothing specific to ask a real source for.
    """
    return " ".join(specific_terms(step))


def _filter_relevant(
    pages: list[tuple[str, str]],
    terms: tuple[str, ...],
) -> list[tuple[str, str]]:
    """Keep only pages whose extract is actually about the question.

    MediaWiki search treats terms loosely (any-term matches), so raw hits
    would hand ERIE unrelated articles as evidence.  A page qualifies only
    if its extract contains the anchor — the longest specific term — and a
    majority of the specific terms.  This policy is the provider's honesty
    obligation; ERIE judges sufficiency of whatever is offered.
    """
    if not terms:
        return pages
    anchor = max(terms, key=len)
    required = len(terms) // 2 + 1
    kept: list[tuple[str, str]] = []
    for title, extract in pages:
        text_tokens = set(_TOKEN_RE.findall(extract.lower()))
        if anchor not in text_tokens:
            continue
        hits = sum(1 for term in terms if term in text_tokens)
        if hits >= required:
            kept.append((title, extract))
    return kept


def _ranked_pages(
    payload: dict[str, Any],
    query: str,
) -> list[tuple[int, str, str]]:
    """Parse a MediaWiki search response into (rank, title, extract) triples.

    The request uses ``formatversion=2`` (a JSON list of page objects);
    the legacy mapping shape is tolerated.  Pages are ranked by the API's
    ``index`` field (search rank); pages without a plain-text intro
    extract or without a title are skipped — never synthesized.  A
    malformed payload is a provider failure, never silently-empty
    evidence.
    """
    if not isinstance(payload, dict):
        raise RetrievalError(
            f"wikipedia: unexpected payload for query {query!r}: "
            f"expected object, got {type(payload).__name__}"
        )
    if "error" in payload:
        raise RetrievalError(
            f"wikipedia: API error for query {query!r}: {payload['error']}"
        )
    query_block = payload.get("query")
    if query_block is None:
        raise RetrievalError(
            f"wikipedia: malformed response for query {query!r}: "
            "missing 'query' object"
        )
    if not isinstance(query_block, dict):
        raise RetrievalError(
            f"wikipedia: malformed response for query {query!r}: "
            "'query' must be an object"
        )
    pages_block = query_block.get("pages")
    if pages_block is None:
        raise RetrievalError(
            f"wikipedia: malformed response for query {query!r}: "
            "missing 'pages' collection"
        )
    if isinstance(pages_block, list):
        page_items: list[Any] = pages_block
    elif isinstance(pages_block, dict):
        page_items = list(pages_block.values())
    else:
        raise RetrievalError(
            f"wikipedia: malformed response for query {query!r}: "
            "'pages' must be a list or object"
        )
    ranked: list[tuple[int, str, str]] = []
    for position, page in enumerate(page_items):
        if not isinstance(page, dict):
            raise RetrievalError(
                f"wikipedia: malformed page for query {query!r}: "
                f"expected object, got {type(page).__name__}"
            )
        extract = page.get("extract")
        title = page.get("title")
        if extract is not None and not isinstance(extract, str):
            raise RetrievalError(
                f"wikipedia: malformed extract for query {query!r}: "
                f"expected string, got {type(extract).__name__}"
            )
        if title is not None and not isinstance(title, str):
            raise RetrievalError(
                f"wikipedia: malformed title for query {query!r}: "
                f"expected string, got {type(title).__name__}"
            )
        if not isinstance(extract, str) or not extract.strip():
            continue
        if not isinstance(title, str) or not title.strip():
            continue
        index = page.get("index")
        if index is not None and (
            not isinstance(index, int) or isinstance(index, bool) or index < 1
        ):
            raise RetrievalError(
                f"wikipedia: malformed search rank for query {query!r}: "
                f"expected positive integer, got {index!r}"
            )
        rank = index if index is not None else position + 1
        ranked.append((rank, title.strip(), extract.strip()))
    # Stable sort: equal ranks keep response order, so identical fixtures
    # always produce identical candidate ordering.
    ranked.sort(key=lambda item: item[0])
    return ranked


# ─── proposition assertion (OCME 032) ─────────────────────────────────

_ASSERT_SENTENCE_RE = re.compile(r"[^.!?]+[.!?]?")


def _step_proposition(step: RetrievalStep) -> str | None:
    """The proposition a step seeks, when this adapter can name one.

    The planner derives steps from criteria; the evidence description is
    the semantic content of what is sought (the criterion text, e.g.
    "Who wrote the novel Moby-Dick?").  Only authorship questions get an
    assertion contract here — anything else returns ``None`` and the
    adapter asserts nothing.
    """
    text = (step.evidence_description or "").strip().lower()
    if re.search(r"\bwho\b", text) and re.search(r"\bwrote\b|\bwritten\b|\bauthor\b", text):
        return text
    return None


def _attributed_sentence(excerpt: str, terms: tuple[str, ...]) -> str | None:
    """A verbatim excerpt sentence that positively attributes authorship.

    A sentence qualifies only when it positively states that someone
    wrote/created the anchor work: it must contain an attribution verb
    and the anchor term, and must not be negated or framed as a mere
    attribution claim.  The sentence is returned verbatim from the
    excerpt — never paraphrased, never taken from the title alone.
    """
    anchor = max(terms, key=len) if terms else ""
    if not anchor:
        return None
    anchor_pattern = re.escape(anchor.lower())
    anchor_re = re.compile(rf"(?<!\w){anchor_pattern}(?!\w)")
    # Fail closed on explicit negation, including subjectless forms such as
    # "No one wrote X" and contractions such as "X wasn't written by Y".
    negation_re = re.compile(
        r"\b(?:no one|nobody|not|never|incorrectly|falsely|without)\b|n't\b"
    )
    # Claim-shaped sentences report what people said or believed about
    # authorship; they do not state authorship.
    claim_re = re.compile(
        r"\b(?:claimed|claims|alleged|allegedly|reportedly|believed|argued|"
        r"mistakenly|misattributed|supposed|attributed)\b|"
        r"according to|\b(?:was|were) thought\b"
    )
    work_noun_re = (
        r"(?:novel|book|work|poem|play|story|essay|article|screenplay|"
        r"composition)"
    )
    title_subject = (
        rf"{anchor_re.pattern}(?:;\s*or,?\s+the\s+[\w -]+)?"
    )
    # Keep the subject and authorship predicate in the same short clause.
    # This avoids treating an unrelated book later in the sentence as the
    # work named by the question.
    modifiers = r"(?:\s+(?!(?:but|however|although|while)\b)[\w'-]+){0,6}\s+"
    for sentence in _ASSERT_SENTENCE_RE.findall(excerpt):
        lowered = sentence.lower()
        if not anchor_re.search(lowered):
            continue
        if negation_re.search(lowered) or claim_re.search(lowered):
            continue
        # "X wrote [the novel] Y", "Y was written by X", and
        # "Y is a novel by X". Generic "by [Name]" wording is insufficient.
        active_authorship = re.search(
            rf"\b(?:wrote|authored|created)\s+"
            rf"(?:(?:the|a|an)\s+)?(?:(?:{work_noun_re})\s+)?"
            rf"{anchor_re.pattern}",
            sentence,
            re.IGNORECASE,
        )
        passive_authorship = re.search(
            rf"{title_subject}\s+(?:is|was){modifiers}"
            r"(?:written|authored|created)\s+by\s+[A-Z]",
            sentence,
            re.IGNORECASE,
        )
        work_by_author = re.search(
            rf"{title_subject}\s+(?:is|was){modifiers}"
            rf"{work_noun_re}\s+by\s+[A-Z]",
            sentence,
            re.IGNORECASE,
        )
        direct_by_author = re.search(
            rf"{title_subject}\s+is by\s+[A-Z]",
            sentence,
            re.IGNORECASE,
        )
        # "adapted from [Name]'s 1851 novel [Title]" — a source
        # preposition introducing a possessive attribution presents the
        # named person's work as the origin. Nominalized forms such as
        # "an adaptation of [Name]'s novel" do not qualify.
        from_possessive = re.search(
            rf"\bfrom\s+[A-Z][\w.'-]*(?:\s+[A-Z][\w.'-]*)*'s\s+"
            rf"(?:\d{{4}}\s+)?{work_noun_re}\s+{anchor_re.pattern}",
            sentence,
            re.IGNORECASE,
        )
        if active_authorship or passive_authorship or work_by_author or direct_by_author or from_possessive:
            return sentence.strip()
    return None


def _assertion_for(
    step: RetrievalStep, excerpt: str, terms: tuple[str, ...]
) -> str | None:
    """The claim string this adapter asserts for a candidate, if any.

    Narrow by design: an authorship-shaped step plus a verbatim positive
    attribution sentence from the candidate's own excerpt.  Everything
    else asserts nothing — related material and shared subject matter
    are not support (OCME 032).
    """
    if _step_proposition(step) is None:
        return None
    return _attributed_sentence(excerpt, terms)


class WikipediaRetrievalAdapter:
    """Bridges ERIE's ``RetrievalAdapter`` protocol to the Wikipedia API.

    This is the only provider-specific code in the proof: query mapping,
    HTTP transport, payload parsing, relevance filtering, and provenance.
    ERIE owns identity, binding, sufficiency, and the answer.

    Bounds (all enforced by the provider itself, per the adapter contract):

    - ``timeout`` bounds each HTTP request;
    - ``max_candidates`` bounds the candidates returned per step;
    - ``MAX_EXCERPT_CHARS`` bounds the excerpt taken from an article.
    """

    def __init__(
        self,
        transport: Transport | None = None,
        clock: Clock | None = None,
        api_url: str = API_URL,
        max_candidates: int = MAX_CANDIDATES_PER_STEP,
        timeout: float = REQUEST_TIMEOUT_SECONDS,
    ) -> None:
        if max_candidates < 1:
            raise ValueError("max_candidates must be at least 1.")
        if timeout <= 0:
            raise ValueError("timeout must be positive.")
        self._transport = (
            transport
            if transport is not None
            else partial(_http_get_json, timeout=timeout)
        )
        self._now = clock or (lambda: datetime.now(UTC))
        self._api_url = api_url
        self._max_candidates = max_candidates

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        terms = specific_terms(step)
        query = " ".join(terms)
        if not query:
            return []

        gsrlimit = min(MAX_GSRLIMIT, self._max_candidates * SEARCH_OVERFETCH)
        params = urllib.parse.urlencode(
            {
                "action": "query",
                "format": "json",
                "formatversion": "2",
                "generator": "search",
                "gsrsearch": query,
                "gsrlimit": str(gsrlimit),
                "prop": "extracts",
                "exintro": "1",
                "explaintext": "1",
                "redirects": "1",
            }
        )
        parsed_api_url = urllib.parse.urlsplit(self._api_url)
        query_string = params
        combined_query = (
            f"{parsed_api_url.query}&{query_string}"
            if parsed_api_url.query
            else query_string
        )
        url = urllib.parse.urlunsplit(
            parsed_api_url._replace(query=combined_query)
        )

        try:
            payload = self._transport(url)
        except RetrievalError:
            raise
        except Exception as exc:  # transport failures become protocol failures
            raise RetrievalError(
                f"wikipedia: search failed for query {query!r}: "
                f"{type(exc).__name__}: {exc}"
            ) from None

        ranked = _ranked_pages(payload, query)
        pages = _filter_relevant([(t, x) for _, t, x in ranked], terms)
        acquired_at = self._now()
        candidates: list[EvidenceCandidate] = []
        seen_titles: set[str] = set()
        for title, extract in pages:
            if title in seen_titles:
                continue  # duplicates collapse to the first occurrence
            seen_titles.add(title)
            excerpt = extract[:MAX_EXCERPT_CHARS]
            evidence = Evidence(
                content=excerpt,
                reference=EvidenceReference(
                    source_id="wikipedia",
                    location=f"wiki/{title}",
                    acquired_at=acquired_at,
                ),
            )
            assertion = _assertion_for(step, excerpt, terms)
            metadata: dict[str, Any] = {
                "evidence": evidence,
                "title": title,
                "url": article_url(title),
            }
            if assertion:
                metadata["asserts"] = assertion
            # The candidate id must be derived from the same content reference
            # the evidence is stored under, per the executor's identity contract.
            content_reference = (
                f"wikipedia|wiki/{title}|{acquired_at.isoformat()}"
            )
            candidates.append(
                EvidenceCandidate(
                    candidate_id=canonical_candidate_id(
                        step.step_id,
                        "wikipedia",
                        content_reference,
                    ),
                    target_id=step.target_id,
                    plan_id=step.plan_id,
                    step_id=step.step_id,
                    source_reference="wikipedia",
                    content_reference=content_reference,
                    excerpt=excerpt,
                    evidence_kind=step.expected_evidence_kind,
                    retrieval_mode=step.mode.value,
                    matched_terms=terms,
                    provenance="wikipedia_api",
                    metadata=metadata,
                )
            )
            if len(candidates) >= self._max_candidates:
                break
        return candidates


def _consumer_engine() -> Any:
    """The consumer engine class, from the repo tree or a standalone copy.

    In the repository the sibling module imports as
    ``examples.erie_consumer``; in a clean-install consumer directory the
    documented copies sit side by side and import as ``erie_consumer``.
    """
    try:
        from examples.erie_consumer import ERIEAnswerEngine
    except ImportError:  # standalone consumer copy (clean-install proof)
        import erie_consumer  # type: ignore[import-not-found]

        return erie_consumer.ERIEAnswerEngine
    return ERIEAnswerEngine


def main(argv: list[str] | None = None) -> int:
    """Live CLI: ask Wikipedia-backed ERIE a question end-to-end."""
    if __package__ in (None, ""):
        # Run as a script: make the repo root importable for the sibling module.
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    ERIEAnswerEngine = _consumer_engine()

    parser = argparse.ArgumentParser(
        prog="wikipedia_provider",
        description="Ask ERIE a question answered from live Wikipedia evidence.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    ask = commands.add_parser("ask", help="Submit a question to ERIE.")
    ask.add_argument("--api-url", default=API_URL, help="MediaWiki API endpoint.")
    ask.add_argument(
        "--timeout",
        type=float,
        default=REQUEST_TIMEOUT_SECONDS,
        help="Per-request HTTP timeout in seconds.",
    )
    ask.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")
    ask.add_argument("question", nargs="+", help="The question to investigate.")
    args = parser.parse_args(argv)

    engine = ERIEAnswerEngine(
        store=None,
        retrieval_adapter=WikipediaRetrievalAdapter(
            api_url=args.api_url,
            timeout=args.timeout,
        ),
    )
    answer = engine.ask(" ".join(args.question))
    print(json.dumps(asdict(answer), indent=2 if args.pretty else None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
