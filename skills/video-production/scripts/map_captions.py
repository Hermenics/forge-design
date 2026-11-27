#!/usr/bin/env python3
"""Map camera-time words through a normal-speed straight-cut timeline to JSON/SRT."""
import argparse
import json
import math
from pathlib import Path
import re


def finite(value, label):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f'{label} must be a finite number')
    return float(value)


def remap(transcript, timeline, base):
    if not isinstance(transcript, dict) or not isinstance(timeline, dict):
        raise ValueError('Transcript and timeline must be objects')
    fps = finite(timeline.get('fps'), 'fps')
    if not 1 <= fps <= 120:
        raise ValueError('fps must be in [1,120]')
    sources = transcript.get('sources')
    clips = timeline.get('clips')
    if not isinstance(sources, list) or not sources or not isinstance(clips, list) or not clips:
        raise ValueError('Nonempty sources and clips arrays required')
    by_source = {}
    for source in sources:
        if not isinstance(source, dict) or not isinstance(source.get('source'), str):
            raise ValueError('Each source requires a path string')
        key = str((base / source['source']).resolve())
        if key in by_source:
            raise ValueError(f'Duplicate source: {key}')
        words = source.get('words')
        if not isinstance(words, list):
            raise ValueError('words must be an array')
        clean, ids, previous = [], set(), 0
        for w in words:
            if not isinstance(w, dict):
                raise ValueError('Word must be an object')
            start, end = finite(w.get('start'), 'word start'), finite(w.get('end'), 'word end')
            if start < previous or end <= start:
                raise ValueError('Word intervals must be ordered, non-overlapping and positive')
            identity, text = w.get('id'), w.get('text')
            if not isinstance(identity, str) or not identity or identity in ids:
                raise ValueError('Each source requires unique nonempty word IDs')
            if not isinstance(text, str) or not text.strip():
                raise ValueError('Word text must be nonempty')
            clean.append(dict(id=identity, text=' '.join(text.split()), start=start, end=end))
            ids.add(identity)
            previous = end
        by_source[key] = clean
    mapped, cursor = [], 0
    for index, clip in enumerate(clips):
        if not isinstance(clip, dict) or not isinstance(clip.get('source'), str):
            raise ValueError('Clip requires source path')
        if not Path(clip['source']).is_absolute():
            raise ValueError('Use the assembler timeline with absolute source paths')
        source = str(Path(clip['source']).resolve())
        start = finite(clip.get('start'), 'clip start')
        length = finite(clip.get('length'), 'clip length')
        frames, output_start = clip.get('frames'), clip.get('output_start_frame')
        if (start < 0 or length <= 0 or type(frames) is not int or frames < 1
                or type(output_start) is not int or output_start != cursor
                or abs(length - frames / fps) > 1e-8):
            raise ValueError('Timeline must use contiguous frame-quantized clips')
        if clip.get('speed', 1) != 1 or clip.get('rate', 1) != 1:
            raise ValueError('Retimed clips require alignment to final audio')
        if 'silent' in clip and type(clip['silent']) is not bool:
            raise ValueError('silent must be boolean')
        if clip.get('silent', False):
            cursor += frames
            continue
        if source not in by_source:
            raise ValueError(f'No transcript for clip source: {source}')
        end = start + length
        for w in by_source[source]:
            if w['end'] <= start or w['start'] >= end:
                continue
            if w['start'] < start - 1e-8 or w['end'] > end + 1e-8:
                raise ValueError(f'Clip {index} cuts word {w["id"]!r} ({w["text"]!r}); review audio/cut boundary')
            mapped.append(dict(w, source=source, clip=index, source_start=w['start'],
                               source_end=w['end'], start=cursor / fps + max(0, w['start'] - start),
                               end=cursor / fps + min(length, w['end'] - start)))
        cursor += frames
    if timeline.get('total_frames') != cursor:
        raise ValueError('total_frames disagrees with clips')
    return dict(fps=fps, duration=cursor / fps, total_frames=cursor, words=mapped)


