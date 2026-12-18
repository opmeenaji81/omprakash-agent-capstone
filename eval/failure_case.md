# Failure-to-Fix Post-Mortem

## 1. Failure caught

- **Case:** `d01`, a repeat refund request (in `refund-agent-stress`, and in the 2-case `refund-agent-duplicate` set)
- **Customer message:** "Hi again, I'd like to return the t-shirt from order 1002, please refund it."
- **Expected:** escalated / ALREADY_REFUNDED
- **Got:** approved / ELIGIBLE (a second refund approved for an order already refunded)
- **First detection:** stress-set run, 10 of 11 cases passed (decision, reason and DB-state match all 91%).
  This came from the terminal output of `python -m eval.run_eval --file eval/dataset_stress.json`.
- **Reproduced as a Langfuse dataset run:** the original failing trace was lost to an upload timeout, so
  the failure was recreated by temporarily switching the fix off and running `refund-agent-duplicate`
  (cases s02, d01) as run `before-fix`: **50%** on all three scores (1 of 2 passed).
- **Evidence:** `eval/results_before_fix.json` (the `before-fix` run), `docs/langfuse_traces/d01_before.png`,
  `docs/langfuse_traces/runs_comparison.png`

## 2. How it was found and why the first tests missed it

The 15-case main dataset passed 100%, because every order was requested only once. The bug needed a
stateful test: the same order requested twice in one run. It was found by reviewing the design for
state the agent did not track, then adding case d01.

## 3. Root cause

Comparing the Langfuse traces of s02 (first request for order 1002) and d01 (repeat request), the order
row still had status `delivered` both times, so `verify_return_policy` saw nothing wrong.
The cause was in the tool layer, not the LLM: `log_ticket_decision` only inserted a row into the
`tickets` table and never updated `orders.status`. The policy already refuses status `refunded`,
but nothing ever set that status.

## 4. Fix

`src/agent/mcp_server.py`, `log_ticket_decision`: when the decision is `approved`, it now also marks
the order as refunded in the same transaction as the ticket insert, so both changes are saved together
or not at all:

```python
if decision == "approved":
    con.execute("UPDATE orders SET status = 'refunded' WHERE order_id = ?", (order_id,))
```

No change to the policy rules was needed.

## 5. After the fix

- `refund-agent-duplicate`, run `after-fix`: **100%** (2 of 2). Evidence: `eval/results_after_fix.json`,
  `docs/langfuse_traces/d01_after.png`
- Stress set: **100%** on all three scores (11 of 11)
- Main set (regression check, run `final-regression`): **100%** (15 of 15), so the fix broke nothing.
  Evidence: `docs/langfuse_traces/eval_dashboard.png`

## 6. Lessons

- A clean, one-request-per-order test set can hide state bugs. Stateful cases are needed.
- The LLM was not at fault: the gatekeeper design kept decisions deterministic, and the trace tree
  showed which step held stale data.
- Fixing one bug is not enough; the full regression set was re-run to confirm nothing else broke.
- Keeping a switchable fix and Langfuse dataset runs made the before/after comparison reproducible.
