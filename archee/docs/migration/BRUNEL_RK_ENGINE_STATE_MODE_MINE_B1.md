# Brunel RK Engine Mine — B1 State / Mode Heuristics

Status: audit-only migration mine.

Source repository:

```text
ArchePersona/brunel
```

Source file:

```text
backend/rk_engine.py
```

Target repository:

```text
ArchePersona/ARCHEngine
```

No code was moved in this clump.
No runtime behavior changed.

---

## Source Summary

Brunel `backend/rk_engine.py` describes the Phase-1 cognitive path as:

```text
Sniffers -> Translator A1 -> Translator A2 -> Broadcast -> Six Agents -> Tribunal -> State -> Mode -> Behavioral directives -> System Prompt
```

It also records these architectural invariants:

```text
1. No agent suppressed, only de-prioritized.
2. Consensus emerges from stacked flag fields across agents and time.
3. Baseline is the attractor; elevated states are temporary.
4. Sniffers always on.
5. Weights shape future behavior; history is immutable.
```

Migration decision:

```text
Keep as architecture rules.
Translate into ARCHEngine tests and small modules, not a copied god file.
```

Likely ARCHEngine homes:

```text
backend/arche/observation/
backend/arche/chamber_primitives/
backend/arche/state_mode.py
backend/arche/governance_primitives/
backend/arche/delivery_primitives/
```

---

## Candidate 1 — Sniffer Token Table

Brunel has a regex token table with token ids, matched patterns, base weight, and agent channels.

Observed categories:

```text
recall / memory cues
repair / apology
distress / threat
hostility
warmth / connection
curiosity / exploration
uncertainty / hedging
complexity / structure
novelty markers
reward / resolution
relational / identity
```

Migration decision:

```text
Keep concept.
Do not copy regex table directly yet.
Use as source for observation primitive tests.
```

Current ARCHEngine target:

```text
backend/arche/observation/
```

Recommended future clump:

```text
B2 — observation sniffer taxonomy audit
```

Risk:

```text
Copying regex table directly may freeze Brunel demo heuristics into core architecture before MDSA vocabulary is cleaned.
```

---

## Candidate 2 — Six Agent Signal Channels

Brunel six-agent set:

```text
perception
memory
reason
threat
social
reward
```

Signals are derived from channel summation and clamped to 0..1.

Migration decision:

```text
Keep channel vocabulary.
Map to ARCHEngine Chamber / Lords domain names.
```

Current ARCHEngine target:

```text
backend/arche/chamber_primitives/domains.py
backend/arche/chamber_primitives/lord_opinion.py
```

Recommended future clump:

```text
B3 — compare Brunel six agents to ARCHEngine Lord domains
```

Risk:

```text
ARCHEngine already has Lord domains. Avoid creating duplicate agent vocabulary unless it becomes compatibility metadata only.
```

---

## Candidate 3 — Baseline Attractor / Escalation Asymmetry

Brunel has a strong behavioral rule:

```text
baseline = 0.3
fast escalation toward new signal
slow de-escalation toward baseline
```

Observed formula shape:

```text
if new > previous: move 75% toward new
else: move 25% toward target, with baseline floor bias
```

Migration decision:

```text
High value.
Keep concept.
Do not wire globally yet.
Add tests first around pressure/state transition smoothing.
```

Current ARCHEngine target:

```text
backend/arche/state_mode.py
backend/arche/pressure.py
backend/arche/trust_balancer.py
```

Recommended future clump:

```text
B4 — state signal smoothing primitive
```

Risk:

```text
If wired too early, this becomes hidden behavior mutation. Keep inert and testable first.
```

---

## Candidate 4 — Tribunal Pairing Heuristic

Brunel tribunal pairs:

```text
sentinel = perception + threat
empath   = social + reward
arbiter  = memory + reason
```

Consensus level:

```text
joint < 0.30 -> 0
joint < 0.50 -> 1
joint < 0.75 -> 2
else         -> 3
```

Migration decision:

```text
Keep as historical heuristic.
Compare against current governance primitives before adding code.
```

Current ARCHEngine target:

```text
backend/arche/governance_primitives/member_view.py
backend/arche/governance_primitives/posture.py
backend/arche/governance_primitives/verdict.py
```

Recommended future clump:

```text
B5 — tribunal pair threshold compatibility tests
```

Risk:

```text
Names sentinel/empath/arbiter are internal. Do not expose to public API or UI.
```

---

## Candidate 5 — State Emergence Heuristic

Brunel states are grouped into zones:

```text
engaged:      Warm, Curious, Focused
mobilized:    Guarded, Avoidant, Stuck
immobilized:  Retreating, Gentle, Shutdown
```

Observed emergence rules:

```text
mobilized if threat > 0.55 or sentinel >= 2
immobilized if threat < 0.25 and social < 0.30 and reward < 0.30 and empath <= 1
otherwise engaged
```

State selection examples:

```text
engaged picks strongest of social/perception/reason
mobilized picks Avoidant when social is low and threat is high
mobilized picks Stuck when reason is high and reward is low
immobilized picks Shutdown when social/reward/reason are very low
immobilized picks Gentle when social is high but reward is low
```

Migration decision:

