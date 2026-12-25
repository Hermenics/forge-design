---
name: cli-frontend
description: Build or refine real terminal application interfaces, including inline CLIs, fullscreen TUIs, and streaming agent frontends. Covers keyboard flows, async state, terminal capabilities, and output consumers.
---

# CLI Frontend

Use this for terminal applications whose primary work is navigating, editing,
monitoring or acting. Use [Terminal design](../terminal-design/SKILL.md) for
display-cell fundamentals, art, color and motion when relevant. Respect the
existing stack and implement in its actual terminal renderer.

## Choose the interaction model

- Keep a command line-oriented when arguments and readable output complete the
  job. Use an inline interface when prompts and results belong in scrollback.
  Use fullscreen when persistent navigation or simultaneous work areas matter.
  A tool can expose both a terminal interface and scriptable commands.
- Identify the frequent task and the action that has consequences. Make the
  current selection, available actions and action results visible where users
  work. At wide sizes, keep detail and status in reading distance. At narrow
  sizes, progressively replace secondary panels with reachable views while
  preserving the selected record, cursor or scroll anchor and active task.
- Give each meaningful operation a keyboard path and an obvious exit. Use one
  coherent focus model for global commands, editing, lists and dialogs. Preserve
  native selection and copy for linear output. If fullscreen mouse reporting
  competes with selection, provide a keyboard route or a way to select normally.

## Implement for the active terminal

- Choose interactivity independently from color. Inspect input and output TTYs,
  terminfo or renderer capabilities before switching modes. Honor NO_COLOR,
  preserve limited palettes and convey state with readable text and indicators.
  Give pipes and TERM=dumb a useful plain mode. Keep machine-readable stdout
  stable and put diagnostics on stderr.
- Wrap, clip and reserve columns using display-cell width and grapheme
  boundaries. Keep raw data for copy or machine output. Test mixed-width text in
  the terminal actually used. Use Unicode glyphs, color depth and styling that
  survive the intended font and capabilities, with an ASCII fallback if needed.
- Give asynchronous updates one rendering owner. Coalesce bursts, bound output
  retained or rendered on screen and suspend cosmetic work when idle. While the
  user reads history, keep their position and make new output discoverable.
  Resize recomputes geometry without restarting tasks or changing selection.
- Treat tool results and file contents as untrusted data. Filter terminal controls
  before rendering; allow only presentation sequences the renderer owns. Require
  an intentional action before copying, opening an external link or executing a
  tool. Restore terminal modes, cursor and listeners on ordinary exits, errors
  and catchable signals.
- For a conversational or autonomous coding CLI, read
  [Agent applications](references/agent-applications.md) for the composer, tool
  activity and execution controls. For other applications, model the user's
  actual objects and workflow without forcing a conversation.

## Verify the real interaction

Observe app rendering in a real terminal or a known terminal emulator and run
the primary keyboard flow through a PTY. Use representative narrow and wide
sizes. Check resizing during work, navigation away from live output,
interruption and recovery. Exercise the actual pipe and plain modes apart from
the interactive run. When shrinking and expanding a terminal, verify the
emulator's visible columns and rows after each resize. Compare the focused
record, work in progress and shortcuts before and after resizing. Raw buffer
history may still contain cells outside the viewport. Inspect at least one consequential state as well as the
opening screen. When the interface redraws or streams, check idle cost, input
latency and visible flicker with real output. Keep observed limitations in the
handoff.
