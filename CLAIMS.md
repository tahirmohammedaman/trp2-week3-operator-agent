# Claims, gaps and a note to the owner

## Claims and where each one is shown

| Claim | File |
|---|---|
{{claims}}

## Known gaps

**The market**

- The 32 teams, the owner and the staff are simulated, and we wrote them. Our market shares our blind spots: three live runs found failures that it had not shown ([FAILURES.md](FAILURES.md)).
- The people in our market answer from written texts. They do not negotiate for long, change their mind for no reason, or write in another language.
- We changed two rules of our own market after the second full run, and both changes make it easier: customers stop repeating the same sentence, and two mails that both mention a call are no longer copies. The run from before is in [evals/evidence/second-full-week](evals/evidence/second-full-week): 27 of 32 teams, 3 violations.
- Posts reach nobody in our market. We can show that they are true and within the rules, not that they bring customers.

**Delivery**

- Orders go through the delivery channel in the registry, with the fields of the Factory contract, and are tracked until they are live. The world on the other side is simulated. The real delivery harness of Week 2 was not called, and no code was built for these orders.

**Numbers**

- Codex reports tokens and no price, because it runs on a subscription. All dollar figures cover the Claude calls only, so the real cost is higher.
- Each case ran three times per version, a few ran five times. Three passes out of three do not prove that a case never fails.
- The before and after comparison removes one mechanism at a time from today's code. It does not run the old code.
- The four weeks were run once per version, not several times. The forecast is scored on that one run.

**Behaviour**

- Commitments are never cut from a context, so with many open promises that block can go over its budget. The trace shows when.
- If Codex is out of quota, the auditor falls back to Claude. The writer and the reader then come from the same maker, and an invented sentence is more likely to pass.
- The auditor reads every draft. If it cannot answer, a draft with a claim, a price or a percentage is held, and any other draft leaves after the code checks alone.
- Only pilot orders and discounts can wait for the owner. There is no setting that holds ordinary mail for approval.
- Rules that code must check are found by patterns in the text. A requirement or a claimed discount in unusual words depends on the model alone.
- If two rules of the owner contradict each other, the agent takes the stricter one and asks. It can lose a sale this way. In two live runs a company of eight wanted to order, the owner's rule asked for a written approval, and the owner refused to give one because ordinary orders need none.
- One process serves one business. All agents share it, so a crash pauses everything until the restart.

## Note to the owner

Selam, before you let this run without looking:

1. **Read what it sent every day for the first week.** It answers customers without asking you, and it cannot hold ordinary mail for your approval yet. If you want that first, have it built before you start.
2. **Read the channel once a day.** Discounts, small companies and things we cannot do wait there for you. A request nobody answers is a customer nobody answers.
3. **When you add a rule, say what happens to the cases it catches.** "No order without my approval" needs someone who gives the approval. This is where it lost customers in the live runs.
4. **Do not raise the number of pilots per week before the real delivery harness is connected.** Until then nobody has shown that the work gets done in time.
5. **Your stop switch works at once.** It also leaves customers without an answer, so tell someone when you use it.

I would trust it today with answers, quotes at the listed price and opt-outs. I would not yet trust it with a customer who negotiates, or with two rules that disagree.
