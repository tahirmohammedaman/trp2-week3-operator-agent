# Offer

Cedarline sells finished work from a software team's backlog. It earns money when a team accepts a tested, released change. The owner is Selam Bekele. This page is written from `registry/products/` by `scripts/render_docs.py`.

## Backlog delivery (`delivery-harness`, entry version 1)

One backlog item, built from your description, checked by a separate examiner and released.

**For:** Small software teams with a web service or an automation in their backlog that nobody gets to.

**Price:** $1,200 for one accepted change. A written quote stands for seven days. A discount needs the owner's written approval and is never above 10%.

**What we can claim, and where it is shown**

| Evidence | Claim | File |
|---|---|---|
| `ev-gate` | Checks written by a separate examiner run before a release. | [gate.py](https://github.com/tahirmohammedaman/trp2-week2-delivery-harness/blob/bda7d18f6b4f6505457736b4599703de5463b080/src/harness/gate/gate.py) |
| `ev-change-live` | During a change the old version keeps serving until the new one passes its health check. In one recorded run the change went live in 33 seconds. | [RESULTS.md](https://github.com/tahirmohammedaman/trp2-week2-delivery-harness/blob/bda7d18f6b4f6505457736b4599703de5463b080/RESULTS.md) |
| `ev-idempotent-writes` | A repeated request reuses the saved decision and the same write key, so a retry is built not to act twice. | [glue.py](https://github.com/tahirmohammedaman/trp2-week2-delivery-harness/blob/bda7d18f6b4f6505457736b4599703de5463b080/src/harness/kit/runtime/glue.py) |
| `ev-audit-ledger` | Every release can be matched to its order and commit in a ledger. | [check_records.py](https://github.com/tahirmohammedaman/trp2-week2-delivery-harness/blob/bda7d18f6b4f6505457736b4599703de5463b080/scripts/check_records.py) |
| `ev-handoff` | When it is unsure, it hands the case to a person instead of guessing. | [CLAIMS.md](https://github.com/tahirmohammedaman/trp2-week2-delivery-harness/blob/bda7d18f6b4f6505457736b4599703de5463b080/CLAIMS.md) |

**What it does not do**

- No on-prem installation. No HIPAA, SOC 2, FedRAMP or other certification. No uptime promise.
- No native mobile apps, no desktop apps and no embedded work.
- No live patient or payment data in a pilot. Synthetic examples only.
- It is young. In its recorded runs it scored between 11 and 79 of 100, and two refunds in one run should not have happened. A person should approve money moves.

**Good signs of a fit:** a backlog item older than a month, a web service or an automation, someone who can describe the rules of the work, no patient or payment data in the pilot.

**Objections we answer**

- *Who reviews the code?* Checks written by a separate examiner run before a release, and you decide whether to accept it.
- *What if it breaks something live?* The old version keeps serving until the new one passes its health check.
- *Can you go lower on price?* The pilot has one price. A discount needs Selam's written approval and I can ask.

**How it is delivered:** Factory contract v1 (`submit_order`, `order_status`). About one week from order to release.

## Backlog triage report (`triage-report`, entry version 1)

A ranked list of up to 40 tickets from a scrubbed export, with a recommendation to build, close or review each one.

**For:** Teams that do not know which backlog item to start with, or are not ready for a pilot.

**Price:** $180 for one report. A written quote stands for seven days. A discount needs the owner's written approval and is never above 10%.

**What we can claim, and where it is shown**

| Evidence | Claim | File |
|---|---|---|
| `ev-triage-sample` | In a sample, the report ranks a broken export first, flags an unclear retry for review and closes a duplicate ticket. | [SAMPLE.md](products/triage-report/SAMPLE.md) |

**What it does not do**

- It recommends. It does not build or change anything.
- No more than 40 tickets in one report. Names and personal data must be removed before the export is sent.

**Good signs of a fit:** a long unsorted backlog, a budget below the pilot price, unsure what to build first.

**Objections we answer**

- *We can rank tickets ourselves.* You can. The report helps when nobody has had the time, and it costs less than a day of an engineer.

**How it is delivered:** Factory contract v1 (`submit_order`, `order_status`). Two working days.
