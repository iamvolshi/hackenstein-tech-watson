# Support Policy

## Supported Release Line

**1.x** — Active support

The 1.x release line is the currently supported version of Watson.

## Patch Policy

Patch releases (1.0.1, 1.0.2, etc.) include:

- Bug fixes
- Security patches
- Documentation improvements
- Internal implementation changes

Patch releases do not introduce new features or API changes. They are backward compatible with all 1.x consumers.

## Security Fixes

Security vulnerabilities are addressed with the highest priority. Security patches are released as patch versions on the 1.x line.

Consumers should upgrade to the latest patch release immediately upon security advisory publication.

## End-of-Life Expectations

- The 1.x line will receive support for a minimum of 24 months from the GA release date (2026-07-29)
- End-of-life announcements will be published at least 6 months in advance
- After end-of-life, no further patches or security fixes will be released
- Consumers are encouraged to migrate to newer major versions before end-of-life

## Maintenance Branch

All maintenance releases originate from the `release/1.x` branch.

```
main          ──────────────────►  (future development)
                \
release/1.x      ──► 1.0.0 ──► 1.0.1 ──► 1.0.2 ──► ...
```

Bug fixes and security patches are backported to `release/1.x` and released as patch versions.

## Reporting Issues

Issues should be reported through the project's issue tracker:

https://github.com/ArchePersona/watson/issues

Security vulnerabilities should be reported privately through the security advisory system.
