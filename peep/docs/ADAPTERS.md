# Adapters

Adapters translate tool-specific behavior into PEEP events.

Rules:

- Never publish raw implementation assumptions.
- Preserve provenance.
- Remain replaceable.
- Do not embed consumer logic.
- Keep source-specific details inside metadata.
