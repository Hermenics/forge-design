"""Generate labeled contact sheets for review. Keep original captures for fine detail."""

import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("out", type=Path)
p.add_argument("files", nargs="+", type=Path)
p.add_argument("--width", type=int, default=380)
p.add_argument("--height", type=int, default=440)
p.add_argument("--cols", type=int, default=3)
args = p.parse_args()
w, h = args.width, args.height
canvas = Image.new("RGB", (w * args.cols, h * math.ceil(len(args.files) / args.cols)), "#d5dbdf")
draw = ImageDraw.Draw(canvas)
for i, file in enumerate(args.files):
    x, y = i % args.cols * w, i // args.cols * h
    folder = file.parent.parent if file.parent.name == "evidence" else file.parent
    draw.text(
        (x + 8, y + 6), f"{folder.name} / {file.name}", fill="#17202a", font=ImageFont.load_default(14)
    )
    with Image.open(file) as im:
        im.thumbnail((w - 12, h - 32))
        canvas.paste(im, (x + (w - im.width) // 2, y + 26))
canvas.save(args.out)
