# SHERLOCK Demo Verification Gate

## Purpose

The verification gate proves whether the current SHERLOCK build is safe to deploy and safe to demonstrate. It prevents regressions from reaching production by running deterministic checks before any deployment occurs.

One command verifies the full repository. A failed verification blocks Firebase Hosting deployment.

## Verification Modes

### `npm run verify:fast`

Rapid local development checks. Runs deterministic tests only.

**Stages:**
1. Frontend synchronization check
2. Frontend syntax check
3. Verification runner tests (self-inclusion)
4. Ingestion model tests
5. Investigation model tests
6. Artifact inventory tests
7. Timeline tests
8. Workspace presentation tests
9. Report materialization tests

**Runtime:** ~5 seconds

### `npm run verify:full`

Complete repository verification required before merging or deployment.

**Includes everything in `verify:fast`, plus:**
10. Functions dependency verification
11. Backend Jest suite
12. Firestore rules test suite
13. Playwright browser suite

**Runtime:** ~30-60 seconds (excluding Playwright network time)

### `npm run verify:demo`

Pre-demonstration verification. Includes everything in `verify:full`, plus environment-dependent demonstration checks.

**Additional stages (conditional):**
14. Non-admin smoke test (requires Firebase credentials or emulator)
15. Recovery inventory audit (requires Firebase credentials or emulator)

**Conditional checks** are classified as:
- **required**: Must pass or verification fails
- **conditional**: Runs only when its environment is available
- **informational**: Cannot hide a required failure

## Local Setup

```powershell
cd D:\SHERLOCK

# Install dependencies
npm ci
npm --prefix functions ci
npx playwright install

# Run verification
npm run verify:fast
npm run verify:full
npm run verify:demo
```

On Linux (CI), Playwright browsers need system dependencies:

```bash
npx playwright install --with-deps
```

## CI Verification

The GitHub Actions workflow (`.github/workflows/verify.yml`) runs parallel verification jobs:

| Job | Node Version | Stages |
|-----|-------------|--------|
| `frontend-verification` | 22 | Frontend sync, syntax, all root deterministic tests |
| `functions-verification` | 24 | Backend Jest, Firestore rules tests |
| `browser-verification` | 22 | Playwright browser suite |
| `verification-gate` | - | Requires all above jobs |

**Triggers:**
- Pull requests targeting `main`
- Pushes to `main`
- Manual workflow dispatch

## Deployment Gate

The deployment workflow (`tools/deploy.mjs`) runs `verify:fast` before deploying Firebase Hosting. This ensures frontend synchronization, syntax, and all root deterministic tests pass before any deployment.

The CI verification workflow (`verify.yml`) provides the full verification gate with backend and browser tests.

**Deployment is blocked when:**
- Frontend files are not synchronized
- JavaScript syntax is invalid
- Any required test fails
- A required dependency is missing

## Conditional Checks

Demo mode includes environment-dependent checks that may be skipped:

| Check | Condition | Skip Reason |
|-------|-----------|-------------|
| Non-admin smoke test | `FIREBASE_SERVICE_ACCOUNT` or `FIREBASE_EMULATOR_HUB` | No credentials available |
| Recovery inventory audit | `FIREBASE_SERVICE_ACCOUNT` or `FIREBASE_EMULATOR_HUB` | No credentials available |

**Skipped checks are never reported as passed.** The summary distinguishes:

```
PASS       — All required checks succeeded
FAIL       — A required check failed
SKIPPED    — An environment-dependent check could not run
```

## Truthfulness Contract

The verification gate follows SHERLOCK's truthfulness principles. It never claims "all tests passed" or "demo-ready" when required checks were skipped.

**Allowed summaries:**
- `FAST VERIFICATION PASSED` — All required fast-mode checks completed
- `FULL VERIFICATION PASSED` — All required full-mode checks completed
- `DEMO VERIFICATION INCOMPLETE` — Required checks passed but some conditional checks were skipped
- `VERIFICATION FAILED` — A required check failed, deployment is blocked

## Failure Diagnosis

When a stage fails, the output includes:

```
[FAIL  ] Stage name

Command:
  <the command that failed>

Exit code:
  <nonzero exit code>

stderr (last 40 lines):
  <diagnostic output>
```

### Common failures

| Failure | Fix |
|---------|-----|
| Frontend synchronization | Run `npm run frontend:sync` then re-verify |
| Frontend syntax | Fix the JavaScript syntax error in `src/` |
| Functions dependencies | Run `npm --prefix functions ci` |
| Backend Jest suite | Fix the failing test in `functions/__tests__/` |
| Firestore rules tests | Fix the rules test or update Firestore rules |
| Playwright tests | Check the live site or fix the browser test |

## Playwright Artifacts

When Playwright tests fail in CI, the workflow uploads diagnostic artifacts:

- `playwright-report/` — HTML test report
- `test-results/` — Screenshots, traces, and videos from failed tests

These are available in the GitHub Actions run summary under "Artifacts".

## Node Version Requirements

| Package | Node Version |
|---------|-------------|
| Root (frontend, tools) | 22 |
| Functions (backend) | 24 |

The CI workflow uses separate jobs with the correct Node versions for each package.

## Branch Protection

Recommended GitHub branch protection settings:

- Require "SHERLOCK Verification" workflow before merging
- Require branches to be up to date before merging
- Block merging when verification fails
- Do not require deployment itself as a merge condition

## Adding New Stages

To add a new verification stage:

1. Define the stage in `tools/verification/stages.mjs`
2. Add it to the appropriate mode array (`FAST_STAGES`, `FULL_EXTRA_STAGES`, or `DEMO_EXTRA_STAGES`)
3. Add tests in `tests/verification-runner.test.mjs`
4. Update the stage count assertions if needed

For conditional stages (environment-dependent), use the `condition` parameter:

```js
runStage({
  label: "My conditional check",
  command: "npm",
  args: ["run", "my-check"],
  required: false,
  condition: async (rootDir) => {
    return !!process.env.MY_REQUIRED_VAR;
  },
  conditionLabel: "MY_REQUIRED_VAR not set",
})
```

For required preconditions that should FAIL (not skip), use `requiredCondition`:

```js
runStage({
  label: "My required check",
  command: "node",
  args: ["-e", "process.exit(0)"],
  required: true,
  requiredCondition: async (rootDir) => {
    try {
      await fs.access(path.join(rootDir, "required-dir"));
      return true;
    } catch {
      return false;
    }
  },
  requiredConditionMessage: "required-dir not found. Run: setup-command",
})
```