def srt_stamp(seconds):
    milliseconds = round(seconds * 1000)
    hours, remainder = divmod(milliseconds, 3600000)
    minutes, remainder = divmod(remainder, 60000)
    sec, ms = divmod(remainder, 1000)
    return f'{hours:02}:{minutes:02}:{sec:02},{ms:03}'


def captions(words, max_chars=42, max_seconds=2.5):
    cues, group = [], []
    for w in words:
        if group and (w['clip'] != group[0]['clip'] or w['start'] - group[-1]['end'] > .6
                      or w['end'] - group[0]['start'] > max_seconds
                      or len(' '.join(x['text'] for x in group + [w])) > max_chars):
            cues.append(group)
            group = []
        group.append(w)
        if re.search(r'[.!?][\"\'\u201d)]?$', w['text']):
            cues.append(group)
            group = []
    if group:
        cues.append(group)
    blocks = []
    for number, cue in enumerate(cues, 1):
        a, b = srt_stamp(cue[0]['start']), srt_stamp(cue[-1]['end'])
        if a == b:
            raise ValueError('Caption shorter than one millisecond; inspect word timing')
        blocks.append(f'{number}\n{a} --> {b}\n' + ' '.join(w['text'] for w in cue))
    return '\n\n'.join(blocks) + ('\n' if blocks else '')


def self_check():
    source = str(Path('/tmp/caption-source.mp4').resolve())
    transcript = {'sources': [{'source': source, 'words': [
        {'id': 'a', 'text': 'Keep', 'start': 1.1, 'end': 1.4},
        {'id': 'b', 'text': 'this.', 'start': 1.5, 'end': 1.9},
        {'id': 'c', 'text': 'discard', 'start': 3, 'end': 3.2},
        {'id': 'd', 'text': 'Finish.', 'start': 5.1, 'end': 5.9}]}]}
    timeline = {'fps': 30, 'total_frames': 60, 'clips': [
        {'source': source, 'start': 1, 'length': 1, 'frames': 30, 'output_start_frame': 0},
        {'source': source, 'start': 5, 'length': 1, 'frames': 30, 'output_start_frame': 30}]}
    result = remap(transcript, timeline, Path('/tmp'))
    assert [w['id'] for w in result['words']] == ['a', 'b', 'd']
    assert math.isclose(result['words'][-1]['start'], 1.1)
    assert math.isclose(result['words'][-1]['end'], 1.9)
    assert '00:00:01,100 --> 00:00:01,900' in captions(result['words'])
    assert 'discard' not in captions(result['words'])
    timeline['clips'][0]['silent'] = True
    assert [w['id'] for w in remap(transcript, timeline, Path('/tmp'))['words']] == ['d']
    timeline['clips'][0]['silent'] = False
    timeline['clips'][0]['start'] = 1.2
    try:
        remap(transcript, timeline, Path('/tmp'))
    except ValueError as exc:
        assert 'cuts word' in str(exc)
    else:
        raise AssertionError('Clipped word was accepted')
    print('Caption mapping self-check passed')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('words', type=Path, nargs='?')
    p.add_argument('timeline', type=Path, nargs='?')
    p.add_argument('--out', type=Path)
    p.add_argument('--self-check', action='store_true')
    args = p.parse_args()
    if args.self_check:
        self_check()
        return
    if not args.words or not args.timeline or not args.out:
        p.error('words, timeline and --out are required')
    try:
        result = remap(json.loads(args.words.read_text(encoding='utf-8')),
                       json.loads(args.timeline.read_text(encoding='utf-8')), args.words.resolve().parent)
        srt = captions(result['words'])
        args.out.mkdir(parents=True, exist_ok=False)
        (args.out / 'words.json').write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
        (args.out / 'captions.srt').write_text(srt, encoding='utf-8')
    except (ValueError, KeyError, OSError) as exc:
        p.error(str(exc))
    print(json.dumps({'directory': str(args.out.resolve()), 'words': len(result['words'])}))


if __name__ == '__main__':
    main()
