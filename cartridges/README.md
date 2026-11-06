# Cartridges — the place to put them

This folder is where cartridges live. Scribe reads
`cartridges.json` here every time it boots, and offers
exactly what is in it. Nothing else.

- To add a persona: add its entry to `cartridges.json`,
  restart Scribe, and it is on the plate.
- To take one away: remove its entry, restart, and it is
  gone. No trace, no faked seat.
- A broken entry — bad JSON, a missing id or name, a
  duplicate id — fails the boot safely and plainly.
  Scribe never invents a persona to cover a bad file.

An entry looks like this:

```json
{"id": "brunel", "name": "Brunel", "active": true}
```

Only `id` and `name` are needed. `active: false` hides
the cartridge without deleting it. A cartridge file
with no entry here is not offered, and a cartridge
with no file does not exist — Caveman and Psyrene
have no entry here, so they are not on the plate.

Do not build a cartridge by editing Scribe's code.
Put its entry here, and let the boot read it.
