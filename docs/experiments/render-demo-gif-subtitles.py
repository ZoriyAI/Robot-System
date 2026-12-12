"""Make subtitled editions of retained captures without modifying the originals.

Run with Python and Pillow. Pass a directory containing DejaVu Sans fonts if
they are stored somewhere other than the usual Linux fonts directory.
"""

import argparse
from io import BytesIO
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "docs" / "assets"
CATALOGUE = ROOT / "presentation" / "demonstrations.json"


def fit_font(path, text, size, width):
    font = ImageFont.truetype(str(path), size)
    while font.getlength(text) > width:
        size -= 1
        font = ImageFont.truetype(str(path), size)
    return font


def render(record, language, fonts):
    stem = record["id"]
    title = record[language]
    regular = fonts / "DejaVuSans.ttf"
    bold = fonts / "DejaVuSans-Bold.ttf"
    frames = []
    delays = []
    with Image.open(ASSETS / f"{stem}.gif") as source:
        width, height = source.size
        changes = record["frames"]
        assert changes[0][0] == 0 and changes[-1][0] < source.n_frames
        caption_height = round(width * 0.118)
        padding = round(width * 0.03)
        title_font = fit_font(bold, title, round(width * 0.035), width - 2 * padding)
        segment = 0
        for index in range(source.n_frames):
            source.seek(index)
            if segment + 1 < len(changes) and index == changes[segment + 1][0]:
                segment += 1
            line = changes[segment][1 if language == "en" else 2]
            line_font = fit_font(regular, line, round(width * 0.031), width - 2 * padding)
            frame = Image.new("RGB", (width, height + caption_height), "#142a35")
            frame.paste(source.convert("RGB"), (0, 0))
            draw = ImageDraw.Draw(frame)
            draw.rectangle((0, height, width, height + 3), fill="#72e4cf")
            draw.text((padding, height + round(caption_height * .30)), title,
                      font=title_font, fill="#8ef1dc", anchor="lm")
            draw.text((padding, height + round(caption_height * .70)), line,
                      font=line_font, fill="#f5fafc", anchor="lm")
            frames.append(frame.quantize(colors=192))
            delays.append(source.info.get("duration", 160))
        options = {"loop": source.info["loop"]} if "loop" in source.info else {}

    encoded = BytesIO()
    frames[0].save(encoded, format="GIF", append_images=frames[1:], save_all=True,
                   duration=delays, optimize=True, disposal=1, **options)
    (ASSETS / f"{stem}.{language}.gif").write_bytes(encoded.getvalue())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fonts", type=Path, default=Path("/usr/share/fonts/truetype/dejavu"))
    args = parser.parse_args()
    for record in json.loads(CATALOGUE.read_text(encoding="utf-8")):
        if "frames" in record:
            for language in ("en", "ru"):
                render(record, language, args.fonts)


if __name__ == "__main__":
    main()
