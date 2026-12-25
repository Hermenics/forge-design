#!/usr/bin/env python3
"""Render a PPTX into a new directory via LibreOffice and Poppler."""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def render(source, output, dpi=100):
    source, output = Path(source).resolve(), Path(output).resolve()
    if not source.is_file() or source.suffix.lower() != '.pptx':
        raise ValueError('input must be an existing .pptx file')
    if not 36 <= dpi <= 300:
        raise ValueError('dpi must be between 36 and 300')
    office = shutil.which('libreoffice') or shutil.which('soffice')
    rasterizer = shutil.which('pdftoppm')
    if not office or not rasterizer:
        raise RuntimeError('LibreOffice and pdftoppm are required')
    output.mkdir(parents=True, exist_ok=False)
    try:
        with tempfile.TemporaryDirectory(prefix='slide-render-') as scratch:
            scratch = Path(scratch)
            profile = (scratch / 'profile').as_uri()
            subprocess.run([office, '-env:UserInstallation=' + profile, '--headless', '--convert-to', 'pdf', '--outdir', str(scratch), str(source)], check=True, capture_output=True, timeout=120)
            pdf = scratch / (source.stem + '.pdf')
            if not pdf.is_file():
                raise RuntimeError('LibreOffice produced no PDF')
            subprocess.run([rasterizer, '-png', '-r', str(dpi), str(pdf), str(output / 'slide')], check=True, capture_output=True, timeout=120)
            slides = sorted(output.glob('slide-*.png'))
            if not slides:
                raise RuntimeError('no slide images were rendered')
            return slides
    except (subprocess.SubprocessError, OSError, RuntimeError):
        # Preserve partial outputs for diagnosis, never remove a user's files.
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file')
    parser.add_argument('output_directory', help='new directory; must not already exist')
    parser.add_argument('--dpi', type=int, default=100)
    args = parser.parse_args()
    try:
        slides = render(args.file, args.output_directory, args.dpi)
        for slide in slides:
            print(slide)
        return 0
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as error:
        print(f'Render failed: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
