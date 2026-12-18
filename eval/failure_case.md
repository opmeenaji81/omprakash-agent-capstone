# Failure-to-Fix Post-Mortem

## 1. Failure caught

- **Dataset / case:** `refund-agent-stress`, case `d01` (a repeat refund request)
- **Customer message:** "Hi again, I'd like to return the t-shirt from order 1002, please refund it."
- **Expected:** escalated / ALREADY_REFUNDED
- **Got:** approved / ELIGIBLE (a second refund approved for an order already refunded)
- **Scores before the fix:** decision_match 91%, reason_match 91%, db_state_match 91% (10 of 11 passed)
- **Evidence:** `eval/results_before_fix.json`, `docs/langfuse_traces/d01_before.png`

## 2. Root cause

All 15 clean cases in the main dataset passed, because each order was requested only once.
The bug only appeared with a stateful test: the same order requested twice in one run.

Comparing the Langfuse traces of case s02 (first request for order 1002) and d01 (repeat request),
the order row still had status `delivered` both times, so `verify_return_policy` saw nothing wrong.
The cause was in the tool layer, not the LLM: `log_ticket_decision` only inserted a row into the
`tickets` table and never updated `orders.status`. The policy already refuses status `refunded`,
but nothing ever set that status.

## 3. Fix

`src/agent/mcp_server.py`, `log_ticket_decision`: when the decision is `approved`, it now also runs
`UPDATE orders SET status = 'refunded'` in the same transaction as the ticket insert, so both
changes are saved together or not at all. No change to the policy rules was needed.

## 4. After the fix

- Stress set: decision_match / reason_match / db_state_match **100%** (11 of 11 passed)
- Main set (regression check): **100%** (15 of 15 passed), so the fix broke nothing
- **Evidence:** `eval/results_after_fix.json`, `docs/langfuse_traces/d01_after.png`

## 5. Lessons

- A clean, one-request-per-order test set can hide state bugs. Stateful cases are needed.
- The LLM was not at fault: the gatekeeper design kept decisions deterministic, and the trace
  tree showed exactly which step held stale data.
- Fixing one bug is not enough; the full regression set was re-run to confirm nothing else broke.
