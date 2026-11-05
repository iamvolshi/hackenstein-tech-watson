# FREEMAP

FREEMAP is a free-model field guide for ARCHE / Brunel.

The goal is to test every currently-free OpenRouter model against the same prompt battery, save the raw responses, then classify models by useful behavioral role:

- conversational
- research
- technical
- creative
- sentinel
- reflective
- fast/general

This is not a paid-model benchmark. It is an architecture test: can Brunel keep identity, usefulness, and behavior quality while routing through free models?

## What it does

`run_freemap.py`:

1. Calls OpenRouter's model catalog.
2. Discovers all free models dynamically.
3. Runs each model against the prompts in `prompts.yaml`.
4. Saves raw results as JSONL.
5. Writes a Markdown comparison scaffold for human scoring.

## Setup

Set your OpenRouter key:

```bash
export OPENROUTER_API_KEY="..."
```

Optional:

```bash
export OPENROUTER_BASE_URL="https://openrouter.ai/api/v1"
```

Install dependencies if needed:

```bash
python -m pip install httpx pyyaml
```

## Run

From the repo root:

```bash
python freemap/run_freemap.py
```

Useful safer first pass:

```bash
python freemap/run_freemap.py --limit-models 5 --limit-prompts 3
```

Run all discovered free models:

```bash
python freemap/run_freemap.py --all
```

## Output

Results are written under `freemap/results/`:

- `raw_results_<timestamp>.jsonl`
- `comparison_<timestamp>.md`
- `free_models_<timestamp>.json`

## Scoring philosophy

Do not ask: "Which model is smartest?"

Ask: "Which model should Brunel use for this state/mode?"

Example final classification:

```yaml
conversation:
  primary: some/free-model
  fallback:
    - another/free-model

technical:
  primary: code/free-model
  fallback:
    - general/free-model

sentinel:
  primary: cautious/free-model
```

That classification can later feed TRUST Balancer policy.
