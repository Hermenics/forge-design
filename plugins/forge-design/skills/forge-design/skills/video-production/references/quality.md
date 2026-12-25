# Acceptance gates

## Technical gates

1. Probe the actual final file. Confirm video stream, audio when required, width/height, sample aspect ratio, rotation, codec, fps, color handling, audio sample rate/channels, and duration. Use H.264/yuv420p/AAC with faststart as a practical compatible MP4 default. HDR sources need intentional color conversion or an HDR-preserving route; do not silently wash them out.
2. Decode the entire output and check process status/errors. A file existing or having a large byte count is insufficient.
3. For exact duration, compare decoded frame count to the planned count. Review container/audio encoder padding separately. Accept only the tolerance specified by the brief; normally visual timing should be correct to one frame.
4. Verify A/V synchronization at beginning/middle/end. Separate audio can drift even if the first consonant aligns.
5. Inspect actual opening/closing frames and frame strips before/after every cut, including overlaps/mattes and asset switches. Check no stale, blank, duplicated, missing, or unintended frozen frames.
6. Measure loudness and true peak on final audio. Interpret blackdetect, silencedetect, and freeze candidates editorially. Do not auto-delete intentional holds or quiet.

## Editorial gates

- Does the opening establish the purpose immediately, and does the ending complete it?
- Are complete thoughts preserved, including negations and technical conditions?
- Are repetitions/mistakes intentionally retained or removed? Do cuts sound natural?
- Does each graphic clarify a spoken idea, show evidence, or serve a narrative action?
- Are real claims verified and conceptual representations labeled appropriately?
- Are crop, gaze, hand action, and screen continuity acceptable at every chosen join?

## Visual gates

- Read text at delivery size and a small/mobile approximation. Check hold time for a viewer seeing it once.
- Captions do not collide with faces, key graphics, code, player controls, or one another.
- Subject silhouette, layout hierarchy, palette, spacing, and typography remain coherent.
- No unreadable full-desktop screenshot, clipped glyph, missing font, broken asset, bad matte, or unexplained transition.
- In 3D: consistent proportions, eye direction, ground contact, shadows, camera continuity, and object state.
- Compare a repeated direct-seek frame against its sequentially reached counterpart where applicable.

## Audio gates

- Listen to the whole short, or every edited passage and transition in long material. A meter cannot prove pleasant sound.
- Speech is intelligible; names/acronyms and caption words match it.
- No clipped words, clicks, masking, two overlapping intelligible phrases, unintended dead gap, or cut-off reverb.
- Effects have visible causes and correct time alignment. Stereo/mono are sensible.
- Stems have identical start time/duration, and the exported master includes the intended mix.

## Iteration priority

Repair meaning, missing content, sync, broken frames, and bad sound first. Then repair readability/continuity, then improve motion/style. Use concrete feedback such as timestamp, observed failure, and desired behavior. Re-render the shortest affected section, followed by complete-final checks.

Do not require an arbitrary numerical quality score or manufacture benchmark certainty. An acceptance checklist must reference observed evidence. Mark each check `passed`, `failed`, `not applicable`, or `not verified`, with reason and evidence path.

## Delivery report template

```markdown
# Production report
- Brief and assumptions:
- Actual output format/duration:
- Source/take decisions:
- Important creative choices:
- Render command and dependency versions:
- Objective measurements:
- Checks passed with evidence:
- Checks not verified and why:
- Assets/provenance/factual caveats:
- Known limitations and next revision, if any:
```
