# Research provenance and implementation sources

Research date: 2026-10-06. Use these sources to understand mechanisms and
limitations; they do not certify this skill or any model's reliability. Keep
creator assertions separate from inspected pictures and measured exports.

## Principal demonstration: footage, trailer and 3D

Tyler Mommsen, [three video production experiments](https://www.youtube.com/watch?v=MXh8tNsEdvU).

The public YouTube page and its player were opened in Chrome. Direct visual
sampling covered approximately 00:43 (visible production contract), 02:10 and
02:15 (vertical text/graphic result), 04:21 (trailer typography/waveform), and
05:48 and 05:53 (staged character/rocket animation). The visible prompt specifies
source media, exported MP4, sound and editable working files. The result samples
show distinct treatments rather than a single reused slideshow layout.

A previously completed scene analysis of the same URL was retrieved as
complementary evidence. Its timestamps conflict with some observed player frames;
use it as an approximate scene guide, not frame-accurate timing or a listening
verdict. A newly submitted analysis remained queued during research. Direct
terminal retrieval failed locally because network DNS was unavailable; cloud
retrieval hit YouTube's sign-in/bot gate. Browser media extraction timed out.
No full MP4 or original creator project was obtained in this research pass.
This is sampled visual review, not uninterrupted viewing or an independently
reproduced before/after experiment.

Useful mechanisms: a concrete input/output contract, edited speech as a timing
spine, explanatory graphics, a shared visual/audio schedule, staged 3D action and
actual export. The creator's claims about a single prompt, perfection and code-only
sound are claims, not independently established facts or guarantees for new jobs.
No creator assets or full prompt transcript are bundled.

## Speech-synchronized animation

Baptiste O'Donovan, [FreshStack workflow](https://www.freshstack.ai/resources/animate-videos-with-claude-code),
2026-09-28. Written primary account read; linked Instagram playback was not
inspected. It describes take selection, word-timed scenes, subject framing and
rendered-frame review. The supplied workflow deliberately leaves final export to
the user in Studio. This skill extends that boundary to an actual checked master
when the user's brief asks for a finished video. Its fixed layout, codec claims
and timing heuristics are examples to evaluate, not universal rules.

## Complementary from-scratch and footage cases

Sabrina Ramonov, [written tutorial](https://www.blotato.com/blog/make-ai-videos-with-claude-code)
and [video](https://www.youtube.com/watch?v=FAeVq2SyIaw), 2026-05-22.
The written primary account was inspected; full playback was not inspected.
It describes explainers, product launches, testimonials, avatar overlays and data
visualization. The avatar input was already shortened manually, so that example
does not demonstrate automatic removal of unscripted stutters. Product footage
includes simulated UI; distinguish it from actual captures. Vendor ownership and
pricing statements are not neutral technical evidence.

## Authoritative implementation references

Consult current documentation and the installed version; availability in a
source does not prove the current runtime exposes it.

- [Remotion coding agents](https://www.remotion.dev/docs/ai/coding-agents): current
  project/preview workflow. Preview and final encoding are separate operations.
- [Remotion current frame](https://www.remotion.dev/docs/use-current-frame) and
  [captions](https://www.remotion.dev/docs/captions/create-tiktok-style-captions):
  frame-driven rendering and timed caption handling.
- [HyperFrames repository](https://github.com/heygen-com/hyperframes): tree,
  README and production-loop reference inspected through GitHub MCP. Use the
  current installed skills/CLI for renderer specifics. Do not inherit unrelated
  cache, billing or mandatory approval assertions from third-party instructions.
- [FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html): trimming, timestamp
  rebasing, compositing, analysis and sound filters.
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper): local transcription,
  word timing, lazy segment iteration and voice-activity options.
- [YouTube analytics](https://support.google.com/youtube/answer/12942217?hl=en):
  platform definitions for watch choice and retention measurements.

## Package construction and scope of checks

The existing local edit-video production instructions and helpers were reused
rather than rebuilt. New work adds social delivery, detailed unscripted-speech
handling, stable word anchors, caption remapping and these evidence boundaries.
Instructions remain engine-independent: FFmpeg, compatible existing Remotion or
HyperFrames projects, procedural 3D and authorized generators are separate routes.
The skill does not depend on Opus, a host-specific tool catalogue or an HTML-only
runtime. Tools and paid services are not bundled.

The caption helper's runnable self-check covers retained/deleted words, a second
clip's offset, SRT timing and refusal of a partial word. A synthetic FFmpeg
integration produced and fully decoded a 21-frame, 2.1-second cut; its second
caption starts at 1.3 seconds. Procedural audio produced 288000 samples per stem
at 48 kHz for six seconds. The optional Canvas capture attempt was blocked by
this environment's Node subprocess permission (EPERM before browser launch), so
that route was not successfully rendered here. No real unscripted speech edit,
subject tracker, full 3D render, listening or post-publication metrics were
validated by those synthetic checks. The skill requires those checks when the
actual production uses them; metadata validation alone is not quality evidence.
