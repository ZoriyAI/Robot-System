"""Render the two recorded SQL requests on a shared, accelerated playback timeline."""

import argparse
import json
from math import ceil
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 960, 540
FPS = 10
SPEED = 32
COLORS = {
    "background": "#0a141c", "panel": "#111e29", "line": "#2b4450",
    "text": "#e8f4fa", "muted": "#a2bdcb", "cyan": "#8df3df", "amber": "#ffc489",
}
STRINGS = {
    "en": {
        "setup": "Robot-System · 64 GiB · CPU only",
        "title": "The same SQL task, two models",
        "scope": "Find the latest attempt for each request. Pass three SQLite fixtures.",
        "waiting": "Waiting for visible text",
        "visible": "First text arrived",
        "no_reply": "Token limit before reply",
        "passed": "Verified on SQLite",
        "checks": "checks",
        "footer": "Separate QEMU/KVM runs · playback 32× · one run per model",
        "unit": "s",
    },
    "ru": {
        "setup": "Robot-System · 64 ГиБ · CPU",
        "title": "Одна задача на SQL, две модели",
        "scope": "Учесть последнюю попытку запроса. Проверка на трёх наборах SQLite.",
        "waiting": "Ожидаем первого текста",
        "visible": "Появился первый текст",
        "no_reply": "Лимит исчерпан до ответа",
        "passed": "SQL проверен на SQLite",
        "checks": "проверок",
        "footer": "Отдельные прогоны QEMU/KVM · повтор 32× · по одному на модель",
        "unit": "с",
    },
}


def measured_requests(report):
    models = []
    for record in report["models"]:
        assert record["status"] == "measured" and record["exit_verified"]
        sql = next(case for case in record["tasks"] if case["id"] == "queue_sql")
        models.append((record["name"], sql))
    assert len(models) == 2 and models[0][1]["prompt_sha256"] == models[1][1]["prompt_sha256"]
    assert models[0][1]["score"] == [3, 3]
    assert models[1][1]["finish"] == "length" and models[1][1]["first_visible_s"] is None
    return models


def fonts(font_dir):
    return {
        name: ImageFont.truetype(str(font_dir / f"NotoSans-{weight}.ttf"), size)
        for name, weight, size in (
            ("badge", "Bold", 21), ("heading", "Bold", 44), ("scope", "Regular", 25),
            ("model", "Bold", 30), ("status", "Regular", 23), ("time", "Bold", 55),
            ("metric", "Bold", 26), ("footer", "Regular", 21),
        )
    }


def frame(models, language, time_s, duration, font):
    text = STRINGS[language]
    frame = Image.new("RGB", (WIDTH, HEIGHT), COLORS["background"])
    canvas = ImageDraw.Draw(frame)

    def label(position, message, style, color="text"):
        canvas.text(position, message, font=font[style], fill=COLORS[color])

    label((32, 18), text["setup"], "badge", "cyan")
    label((32, 49), text["title"], "heading")
    label((34, 115), text["scope"], "scope", "muted")

    for index, (name, case) in enumerate(models):
        left = 32 + 455 * index
        width, top, bottom = 441, 173, 464
        color = "cyan" if index == 0 else "amber"
        finish = case["wall_s"]
        visible = case["first_visible_s"]
        complete = time_s >= finish
        elapsed = min(time_s, finish)
        canvas.rounded_rectangle((left, top, left + width, bottom), radius=17,
                                 fill=COLORS["panel"], outline=COLORS["line"], width=2)
        label((left + 23, 192), name, "model")
        if complete:
            label((left + 23, 239), text["passed" if visible is not None else "no_reply"], "status", color)
        else:
            label((left + 23, 239), text["visible" if visible is not None and time_s >= visible else "waiting"],
                  "status", "muted")
        number = f"{elapsed:.1f}"
        if language == "ru":
            number = number.replace(".", ",")
        label((left + 22, 279), f"{number} {text['unit']}", "time", color)
        track_x, track_y = left + 24, 367
        track_width = width - 48
        canvas.rounded_rectangle((track_x, track_y, track_x + track_width, track_y + 8), radius=4, fill=COLORS["line"])
        played = round(track_width * elapsed / duration)
        if played > 0:
            canvas.rounded_rectangle((track_x, track_y, track_x + played, track_y + 8), radius=4, fill=COLORS[color])
        if visible is not None:
            mark = track_x + round(track_width * visible / duration)
            canvas.line((mark, track_y - 4, mark, track_y + 11), fill=COLORS["text"], width=2)
        if complete:
            label((left + 24, 402), f"{case['score'][0]}/{case['score'][1]} {text['checks']}", "metric")
    label((34, 484), text["footer"], "footer", "muted")
    return frame


def render(models, language, output, font):
    prefix = output / f"cpu-model-sql-replay.{language}"
    movie = str(prefix) + ".mp4"
    gif = str(prefix) + ".gif"
    poster = str(prefix) + ".png"
    assert not any(Path(name).exists() for name in (movie, gif, poster))
    duration = max(case["wall_s"] for _, case in models)
    active_seconds = duration / SPEED
    count = ceil((active_seconds + 2.5) * FPS)
    final = frame(models, language, duration, duration, font)
    final.save(poster)
    encoder = subprocess.Popen([
        "ffmpeg", "-n", "-loglevel", "error", "-f", "rawvideo", "-pixel_format", "rgb24",
        "-video_size", f"{WIDTH}x{HEIGHT}", "-framerate", str(FPS), "-i", "pipe:0",
        "-an", "-c:v", "libx264", "-crf", "22", "-threads", "2", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", movie,
    ], stdin=subprocess.PIPE)
    with encoder.stdin as video_source:
        for i in range(count):
            at = i / FPS * SPEED
            image = frame(models, language, at, duration, font) if at < duration else final
            video_source.write(image.tobytes())
    if encoder.wait(timeout=60):
        raise RuntimeError("The replay encoder did not complete.")
    subprocess.run([
        "ffmpeg", "-n", "-loglevel", "error", "-filter_complex_threads", "2", "-i", movie,
        "-vf", "scale=800:-2:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer",
        "-loop", "0", gif,
    ], check=True, timeout=45)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--font-dir", type=Path, default=Path("/usr/share/fonts/truetype/noto"))
    args = parser.parse_args()
    models = measured_requests(json.loads(args.report.read_text()))
    font = fonts(args.font_dir)
    for language in STRINGS:
        render(models, language, args.output, font)


if __name__ == "__main__":
    main()
