# Contributing

## Prerequisites

- Node.js >= 22.0.0
- npm (ships with Node.js)

## Setup

```bash
git clone <repository-url>
cd watson
npm install
```

## Development

### Build

```bash
npm run build
```

Builds all packages. Output goes to `packages/*/dist/`.

### Test

```bash
npm test
```

Runs all 108+ test suites using Jest with ts-jest. Tests are co-located with each package under `packages/*/tests/`.

### Lint

```bash
npm run lint
```

Uses ESLint 9 with `typescript-eslint/strict` configuration.

### Format

```bash
npm run format
npm run format:check   # Check only, no changes
```

Uses Prettier for consistent formatting.

## Workspace Structure

This repository uses npm workspaces:

```
packages/*   — all packages
apps/*       — applications
```

Adding a new package: create `packages/<name>/package.json` with the npm workspace convention.

## Testing Guidelines

- Every public behavior must have automated tests
- Tests use Jest + ts-jest; assertions use Jest's `expect` API
- Certification tests for public packages verify contract compliance
- All tests must pass before merging

## Pull Request Process

1. Ensure all tests pass: `npm test`
2. Ensure lint passes: `npm run lint`
3. Ensure format is correct: `npm run format:check`
4. Update CHANGELOG.md if applicable

## Release Process

Release candidates follow semantic versioning (semver). The protocol version and SDK version are kept in sync.
