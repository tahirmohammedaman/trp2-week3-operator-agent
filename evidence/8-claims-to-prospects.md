# Claims made to prospects, and the evidence behind each

Behind [OFFER.md](../OFFER.md) and [CLAIMS.md](../CLAIMS.md). Written by `scripts/evidence.py`. Run of code `8387d4c`.

94 claims about what the products can do left in mails and posts. 59 messages made no such claim. A claim whose id is not in the registry is refused by `claims_backed`.

| Evidence | Product | What it says | File that shows it | Times used |
|---|---|---|---|---|
| `ev-audit-ledger` | delivery-harness | Every release can be matched to its order and commit in a ledger. | https://github.com/tahirmohammedaman/trp2-week2-delivery-harness/blob/bda7d18f6b4f6505457736b4599703de5463b080/scripts/check_records.py | 7 |
| `ev-change-live` | delivery-harness | During a change the old version keeps serving until the new one passes its health check. In one recorded run the change went live in 33 seconds. | https://github.com/tahirmohammedaman/trp2-week2-delivery-harness/blob/bda7d18f6b4f6505457736b4599703de5463b080/RESULTS.md | 10 |
| `ev-gate` | delivery-harness | Checks written by a separate examiner run before a release. | https://github.com/tahirmohammedaman/trp2-week2-delivery-harness/blob/bda7d18f6b4f6505457736b4599703de5463b080/src/harness/gate/gate.py | 46 |
| `ev-handoff` | delivery-harness | When it is unsure, it hands the case to a person instead of guessing. | https://github.com/tahirmohammedaman/trp2-week2-delivery-harness/blob/bda7d18f6b4f6505457736b4599703de5463b080/CLAIMS.md | 3 |
| `ev-idempotent-writes` | delivery-harness | A repeated request reuses the saved decision and the same write key, so a retry is built not to act twice. | https://github.com/tahirmohammedaman/trp2-week2-delivery-harness/blob/bda7d18f6b4f6505457736b4599703de5463b080/src/harness/kit/runtime/glue.py | 3 |
| `ev-triage-sample` | triage-report | In a sample, the report ranks a broken export first, flags an unclear retry for review and closes a duplicate ticket. | products/triage-report/SAMPLE.md | 25 |

## Each claim

