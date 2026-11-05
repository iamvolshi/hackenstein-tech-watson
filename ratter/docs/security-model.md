# RATTER Security Model & Access Control

## 1. Roles & RBAC Matrix
RATTER enforces explicit roles across every API endpoint:
- **Viewer**: Read dashboards, non-restricted events, and timelines.
- **Analyst**: Viewer privileges + create session comparisons, annotations, and standard exports.
- **Operator**: Analyst privileges + submit low and moderate-risk administrative commands and acknowledge alerts.
- **Approver**: Review and approve/reject commands requiring multi-person authorization.
- **Administrator**: Manage runtimes, retention policies, and high-risk command configurations.
- **Auditor**: Inspect all audit trails, cryptographic evidence packages, and system logs.
- **Security Administrator**: Manage runtime public keys, credential revocation, and restricted event policies.

## 2. Multi-Person Approval Policy
- High-risk and critical-risk commands (`runtime.shutdown`, `session.terminate`, `access.revoke`) enforce 2-person approval.
- **Separation of Duties**: The operator submitting a command cannot approve their own request.

## 3. Data Protection & Redaction
- Restricted fields and sensitive payloads are masked during export unless requested by authorized Security Administrators.
- Redacted fields are stamped with `[REDACTED BY EXPORT POLICY]` without altering stored historical records.
