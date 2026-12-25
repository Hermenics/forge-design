# Agent applications in the terminal

Choose the composer and history model together. Give multiline editing,
submission, cancellation and history navigation distinct actions. Offer slash
commands, file references, attachments, model or agent switching only when they
affect real behavior. When autocomplete consumes navigation or submission keys,
make that focus visible and give users a predictable way back to their draft.

Represent runs and tool calls from application events. Keep queued, running,
awaiting approval, succeeded, denied, failed and cancelled distinguishable where
they apply. Keep task identity attached to each update. Associate parallel tool
output with its own tool and run, retain a compact summary and make details
reachable. Render partial text safely; preserve indentation in code and keep
long diffs inspectable. Show context and resource estimates only when there is
data for them.

At an approval, show the operation, its target, its important effects and what
permission the response grants. Bind a decision to the pending operation and
make denial as reachable as approval. Cancellation invalidates pending approvals
and late results. Preserve the outcome and the next available action on errors.
When switching sessions, identify whether the previous run continues, stops or
needs attention. Keep simulated runs visibly simulated and avoid accidental
real tool calls in offline demos.

Verify an incomplete stream, at least one consequential decision and a stopped
or failed task. Resize while work is active and confirm that selection, approval
target and output history survive. Revisit a prior session after cancellation.
Capture the composer and at least one execution state in the actual terminal.
