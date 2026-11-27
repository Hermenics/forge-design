#!/usr/bin/env python3
"""Decode review frames and gather measurements without inventing visual verdicts."""
import argparse
import json
import math
import shutil
import subprocess
from pathlib import Path


def probe(path):
    proc = subprocess.run(['ffprobe', '-v', 'error', '-show_format', '-show_streams',
                           '-of', 'json', str(path)], capture_output=True, text=True, check=True)
    return json.loads(proc.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--times', help='Comma-separated frame timestamps in seconds')
    parser.add_argument('--analyze', action='store_true')
    args = parser.parse_args()
    for binary in ('ffmpeg', 'ffprobe'):
        if not shutil.which(binary):
            parser.error(f'Missing {binary}')
    from PIL import Image, ImageDraw
    source = args.input.resolve(strict=True)
    data = probe(source)
    video = next((s for s in data['streams'] if s['codec_type'] == 'video'), None)
    if not video:
        parser.error('Input has no video stream')
    duration = float(data['format'].get('duration', video.get('duration', 0)))
    if not math.isfinite(duration) or duration <= 0:
        parser.error('Invalid or unknown duration')
    audio = any(s['codec_type'] == 'audio' for s in data['streams'])
    try:
        times = [float(t) for t in args.times.split(',')] if args.times else [
            i * max(0, duration - 0.1) / 11 for i in range(12)]
    except ValueError:
        parser.error('Invalid timestamps')
    if not times or len(times) > 120 or any(not math.isfinite(t) or t < 0 or t >= duration for t in times):
        parser.error('Provide 1–120 timestamps within [0,duration)')
    args.out.mkdir(parents=True, exist_ok=True)
    if (args.out / 'report.json').exists():
        parser.error('Review directory already used; choose a fresh version')
    (args.out / 'probe.json').write_text(json.dumps(data, indent=2), encoding='utf-8')
    cells = []
    frames = []
    for index, timestamp in enumerate(times):
        path = args.out / f'frame-{index:03d}.png'
        subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{timestamp:.6f}', '-i', str(source),
                        '-map', '0:v:0', '-frames:v', '1', '-update', '1', '-y', str(path)], check=True)
        if not path.is_file():
            raise RuntimeError(f'No decoded frame at {timestamp}')
        with Image.open(path) as im:
            cell = Image.new('RGB', (384, 240), '#141414')
            copy = im.convert('RGB'); copy.thumbnail((384, 216))
            cell.paste(copy, ((384-copy.width)//2, (216-copy.height)//2))
            ImageDraw.Draw(cell).text((10, 221), f'{timestamp:.3f}s', fill='white')
        cells.append(cell)
        frames.append({'requested_seconds': timestamp, 'path': str(path.resolve())})
    cols = min(4, len(cells))
    sheet = Image.new('RGB', (cols*384, math.ceil(len(cells)/cols)*240), '#141414')
    for i, cell in enumerate(cells):
        sheet.paste(cell, (i % cols*384, i//cols*240))
    sheet.save(args.out / 'contact-sheet.jpg', quality=88)
    report = {'source': str(source), 'duration': duration, 'audio_present': audio,
              'frames': frames, 'visual_quality': 'not_verified', 'listening': 'not_verified',
              'lip_sync': 'not_verified', 'full_decode': 'not_requested'}
    if args.analyze:
        cmd = ['ffmpeg', '-hide_banner', '-i', str(source), '-vf',
               'blackdetect=d=0.15:pix_th=0.10']
        if audio:
            cmd += ['-af', 'silencedetect=n=-45dB:d=0.25,ebur128=peak=true']
        cmd += ['-f', 'null', '-']
        proc = subprocess.run(cmd, capture_output=True, text=True)
        (args.out / 'analysis.log').write_text(proc.stderr, encoding='utf-8')
        report['full_decode'] = 'passed' if proc.returncode == 0 else 'failed'
        report['analysis_log'] = str((args.out / 'analysis.log').resolve())
        report['analysis_interpretation'] = 'Candidate flags require editorial review; see actual log.'
        if proc.returncode:
            report['decode_exit_code'] = proc.returncode
    (args.out / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({'review_directory': str(args.out.resolve()),
                      'duration': duration, 'full_decode': report['full_decode']}))
    if report['full_decode'] == 'failed':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
