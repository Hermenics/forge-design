# Audio production

## Establish the sound hierarchy

Decide whether speech, music, or action carries the story. Start from the most important layer. A lesson needs intelligible narration; a launch film may need music and event sound; a quiet visual story may benefit from room tone and sparse Foley. Silence can be intentional.

Use measured loudness and listening together. A practical online speech mix often starts around -16 to -14 LUFS integrated with true peak at or below -1 dBTP, but the destination and content govern the final choice. These are working targets, not universal platform specifications. Do not report achieved LUFS from a requested target or sample peak.

Measure the final encoded audio with a meter that reports integrated loudness and true peak. Short clips can have unusual gating behavior; note that rather than manufacturing numbers. Compare stems only when measured under comparable conditions. Preserve headroom and do not flatten all dynamics to chase a number.

## Speech

Use the cleanest synchronized track. Remove hum/noise only as needed; aggressive denoising damages consonants and timbre. Apply sensible high-pass/EQ, light dynamics, and click repair when justified by the recording. Check sibilance, plosives, breaths, room tone, and joins. Preserve a natural voice.

Keep narration in the center. Stereo music/effects should remain coherent in mono. If music masks speech, revise arrangement or use gentle gain automation/ducking. Flat accompaniment is an artistic option, not a rule inherited from a reference. Listen on small speakers or a reasonable substitute, and avoid falsely claiming a playback check unavailable in the environment.

## Sound design

Place events on the same master timeline as their visible causes. Use separate cues for impacts, UI actions, movement, environment, and payoff. Do not add a whoosh to every camera move. A musical cut may land on a beat, but speech intelligibility outranks beat alignment.

Match effects to material and scale. A paper/card action should not sound like a metal explosion. Preview onset and tail around each effect. Control high-frequency fatigue, unintended silence, and abrupt endings.

## Code-only soundtrack

Use NumPy/PCM or OfflineAudioContext to render original oscillators, envelopes, filtered seeded noise, rhythmic pulses, and simple harmonic motifs. Render an actual WAV file with a defined sample rate/channel count. Use short attack/release windows to prevent discontinuities. Keep a deterministic seed and cue list in source.

The bundled helper generates a simple original bed and event effects:

```bash
python3 SKILL_DIR/scripts/synth_audio.py --duration 18 --bpm 108 --events events.json --out audio
```

`events.json` is an array such as `[{"time":2.0,"kind":"whoosh","gain":0.2},{"time":9.0,"kind":"impact","gain":0.4}]`. Supported kinds: `whoosh`, `impact`, `chime`. Times and gain must be validated. The output contains `music.wav`, `sfx.wav`, `mix.wav`, and measured sample-peak metadata. Sample peak is not true peak or LUFS. The helper cannot synthesize a natural speaking voice.

Adapt the score to the story. Procedural music is a feasible option, not an assurance of cinematic quality. If it sounds inadequate, simplify, compose better, or use authorized music. Do not introduce stock/generative assets into a strict all-code brief.

## Finishing and stems

Keep voice, score, and effects on separate tracks until mixing. Render full-duration stems with identical start times for remixing. Mux to AAC at a suitable bitrate and 48 kHz for a conventional MP4; retain PCM masters when requested. Check the last frame and final audio tail. Avoid -shortest silently truncating a requested exact-duration deliverable.