```text
Very high value.
Use as test cases against ARCHEngine state_mode definitions.
Do not replace ARCHEngine state model blindly.
```

Current ARCHEngine target:

```text
backend/arche/state_mode.py
```

Recommended future clump:

```text
B6 — state emergence test matrix
```

Risk:

```text
State names may already exist in ARCHEngine with different ids or semantics. Need mapping before any implementation.
```

---

## Candidate 6 — State to Mode Directive Map

Brunel state-to-mode mapping:

```text
Warm       -> RELATIONAL
Curious    -> EXPLORATORY
Focused    -> NORMAL
Guarded    -> CLINICAL
Avoidant   -> PROTECTIVE
Stuck      -> CLINICAL
Retreating -> PROTECTIVE
Gentle     -> RELATIONAL
Shutdown   -> PROTECTIVE
```

Migration decision:

```text
High value as expected behavioral contract.
Do not copy full directive prose into core yet.
Extract mode mapping and test it.
```

Current ARCHEngine target:

```text
backend/arche/state_mode.py
backend/arche/delivery_primitives/
```

Recommended future clump:

```text
B7 — state-to-mode contract tests
```

Risk:

```text
Directive prose may be product/persona-specific. Core should own structure, not final Brunel voice.
```

---

## Candidate 7 — Internal Leakage Boundary

Brunel explicitly says internal agent, tribunal, calibrator, EPS, and cache-state names are not exposed to UI. Only state, mode, abstract chips, and 0-9 meters surface.

Migration decision:

```text
Keep as architecture rule.
Add public boundary tests where missing.
```

Current ARCHEngine target:

```text
tests/public API boundary tests
backend/arche/delivery_primitives/
backend/arche/continuity.py
```

Recommended future clump:

```text
B8 — internal-name leakage boundary tests
```

Risk:

```text
Already partially covered by continuity public API boundary, but should be generalized beyond continuity.
```

---

## Candidate 8 — Working Memory Entropy

Brunel contains topic entropy logic:

```text
topic token extraction
per-topic weights
emotional weighting
human-shaped decay curve
top-K working memory synopsis
```

Important constants:

```text
DECAY_RATE = 0.85
BUMP_AMOUNT = 1.0
DROP_THRESHOLD = 0.20
WM_TOP_K = 3
WM_MIN_WEIGHT = 1.4
ENTROPY_CAP = 60
GRACE_DAYS = 7
SOFT_FADE_DAYS = 30
```

Migration decision:

```text
High value, but not state/mode first.
Move to later memory/continuity mining pass.
```

Current ARCHEngine target:

```text
backend/arche/meaning_primitives/
backend/arche/seeds.py
backend/arche/continuity_consumer.py
```

Recommended future clump:

```text
C1 — Brunel working memory entropy mine
```

Risk:

```text
This is memory behavior, not state/mode behavior. Do not mix into B-series unless needed for state transitions.
```

---

## Candidate 9 — Fact Extraction

Brunel contains simple deterministic fact extraction:

```text
name
likes
hates
has/owns
work/employment
```

Migration decision:

```text
Useful, but not core state/mode.
Defer to memory/meaning migration pass.
```

Current ARCHEngine target:

```text
backend/arche/meaning_primitives/
backend/arche/seeds.py
```

Recommended future clump:

```text
C2 — durable fact extraction contract audit
```

Risk:

```text
Regex fact extraction may create bad memories if copied without confirmation rules.
```

---

## Candidate 10 — Public Flag Chips

Brunel maps token id ranges to public abstract labels:

```text
RECALL
REPAIR
DISTRESS
HOSTILITY
WARMTH
INQUIRY
UNCERTAINTY
REASONING
NOVELTY
RESOLUTION
RELATIONAL
TEXT_SECURITY
TEXT_INTENT
REPETITION
LOCKDOWN_SIGNAL
SIGNAL
```

Migration decision:

```text
Keep concept.
Do not expose internal token ids.
Map to ARCHEngine output-safe diagnostics later.
```

Current ARCHEngine target:

```text
backend/arche/observation/
backend/arche/packets/
public boundary tests
```

Recommended future clump:

```text
B9 — public flag chip boundary audit
```

Risk:

```text
Public chips must remain abstract. Do not leak internal agent or tribunal names.
```

---

## B-Series Recommended Order

```text
B2 — observation sniffer taxonomy audit
B3 — six agents vs Lord domains comparison
B4 — state signal smoothing primitive/test plan
B5 — tribunal pair threshold compatibility tests
B6 — state emergence test matrix
B7 — state-to-mode contract tests
B8 — internal-name leakage boundary tests
B9 — public flag chip boundary audit
```

## Do Not Do Yet

```text
Do not copy rk_engine.py into ARCHEngine.
Do not wire state emergence live.
Do not expose sentinel/empath/arbiter publicly.
Do not mix working-memory entropy into state/mode clumps yet.
Do not migrate fact extraction before memory confirmation rules exist.
```

## Immediate Next Decision

The strongest next migration clump is:

```text
B3 — compare Brunel six agents to ARCHEngine Lord domains
```

Reason:

```text
Before mining thresholds or state emergence, ARCHEngine needs a clean map between Brunel's six-agent vocabulary and ARCHEngine's Chamber/Lord domain vocabulary.
```
