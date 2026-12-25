# Cedarline evidence catalogue
## delivery-harness
- ev-gate — A separate examiner supplies checks for the release gate (`src/harness/gate/gate.py`).
- ev-change-live — The previous service stays up during the new version’s health check (`src/harness/deploy/supervisor.py`).
- ev-idempotent-writes — Retries reuse saved decisions and write keys (`src/harness/kit/runtime/glue.py`).
- ev-audit-ledger — Release records can be matched to ledger entries by order and commit (`scripts/check_records.py`).
- ev-handoff — A restart can retry a pending handoff after a change (`tests/test_recovery.py`).
## triage-report
- ev-triage-sample — A sample ranks a broken export first, flags an unclear retry for review and closes a duplicate ticket.

We offer no on-prem installation, HIPAA or SOC 2 certification, native app builds, access to live patient or payment data, or guaranteed uptime.
