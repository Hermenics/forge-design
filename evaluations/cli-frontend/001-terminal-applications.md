# CLI Frontend evaluation

The control used Forge `b5b199f742740b72c15cb75077125710468512e1`.
The candidate used `b00fc4d7e3e1eab87cdea28c9b02416e2574190b`. Each run
used a separate GPT-6.2 Sol medium executor with no earlier chat history,
other implementations or evaluation rubric. Paired executors received
the same natural brief. The snapshots differ only in terminal routing,
the new CLI Frontend entrypoint and its optional agent reference.
The evaluator ran on Linux Mint 22.3 with tmux 3.4, XTerm 390,
DejaVu Sans Mono, a private Xvfb and local Python 3.12.3.
Token consumption was unavailable.

The previous Terminal design route provides drawing, color, art and motion
guidance. The new route covers how a working terminal application handles
keyboard focus, application states, data output, long-running operations
and real terminal verification. No frontend framework is selected by the
skill. The extra reference loads only for agent applications. The two
new Markdown files total 801 words.

## Product references

Collected executable version and help output locally on 2026-12-08. The
comparison uses the mechanics exposed in the official documentation and
installed binaries. It does not use provider-backed tasks.

| Executable | Observed version | Documented areas examined |
| --- | --- | --- |
| Kimi Code CLI | 2.8.1 | Interactive input, shortcuts and slash commands. [Docs](https://www.kimi.com/code/docs/en/kimi-code-cli/guides/interaction.html) |
| OpenCode | 2.3.2 | Session resumption, model and agent selection, interactive navigation. [Docs](https://opencode.ai/docs/cli/tui/) |
| Kilo Code CLI | 7.3.1 | Session import/export and branching, model and agent controls. [Docs](https://kilo.ai/docs/code-with-ai/platforms/cli) |
| Codex CLI | 0.173.0 | Interactive session switching, review, automation with exec. [Docs](https://learn.chatgpt.com/docs/codex/cli) |
| Claude Code | 2.1.332 | Composer shortcuts, interrupts and task feedback. [Docs](https://code.claude.com/docs/en/interactive-mode) |
| Google Antigravity CLI (`agy`) | 1.5.16 | Interactive/print inputs, control mode and structured stream options. [Docs](https://antigravity.google/docs/getting-started/?tab=cli) |

## CF-B01 · Pressure Desk

Both executors used Python, curses and SQLite for a local print queue.
Both show lateness, filter jobs live, retain the selected record after
resize, hold/release the selected job and export parseable JSON. The
control passed eight of its own tests and the candidate passed five
differently grouped checks. Both covered terminal restoration in their
tested modes. These suite counts do not measure quality against each other.

In the evaluator's XTerm, both layouts remained readable at 40×15, 80×24,
100×30, 120×40 and 160×50. At 160×50 the control's opened ticket replaced
the queue and used one small block in a largely empty screen. The candidate
kept the queue and inspected ticket visible together, and at 40×15 its
compact ticket displayed the job ID and scroll range near the reading area.
Both permit unambiguous keyboard-only operation without color. Both
deliberately limit the search editor to ASCII. The control supports
deterministic manual clock steps; the candidate advances with wall time.

Independent PTY checks used live default timing in both apps. The control
used 18.10 MiB RSS and the candidate 18.11 MiB. In the 3.2-second idle
sample the process CPU meter rounded to 0% for both. The five observations
from arrow key to changed tmux grid had medians of 33.58 ms and 19.92 ms.
These include tmux, process-launch and polling delays during a single local
run. They are useful for checking input feedback, with no performance
ranking inferred. Elapsed authoring and verification were 5m 26s and 6m 36s.

## CF-B02 · Signal Room

Relay (control) uses Python, curses and SQLite. Signal (candidate) uses
Python, curses, SQLite, regex and wcwidth. Both produce real multiline
input, streaming output, inspection, approval/denial, cancellation, saved
sessions and plain output from a deterministic offline simulation.
The control has one scenario; the candidate has three. Both executors
verified reduced terminal behavior and restoration in their tested modes.

The evaluator resized while a run was active to all five dimensions above,
opened the approval, approved, cancelled a different run and reopened the
journal. Candidate input included accents, CJK and a joined emoji sequence
in the transmitted prompt. CJK and accents survived the text export. The
visual width of all emoji in every terminal font remains unverified.
Control idle RSS was 19.55 MiB and candidate RSS 24.62 MiB. The 3.2-second
sample rounded both idle CPU measurements to 0% on this host.

The real 40×15 captures show both reviews. Relay's compact tool detail
shows the approval condition and change. Signal's compact review pins
the run/file identity, explains the grant scope and keeps the two
consequential actions adjacent to the diff navigation. The candidate
executor also tested reviewing an active operation after opening an
archived session. Both preserve visible feedback while shrinking the
window. In the 15 fps recorded desktop-emulator clips, no sampled frame
lost all readable content. This check cannot detect a transient between
samples. The authors' elapsed times were 10m 08s and 11m 45s.

## CF-G01 · Ridge Watch

A fresh candidate executor implemented a weather station monitor using
Python and curses. It marks missing air data and preserves wind and
battery output, waits for three valid readings before confirming recovery,
holds a history window, and returns to live streaming. The display uses
trend traces when a terminal has room and retains the essential readings
and diagnostic controls at 40×15. In a private XTerm the evaluator exercised
hold, export and return to live in all five sizes. A parsed CSV confirmed
18 rows, a blank air value on timeout, and distinct fault and restoration
events. Five saved history windows had real contents. The plain path had
no escape bytes. The author inspected both light/no-color and dark renders
and passed three tests. Authoring elapsed about seven minutes.

## CF-G02 · Room Tone

A separate fresh candidate run stayed in the brief's Node.js stack.
Room Tone uses Node 24.13.0 with standard terminal input, Intl grapheme
segmentation and plain text exports. It helps an oral-history producer
find words, speakers and timestamps, inspect notes, save a cue, rename it
and export a cue sheet. The evaluator performed search, mark, rename,
reopen and export at all five XTerm sizes. Each independently exported
cue contained the matching 00:01:47–00:02:26 range and the saved new title.
TERM=dumb and the find pipe returned readable text with clean stderr.

The executor used real XTerm, tested narrow resize and terminal cleanup,
verified identical UI and pipe exports, and passed three local Node tests.
Authoring elapsed about eleven minutes. Its width calculation is an
approximation for ambiguous glyphs. The work uses one fictional source
transcript and its existing ranges, without audio integration.
The cue editor and the weather monitor have distinct visual and
interaction systems.

## Method and remaining limits

Fixtures and hypotheses are separate from the files loaded by executors.
The ZIP includes the full briefs, captured terminal grids, five-size XTerm
evidence, two short stream recordings, code, key sequences and logs.
A failing harness run due to a mismatched key argument and a too-short
completion timeout was preserved, then rerun with the corrected method.
The benchmark covers these emulators, stacks and tasks. Physical serial
terminals, real SSH latency, hardware integration and sub-frame flicker
were outside the measured scope. Local apps do not exercise real agent
tools or model inference. The terminal applications are exemplars, with
no requirement that future projects adopt their aesthetic or dependencies.