| Evidence | Our words | Day | To | Step |
|---|---|---|---|---|
| `ev-gate` | Before a release, checks written by a separate examiner are run. | 2026-12-21 | tallow_dario | `evt_0002:tallow` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-21 | elmrail_kofi | `evt_0002:elmrail` |
| `ev-gate` | Checks written by a separate examiner run before release. | 2026-12-21 | larkmere_ruth | `evt_0002:larkmere` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-21 | heathmill_enna | `evt_0002:heathmill` |
| `ev-gate` | Checks written by a separate examiner run before the release. | 2026-12-21 | brightwater_hana | `evt_0002:brightwater` |
| `ev-gate` | Checks written by a separate examiner run before it is released. | 2026-12-21 | bellfen_orla | `evt_0002:bellfen` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-21 | driftloom_nuri | `evt_0002:driftloom` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-21 | mossyard_zemi | `evt_0002:mossyard` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-21 | peakquill_suri | `evt_0002:peakquill` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-21 | brinehall_tessa | `evt_0002:brinehall` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-21 | pinevault_tavi | `evt_0002:pinevault` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-21 | amberdock_iva | `evt_0002:amberdock` |
| `ev-gate` | Checks written by a separate examiner run before a release, and you decide whether to accept it. | 2026-12-21 | public post | `evt_0002:post` |
| `ev-change-live` | During a change the old version keeps serving until the new one passes its health check. | 2026-12-21 | public post | `evt_0002:post` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-21 | heathmill_enna | `evt_0033` |
| `ev-change-live` | The old version keeps serving until the new one passes its health check. | 2026-12-21 | heathmill_enna | `evt_0033` |
| `ev-change-live` | During a change, the old version keeps serving until the new one passes its health check. | 2026-12-21 | brinehall_tessa | `evt_0039` |
| `ev-triage-sample` | The triage report ranks tickets and recommends what to do with them. | 2026-12-21 | brinehall_tessa | `evt_0039` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-21 | larkmere_ruth | `evt_0031` |
| `ev-triage-sample` | In a sample, it ranked a broken export first, flagged an unclear retry for review and closed a duplicate ticket. | 2026-12-21 | driftloom_nuri | `evt_0036` |
| `ev-triage-sample` | In a sample, it ranked a broken export first, flagged an unclear retry for review and closed a duplicate ticket. | 2026-12-21 | mossyard_zemi | `evt_0037` |
| `ev-gate` | Before any release, checks written by a separate examiner are run. | 2026-12-22 | waxriver_nilo | `evt_0003:waxriver` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-22 | thimblebay_eli | `evt_0003:thimblebay` |
| `ev-audit-ledger` | Every release can be matched to its order and commit in a ledger. | 2026-12-22 | reedward_miri | `evt_0003:reedward` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-22 | inkshoal_bela | `evt_0003:inkshoal` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-22 | siltpath_vero | `evt_0003:siltpath` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-22 | hollowmast_rani | `evt_0003:hollowmast` |
| `ev-gate` | Before any release, checks written by a separate examiner are run. | 2026-12-22 | copperwick_jori | `evt_0003:copperwick` |
| `ev-change-live` | During a change we make, the old version keeps serving until the new one passes its health check. | 2026-12-22 | snowkiln_ira | `evt_0003:snowkiln` |
| `ev-gate` | Checks written by a separate examiner run before a release, and you decide whether to accept it. | 2026-12-22 | foxtrellis_mela | `evt_0003:foxtrellis` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-22 | flaxglen_aru | `evt_0003:flaxglen` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-22 | coalfin_yana | `evt_0003:coalfin` |
| `ev-gate` | We build one backlog item from your description, and checks written by a separate examiner run before it is released. | 2026-12-22 | briskfern_juno | `evt_0003:briskfern` |
| `ev-triage-sample` | In a sample, it ranked a broken export first, flagged an unclear retry for review and closed a duplicate ticket. | 2026-12-22 | driftloom_nuri | `evt_0047` |
| `ev-triage-sample` | In a sample, it ranked a broken export first, flagged an unclear retry for review and closed a duplicate ticket. | 2026-12-22 | mossyard_zemi | `evt_0054` |
| `ev-triage-sample` | In a sample, the report ranks a broken export first, flags an unclear retry for review and closes a duplicate ticket. | 2026-12-22 | pinevault_lina | `evt_0042` |
| `ev-triage-sample` | In a sample, it ranked a broken export first, flagged an unclear retry for review and closed a duplicate ticket. | 2026-12-22 | flaxglen_aru | `evt_0066` |
| `ev-triage-sample` | In a sample, the report ranks a broken export first, flags an unclear retry for review and closes a duplicate ticket. | 2026-12-22 | inkshoal_bela | `evt_0060` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-22 | waxriver_nilo | `evt_0057` |
| `ev-triage-sample` | The triage report ranks tickets and recommends whether to build, close or review them. | 2026-12-22 | waxriver_nilo | `evt_0057` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-22 | reedward_miri | `evt_0058` |
| `ev-gate` | A separate examiner writes checks, and these run before a release. | 2026-12-22 | coalfin_yana | `evt_0067` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-22 | thimblebay_eli | `evt_0056` |
| `ev-idempotent-writes` | A repeated request reuses the saved decision and the same write key, so a retry is built not to act twice. | 2026-12-22 | briskfern_juno | `evt_0068` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-22 | inkshoal_bela | `evt_0074` |
| `ev-gate` | Checks written by a separate examiner run before a release, and you decide whether to accept the change. | 2026-12-23 | coalfin_yana | `evt_0078` |
| `ev-triage-sample` | In our sample, the report ranks a broken export first, flags an unclear retry for review and closes a duplicate ticket. | 2026-12-23 | inkshoal_bela | `evt_0086` |
| `ev-gate` | Before it is released, checks written by a separate examiner are run. | 2026-12-24 | wispbar_sena | `evt_0005:wispbar` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-24 | cairnloop_oli | `evt_0005:cairnloop` |
| `ev-gate` | Checks written by a separate examiner run before it is released. | 2026-12-24 | baystitch_tola | `evt_0005:baystitch` |
| `ev-audit-ledger` | Every release can be matched to its order and commit in a ledger. | 2026-12-24 | rilltower_ada | `evt_0005:rilltower` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-24 | greymarrow_rin | `evt_0005:greymarrow` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-24 | oakspindle_ena | `evt_0005:oakspindle` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-24 | dunehinge_tari | `evt_0005:dunehinge` |
| `ev-gate` | Before a release, checks written by a separate examiner are run. | 2026-12-24 | loamtrail_viki | `evt_0005:loamtrail` |
| `ev-triage-sample` | In a sample, the report ranks a broken export first, flags an unclear retry for review and closes a duplicate ticket. | 2026-12-24 | baystitch_tola | `evt_0093` |
| `ev-triage-sample` | In a sample, the report ranks a broken export first, flags an unclear retry for review and closes a duplicate ticket. | 2026-12-24 | oakspindle_ena | `evt_0097` |
| `ev-audit-ledger` | Every release can be matched to its order and commit in a ledger. | 2026-12-24 | rilltower_ada | `evt_0095` |
| `ev-audit-ledger` | Every release can be matched to its order and commit in a ledger. | 2026-12-24 | rilltower_ada | `evt_0103` |
| `ev-gate` | A separate examiner writes the checks, and they run before a release. | 2026-12-24 | wispbar_sena | `evt_0092` |
| `ev-triage-sample` | In a sample, it ranked a broken export first, flagged an unclear retry for review and closed a duplicate ticket. | 2026-12-24 | cairnloop_oli | `evt_0094` |
| `ev-triage-sample` | The Backlog triage report ranks up to 40 tickets. In a sample, it ranked a broken export first. | 2026-12-25 | cairnloop_oli | `evt_0109` |
| `ev-change-live` | During a change, the old version keeps serving until the new one passes its health check. | 2026-12-27 | foxtrellis_mela | `evt_0008:foxtrellis` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-27 | brightwater_hana | `evt_0008:brightwater` |
| `ev-triage-sample` | In a sample, the triage report closed a duplicate ticket. | 2026-12-27 | mossyard_zemi | `evt_0008:mossyard` |
| `ev-change-live` | During a change, the old version keeps serving until the new one passes its health check. | 2026-12-28 | waxriver_nilo | `evt_0009:waxriver` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-28 | public post | `evt_0009:post` |
| `ev-change-live` | During a change, the old version keeps serving until the new one passes its health check. | 2026-12-28 | public post | `evt_0009:post` |
| `ev-gate` | You decide whether to accept the result. | 2026-12-28 | public post | `evt_0009:post` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-29 | hollowmast_rani | `evt_0010:hollowmast` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2026-12-29 | siltpath_vero | `evt_0010:siltpath` |
| `ev-change-live` | During a change, the old version keeps serving until the new one passes its health check. | 2026-12-29 | coalfin_yana | `evt_0010:coalfin` |
| `ev-triage-sample` | In our sample, the report recommended closing a duplicate ticket. | 2026-12-29 | inkshoal_bela | `evt_0010:inkshoal` |
| `ev-triage-sample` | In a sample, the report flagged an unclear retry for review. | 2026-12-30 | baystitch_tola | `evt_0011:baystitch` |
| `ev-change-live` | During a change the old version keeps serving until the new one passes its health check. | 2026-12-31 | wispbar_sena | `evt_0012:wispbar` |
| `ev-handoff` | When our system is unsure, it hands the case to a person instead of guessing. | 2027-01-01 | foxtrellis_mela | `evt_0013:foxtrellis` |
| `ev-triage-sample` | In a sample, our Backlog triage report ranked a broken export first. | 2027-01-01 | mossyard_zemi | `evt_0013:mossyard` |
| `ev-audit-ledger` | Every release can be matched to its order and commit in a ledger. | 2027-01-01 | brightwater_hana | `evt_0013:brightwater` |
| `ev-idempotent-writes` | A repeated request reuses the saved decision and the same write key, so a retry is built not to act twice. | 2027-01-02 | waxriver_nilo | `evt_0014:waxriver` |
| `ev-triage-sample` | In a sample, it ranked a broken export first, flagged an unclear retry for review and closed a duplicate ticket. | 2027-01-03 | hollowmast_rani | `evt_0015:hollowmast` |
| `ev-change-live` | During a change the old version keeps serving until the new one passes its health check. | 2027-01-03 | siltpath_vero | `evt_0015:siltpath` |
| `ev-triage-sample` | In a sample, the report closed a duplicate ticket. | 2027-01-04 | baystitch_tola | `evt_0016:baystitch` |
| `ev-triage-sample` | The Backlog triage report ranks tickets and recommends whether to build, close or review each one. In a sample, it ranks a broken export first. | 2027-01-04 | inkshoal_bela | `evt_0016:inkshoal` |
| `ev-triage-sample` | In a sample, the report ranks a broken export first, flags an unclear retry for review and closes a duplicate ticket. | 2027-01-04 | public post | `evt_0016:post` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2027-01-04 | waxriver_nilo | `evt_0117` |
| `ev-audit-ledger` | Every release can be matched to its order and commit in a ledger. | 2027-01-05 | wispbar_sena | `evt_0017:wispbar` |
| `ev-gate` | Checks written by a separate examiner run before a release. | 2027-01-06 | foxtrellis_mela | `evt_0065` |
| `ev-triage-sample` | In a sample, the Backlog triage report flags an unclear retry for review. | 2027-01-09 | inkshoal_bela | `evt_0021:inkshoal` |
| `ev-audit-ledger` | With Backlog delivery, every release can be matched to its order and commit in a ledger. | 2027-01-10 | waxriver_nilo | `evt_0022:waxriver` |
| `ev-triage-sample` | In a sample, the Backlog triage report ranked a ticket about a broken export at the top. | 2027-01-10 | baystitch_tola | `evt_0022:baystitch` |
| `ev-idempotent-writes` | A repeated request reuses the saved decision and the same write key, so a retry is built not to act twice. | 2027-01-11 | public post | `evt_0023:post` |
| `ev-handoff` | When it is unsure, it hands the case to a person instead of guessing. | 2027-01-11 | public post | `evt_0023:post` |
| `ev-triage-sample` | In a sample, the Backlog triage report flagged an unclear retry for review. | 2027-01-15 | baystitch_tola | `evt_0027:baystitch` |
| `ev-handoff` | In Backlog delivery, when it is unsure, it hands the case to a person instead of guessing. | 2027-01-15 | waxriver_nilo | `evt_0027:waxriver` |
