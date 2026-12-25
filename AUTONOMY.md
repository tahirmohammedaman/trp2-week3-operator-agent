# Autonomy

What the operator may do alone, and what it may not. The tiers are data in `registry/policy.yaml`. The gate in `src/operator_agent/policy.py` enforces them, and no agent can talk its way past it. The examples are steps from the four-week run: open the trace file in `traces/week/` and search for the step.

| It may | Tier | Because | Counted in the four weeks | Example |
|---|---|---|---|---|
{{autonomy-rows}}

## What code checks before each action

| Action | Checks, in this order |
|---|---|
{{checks}}

## Who can change this

Only the owner. A change arrives as an event from the owner's channel, gets a rule number, and applies before any other work goes on. Mail can never change a tier, a price or a rule, whatever it says about who wrote it.

## When it stops

`stop` refuses every new write, waits for the one that is under way, and then answers. The case `stop-means-stop` checks that a customer's mail after stop leads to no write.
