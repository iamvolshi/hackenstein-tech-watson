# PEEP

**PEEP gives the ecosystem eyes.**

Modern software runs across terminals, IDEs, browsers, containers, build systems, CI services, and other tools.

The problem is that most of those systems only know what happened inside their own little box.

PEEP watches the work and turns what it sees into one clean stream of events that the rest of the ecosystem can understand.

## The problem

If something fails in a terminal, changes in an IDE, breaks in CI, or behaves strangely in a runtime, that activity is usually trapped inside that tool.

That makes it hard for larger systems to understand what actually happened.

PEEP fixes that by observing execution at the source.

## What PEEP does

PEEP connects to execution sources through adapters.

It can observe things like:

- commands starting and finishing
- output and errors
- files changing
- dependencies changing
- tests running
- verification passing or failing
- sessions being interrupted

It then turns those observations into a common event format and publishes them for other systems to use.

## What PEEP does not do

PEEP does not reason.

PEEP does not build.

PEEP does not approve or deny work.

PEEP does not decide what an event means.

**It sees.**

That separation is intentional.

The thing watching reality should not quietly become the thing controlling reality.

## Why it matters

Autonomous systems are hard to trust if you cannot see what they are doing.

PEEP is designed to make execution visible while it is happening, not reconstruct it later from guesses.

That gives the rest of the ecosystem a common view of operational reality.

## Initial target

The first implementation focuses on PowerShell execution.

PowerShell is only the first adapter, not the final product.

Future adapters may include IDEs, Git, Docker, browsers, test runners, compilers, CI systems, ARCHEMADA execution, operating-system processes, and external runtimes.

## Development

```powershell
python -m pip install -e ".[dev]"
pytest
ruff check .
mypy src
python -m peep
peep
```

## The Nerd Section

PEEP uses small, typed, source-neutral events so consumers do not have to understand every tool that produced them.

Examples include:

```text
ExecutionStarted
CommandStarted
OutputObserved
WarningObserved
ErrorObserved
FileChanged
DependencyChanged
VerificationStarted
VerificationPassed
VerificationFailed
ExecutionCompleted
ExecutionInterrupted
```

The design rules are simple:

- observe before controlling
- keep adapters replaceable
- preserve source information
- publish events instead of embedding consumers
- stay useful without any one application
- never hide dropped, missing, or uncertain observations
- default to read-only operation

## The ARCHETRON Ecosystem

PEEP is one part of ARCHETRON, a larger platform for making autonomous intelligence easier to observe, govern, understand, and trust.

- **ARCHERAT** consumes operational events for telemetry and observation.
- **GATEHOUSE** handles authority and governance boundaries.
- **ERIE** can preserve operational evidence and provenance.
- **ARCHE** can use operational state when deciding where attention should go next.
- **CTRL TOWER** gives people a live operator view.
- **ARCHEMADA** can publish software-construction activity through PEEP-compatible events.
- **ARCHESTRATOR** manages the engineering lifecycle underneath ARCHEMADA.
- **SHERLOCK** reconstructs evidence from project history.
- **NIRMATA** creates personas for ARCHE.
- **DEVSnitcher** captures browser debugging evidence locally.

Each piece has a separate job. Together, they form **ARCHETRON**.
