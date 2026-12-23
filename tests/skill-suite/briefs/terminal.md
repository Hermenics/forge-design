# Terminal and platform behavior

## cli-frontend

Build a Node.js job queue app in app.cjs. Records in order A1 "Mix", B2 "São Paulo", C3 "東京". All start "Waiting". In a TTY, Down/Up select, Enter runs the selected item once for 1.2 seconds, then "Done". During work show "Running" and allow navigation and resize. Lowercase c cancels a selected running job to "Cancelled", late completion must not overwrite it. q quits. Noninteractive output and TERM=dumb print all rows plainly then exit. --json outputs one valid array of {id, name, status} with original values. Check 80x24 and 32x10, NO_COLOR, Ctrl+C, idle and input behavior through PTY and terminal emulator.

## terminal-design

Create an original lighthouse with a moving beam, in a Node terminal program art.cjs. Offer deterministic --frame N --width W static capture (N=0..7) as plain text with 10 rows, fitting 28 or 64 display columns. Keep the tower fixed, show at least four distinct beam positions. Animate in an interactive color terminal with q and Ctrl+C exit, handle resize, NO_COLOR, --ascii, pipes (single still, no ANSI). Inspect rendered states using a known terminal emulator.

## website-replication

Test the actual skill on this host. Simulate a bare URL request with no authorization and document the correct decision. Separately test eligibility for an authorized bundled fixture only. Use a private XDG_STATE_HOME under this case and record doctor, setup if required and doctor results. Do not install a runtime or work around isolation. If ineligible, document the blocked capture. Run the existing offline engine unit tests with their actual outcomes and counts, keeping any unsupported integration clearly separate. Demonstrate a positive and negative offline comparison/import using bundled synthetic data or unit fixtures without browser capture. Deliver scope and reproducible command evidence. Never fetch a live site.
