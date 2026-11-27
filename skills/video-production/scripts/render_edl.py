#!/usr/bin/env python3
"""Baseline frame-quantized straight cuts; no semantic editing or compositing."""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile


def inspect(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format',
                        '-of', 'json', str(path)], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'{label} must be a finite number')
    return float(value)


def media_duration(info, kind):
    stream = next((s for s in info['streams'] if s['codec_type'] == kind), None)
    if not stream:
        raise ValueError(f'Missing {kind} stream')
    return float(stream.get('duration', info['format'].get('duration', 0)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('edl', type=Path)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    for binary in ('ffmpeg', 'ffprobe'):
        if not shutil.which(binary): p.error(f'Missing {binary}')
    spec = json.loads(a.edl.read_text(encoding='utf-8'))
    if not isinstance(spec, dict): p.error('EDL must be an object')
    for key in ('width', 'height'):
        if type(spec.get(key)) is not int or spec[key] < 2 or spec[key] > 7680 or spec[key] % 2:
            p.error(f'{key} must be an even integer in [2,7680]')
    width, height = spec['width'], spec['height']
    fps = number(spec.get('fps', 30), 'fps')
    if not 1 <= fps <= 120: p.error('fps must be within [1,120]')
    fit = spec.get('fit', 'contain')
    if fit not in ('cover', 'contain'): p.error('fit must be cover or contain')
    if not isinstance(spec.get('clips'), list) or not spec['clips']: p.error('clips must be nonempty')
    base = a.edl.resolve().parent
    out = a.out.resolve()
    timeline_path = out.with_suffix('.timeline.json')
    if out.exists() or timeline_path.exists(): p.error('Output already exists; use a new version')
    prepared = []
    cursor = 0
    for i, clip in enumerate(spec['clips']):
        if not isinstance(clip, dict): p.error(f'clip {i} must be an object')
        source = (base / clip['source']).resolve(strict=True)
        start = number(clip['in'], 'in'); end = number(clip['out'], 'out')
        if start < 0 or end <= start: p.error(f'Invalid interval in clip {i}')
        info = inspect(source)
        if end > media_duration(info, 'video') + 0.001: p.error(f'Video interval exceeds clip {i}')
        count = int(math.floor((end-start)*fps + 0.5))
        if count < 1: p.error(f'clip {i} is shorter than half an output frame')
        length = count / fps
        if start+length > media_duration(info, 'video') + 0.001:
            p.error(f'Rounded video interval exceeds clip {i}')
        if 'silent' in clip and type(clip['silent']) is not bool: p.error('silent must be boolean')
        silent = clip.get('silent', False)
        external = clip.get('audio')
        if silent and external: p.error('silent and external audio are mutually exclusive')
        audio = (base / external).resolve(strict=True) if external else source
        offset = number(clip.get('audio_offset', 0), 'audio_offset')
        if not external and offset: p.error('audio_offset requires external audio')
        audio_start = start + offset
        if not silent:
            ai = inspect(audio) if external else info
            if audio_start < 0 or audio_start+length > media_duration(ai, 'audio') + 0.001:
                p.error(f'Audio interval exceeds clip {i}; verify synchronization')
        prepared.append(dict(source=source, audio=audio, start=start, audio_start=audio_start,
                             frames=count, length=length, external=bool(external), silent=silent,
                             output_start_frame=cursor, note=clip.get('note', '')))
        cursor += count
    out.parent.mkdir(parents=True, exist_ok=True)
    fps_arg = str(Fraction(str(fps)).limit_denominator(100000))
    if fit == 'cover':
        geom = f'scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}'
    else:
        geom = f'scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2'
    with tempfile.TemporaryDirectory(prefix='edl-', dir=out.parent) as tmp:
        tmp = Path(tmp)
        for i, c in enumerate(prepared):
            cmd = ['ffmpeg', '-v', 'error', '-ss', str(c['start']), '-i', str(c['source'])]
            if c['silent']:
                cmd += ['-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo']
                audio_index = 1
            elif c['external']:
                cmd += ['-ss', str(c['audio_start']), '-i', str(c['audio'])]
                audio_index = 1
            else: audio_index = 0
            filters = (f'[0:v:0]setpts=PTS-STARTPTS,{geom},setsar=1,fps={fps_arg},'
                       f'trim=end_frame={c["frames"]}[v];'
                       f'[{audio_index}:a:0]asetpts=PTS-STARTPTS,aresample=48000,'
                       f'aformat=channel_layouts=stereo,atrim=duration={c["length"]}[a]')
            cmd += ['-filter_complex', filters, '-map', '[v]', '-map', '[a]',
                    '-t', str(c['length']), '-c:v', 'libx264', '-preset', 'fast', '-crf', '18',
                    '-pix_fmt', 'yuv420p', '-c:a', 'pcm_s16le', '-threads', '2',
                    str(tmp / f'{i:05d}.mkv')]
            subprocess.run(cmd, check=True)
        # Relative internally generated names avoid concat-demuxer path escaping.
        listing = tmp / 'concat.txt'
        listing.write_text(''.join(f"file '{i:05d}.mkv'\n" for i in range(len(prepared))), encoding='utf-8')
        target = tmp / 'master.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'concat', '-safe', '1', '-i', str(listing),
                        '-map', '0:v:0', '-map', '0:a:0', '-c:v', 'copy', '-c:a', 'aac',
                        '-b:a', '192k', '-movflags', '+faststart', str(target)], check=True)
        # Validate count on the assembled master before publishing output.
        r = subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0',
                            '-show_entries', 'stream=nb_read_frames', '-of', 'json', str(target)],
                           capture_output=True, text=True, check=True)
        actual = int(json.loads(r.stdout)['streams'][0]['nb_read_frames'])
        if actual != cursor: raise RuntimeError(f'Expected {cursor} frames, decoded {actual}')
        shutil.move(target, out)
    timeline = {'fps': fps, 'total_frames': cursor, 'duration': cursor/fps, 'fit': fit,
                'clips': [{k: str(v) if isinstance(v, Path) else v for k,v in c.items()} for c in prepared]}
    timeline_path.write_text(json.dumps(timeline, indent=2), encoding='utf-8')
    print(json.dumps({'output': str(out), 'frames': cursor, 'duration': cursor/fps}))


if __name__ == '__main__':
    main()
