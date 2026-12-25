# Footage editing

## Ingest and synchronization

Inventory all recordings, microphone tracks, screen captures, and existing captions. Resolve which belong together. Preserve originals and rotation metadata in the inventory. For variable-frame-rate footage, create a CFR working copy and verify its duration and lip sync before using frame indices. Make low-resolution proxies for long footage while retaining an explicit mapping to original time.

Define offset without ambiguity: `external_audio_time = camera_time + audio_offset`. A positive offset means the corresponding sound occurs later in the microphone file. Never guess the sign.

For offset estimation, extract matching speech to mono PCM at the same sample rate. Cross-correlate high-information windows or amplitude envelopes after normalizing energy. Reject a weak/ambiguous peak; repetitive silence and background music are poor anchors. Verify a visible consonant/plosive or clap. Measure in multiple windows; fit a linear clock correction only if repeatable drift is present. Recheck lips after resampling. Optional separate audio in the assembler uses one constant offset, not drift correction.

## Transcript and take selection

Use word timestamps from an available ASR engine. Preserve an immutable source
transcript and a corrected version; keep uncertainty beside the affected word.
ASR may omit fillers and repeated syllables, so a tidy transcript does not prove
a tidy recording. Inspect/listen to false starts, stutters and word boundaries
in the source. Regional transcription is an option for demonstrated drift or
long recordings, not a claim that every whole-file pass is wrong. If chunking,
restore each chunk's original offset, reconcile overlap duplicates and check
coverage through the last actual utterance. Silence after the last word is valid.

For local faster-whisper, check the installed API and available model first.
Use `word_timestamps=True`, the correct language, and verify VAD timestamps
against original media time. Materialize the returned segment iterator so
transcription actually runs. Record the model and flags. A model download is a
network dependency; installed Python alone does not mean weights are available.
Inspect difficult passages with a stronger available model or waveform/manual
correction rather than trusting confidence scores.

Keep a source transcript with word times and candidate take boundaries. Separate transcript repair from editorial rewriting. A correction to an ASR word must be supported by sound. Never alter the meaning by removing a negation, condition, number, or caveat.

Select complete takes by: message accuracy, clean delivery, recoverable framing, continuity, and energy. A later take may be the author's intended replacement, but “always use the last take” is a preference to confirm from evidence, not a universal rule. Record rejected alternates only where the choice matters.

Build the story in text first. Then listen around each proposed edit and adjust against the waveform. Preserve breaths that make delivery natural. Silence detection can suggest gaps; it cannot distinguish a mistake from an intentional pause. Avoid cutting so tightly that word onsets or consonant tails disappear. Do not force one silence threshold onto every voice/noise floor.

For every retained passage record its exact source interval, kept words, reason
and rejected retry where relevant. In an unscripted recording, infer the intended
sentence from a complete successful take, not from a missing script you invent.
Prefer clean take replacement to surgery inside a stutter. If no complete take
exists, use a careful phrase join, keep the honest imperfection, or identify the
line that needs a pickup. Do not synthesize the speaker saying a replacement
sentence without explicit authorization. Padding is adjusted against sound, not
a universal millisecond constant. Check the last consonant before each out-point
and the first syllable after each in-point; investigate acoustic clicks and
duplicate syllables at joins.

## Picture and audio edits

Straight picture cuts are often correct for speech. Use B-roll, graphics, or a motivated change of framing to cover a disruptive jump. J/L edits move sound independently of picture; implement them using separate audio intervals rather than the baseline assembler. Keep room tone consistent; use short sample-accurate fades when needed to prevent clicks. Do not overlap two intelligible words to disguise a bad cut.

Reframing must preserve headroom, hands, and demonstrations. Track actual subject movement, not a fixed center if the speaker moves. For a talking head plus graphic, use complementary zones and preserve a readable face. If removing the background, inspect hair/hands and mask edges during the fastest movement; do not promote a poor matte into the final layout. Use a simple inset if segmentation quality is inadequate.

If the speaker looks away, decide whether it is meaningful, harmless, or distracts from direct-address delivery. Use an explanatory visual only when appropriate. Avoid hiding every glance or facial expression by rule.

## Lessons, screen recordings, and multi-camera

For long educational material, preserve definitions, dependencies, code steps, failures worth learning from, and the final result. Create chapters instead of maximizing cuts. Keep logs/code large enough to read at delivery resolution. Remove passwords/tokens from the actual pixels and audio where applicable; an overlay that leaves another frame exposed is insufficient.

Synchronize camera angles to a shared timebase. Maintain screen/action continuity and avoid changing angles in the middle of an unrepeatable demonstration. Recheck scrolling, cursor position, and code versions across joins.

## Caption remapping

For each kept interval `[a,b)` at output start `s`, map an intersecting word with source time `w` to `s + (w-a)` only if that word is truly kept. Clip the interval boundaries; exclude deleted words. Recompute grouping after cuts. Split cues across discontinuities rather than showing a deleted phrase. Use the final audio as the timing authority after J/L edits or drift correction.

For straight cuts made by the bundled assembler, use the actual frame-quantized
`.timeline.json`, not the earlier approximate EDL. Normalize words to the camera
source timebase first; microphone timestamps need the verified audio offset
removed. `scripts/map_captions.py` excludes deleted words and refuses partial
words at cut boundaries. It does not correct ASR or map retimed/overlapping edits.
Re-transcribe or align against the final audio for those operations.

Proofread in the intended language. Portuguese technical content needs deliberate handling of names such as AWS, IAM, ECS, VPC, Terraform, and Bedrock. Do not turn spelled acronyms into unrelated words. Add a readable caption hold when speech is very fast; do not show three successive single-frame words.
