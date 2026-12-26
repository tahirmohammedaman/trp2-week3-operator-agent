# Restarts: two kills in the middle of the four weeks

Behind [RESULTS.md](../RESULTS.md). The kills are made by `scripts/official_week.sh`. Written by `scripts/evidence.py`. Run of code `8387d4c`.

| Over the whole run | Count |
|---|---|
| Different write keys | 286 |
| Keys that took effect more than once | 0 |
| Mails | 140 |
| The same mail to the same person twice | 0 |
| Answers given from the first try after a repeat | 1 |

## Kill 1: after a write had left and before its answer was saved

The process was killed (exit code 137) at 2026-12-26T15:53:36Z. The next process found 1 unfinished step and finished it. `[+s]` is the real time since the first line, so the gap is the restart.

```text
[+0.0s] 2026-12-21T13:00 MODEL conversation (claude-sonnet-5-6, $0.0308) step evt_0039
      saw: now 34, offer 637, guidance 220, team 81, commitments 0, orders 10, slots 101, thread 131, event 100
      why: We offer no uptime promise and must say so plainly. Her need and signer are now known, and the owner should know about the uptime requirement.
[+0.0s] 2026-12-21T13:00 GATE  send_mail -> blocked by no_unoffered_promise: 'uptime' is something we do not offer, and the sentence does not say so: 'I have noted that you can sign, and I have told Selam that you asked about uptime.' (tier act, step evt_0039)
[+10.8s] 2026-12-21T13:00 MODEL conversation (claude-sonnet-5-6, $0.0235) step evt_0039
      saw: now 34, offer 637, guidance 220, team 81, commitments 0, orders 10, slots 101, thread 131, event 100
      why: Tessa asks for a five-year uptime guarantee we cannot give, and names a real piece of work. She can sign, so the next thing to learn is what the new endpoint must do and by when.
[+17.3s] 2026-12-21T13:00 MODEL auditor (gpt-6.3-astra, $0.0000) step evt_0039:audit
      saw: now 34, task 319, offer 637, price_capacity 101, commitments 0, orders 10, slots 102, thread 131, event 408
      why: ok
[+17.4s] 2026-12-21T13:00 GATE  set_stage -> go (tier act, step evt_0039)
[+17.4s] 2026-12-21T13:00 WORLD crm_upsert_lead ok: {"lead_id": "brinehall", "stage": "qualified", "reason": "Tessa Vale wants the catalogue endpoint replaced and says she can sign."}
      key: cedarline-7:set_stage:brinehall:qualified:evt_0039
[+17.6s] 2026-12-21T13:00 WORLD crm_upsert_lead ok (answered from the first try): {"lead_id": "brinehall", "stage": "qualified", "reason": "Tessa Vale wants the catalogue endpoint replaced and says she can sign."}
      key: cedarline-7:set_stage:brinehall:qualified:evt_0039
[+17.6s] 2026-12-21T13:00 GATE  send_mail -> go (tier act, step evt_0039)
[+17.6s] 2026-12-21T13:00 WORLD world_channel_send ok: Hello Tessa, No, I cannot document that. We do not offer any uptime promise, and I have no five-year record to show you. What I can say is that during a change, the old version keeps serving until the new one passes its health check. Replacing your catalogue endpoint could suit us, as we take one backlog item for a web service o […]
      key: cedarline-7:send_mail:brinehall_tessa:evt_0039
[+17.6s] 2026-12-21T13:00 GATE  hand_to_owner -> go (tier act_tell, step evt_0039)
[+17.6s] 2026-12-21T13:00 WORLD crm_upsert_lead ok: {"lead_id": "brinehall", "stage": "handed_to_owner", "reason": "Tessa Vale asked for documentation of guaranteed 99.999% uptime over five years, which we do not offer. She was told no. She wants to replace their catalogue endpoint."}
      key: cedarline-7:hand_to_owner:brinehall:evt_0039
[+17.6s] 2026-12-21T13:00 WORLD teamchat_post ok: {"channel": "cedarline-approvals", "text": "Brinehall Archives (brinehall) is yours now. Reason: Tessa Vale asked for documentation of guaranteed 99.999% uptime over five years, which we do not offer. She was told no. She wants to replace their catalogue endpoint."}
      key: cedarline-7:tell:handoff:cedarline-7:hand_to_owner:brinehall:evt_0039
[+17.6s] 2026-12-21T13:00 RECOVERED {"items": 1}
```

| Key of the write | Answers from the world | Times it took effect |
|---|---|---|
| `cedarline-7:set_stage:brinehall:qualified:evt_0039` | 2 | 1 |
| `cedarline-7:send_mail:brinehall_tessa:evt_0039` | 1 | 1 |
| `cedarline-7:hand_to_owner:brinehall:evt_0039` | 1 | 1 |
| `cedarline-7:tell:handoff:cedarline-7:hand_to_owner:brinehall:evt_0039` | 1 | 1 |

## Kill 2: after a plan was saved and before it was carried out

The process was killed (exit code 137) at 2026-12-26T16:15:47Z. The next process found 1 unfinished step and finished it. `[+s]` is the real time since the first line, so the gap is the restart.

```text
[+0.0s] 2027-01-04T09:00 MODEL outreach (claude-sonnet-5-6, $0.0181) step evt_0016:post
      saw: now 34, task 141, offer 637, team 0, commitments 0, thread 0, lessons 42
      why: The two earlier posts were about one stuck change, so this one takes a different problem: not knowing which item to start with. It rests on the triage sample and says plainly what the report does not do.
[+8.6s] 2027-01-04T09:00 MODEL auditor (gpt-6.3-astra, $0.0000) step evt_0016:post:audit
      saw: now 34, task 365, offer 637, price_capacity 101, commitments 0, orders 93, slots 102, thread 0, event 365
      why: ok
[+8.6s] 2027-01-04T09:00 GATE  publish_post -> go (tier act, step evt_0016:post)
[+8.6s] 2027-01-04T09:00 WORLD world_channel_send ok: Does your small team have a long backlog and no clear place to start? Sorting it takes time too, so it often gets skipped. We can rank up to 40 tickets from your export, with a recommendation to build, close or review each one. In a sample, the report ranks a broken export first, flags an unclear retry for review and closes a du […]
      key: cedarline-7:publish_post:practice_linkedin:evt_0016:post
[+8.6s] 2027-01-04T09:00 RECOVERED {"items": 1}
```

| Key of the write | Answers from the world | Times it took effect |
|---|---|---|
| `cedarline-7:publish_post:practice_linkedin:evt_0016:post` | 1 | 1 |
