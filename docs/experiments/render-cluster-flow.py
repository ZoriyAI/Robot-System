"""Render the two cluster diagrams and GIFs from the local Node evidence.

Run from the repository root with Pillow installed:
python3 -B docs/experiments/render-cluster-flow.py docs/assets
"""

import argparse
from collections import namedtuple
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = json.loads((ROOT / "docs/CLUSTER-NODE32-RESULTS.json").read_text())
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
Point = namedtuple("Point", ("x", "y"))
POSITIONS = {"client": Point(148, 271), "main": Point(477, 271), "node": Point(780, 168),
             "node2": Point(790, 357), "node3": Point(488, 420)}
SIZES = {"client": (184, 102), "main": (224, 108), "node": (198, 96), "node2": (178, 74), "node3": (178, 74)}
TEAL = "#57e0c7"
BLUE = "#94b7ff"
GOLD = "#ffcd84"
ROSE = "#ff9c9f"
MUTED = "#9aafc7"
TRACK = "#3d5978"


def font(size, *, bold=False):
    return ImageFont.truetype(str(FONT_DIR / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), size)


def border(start, end, width, height):
    dx, dy = end.x - start.x, end.y - start.y
    ratio = min((width/2 + 4)/abs(dx) if dx else 1, (height/2 + 4)/abs(dy) if dy else 1)
    return start.x + dx*ratio, start.y + dy*ratio


def connection(draw, origin, target, color, progress=None):
    p, q = POSITIONS[origin], POSITIONS[target]
    x1, y1 = border(p, q, *SIZES[origin])
    x2, y2 = border(q, p, *SIZES[target])
    draw.line((x1, y1, x2, y2), fill=color, width=3 if progress is not None else 1)
    if progress is None:
        return
    angle = math.atan2(y2-y1, x2-x1)
    arrow = [(x2,y2), (x2-10*math.cos(angle-.45),y2-10*math.sin(angle-.45)),
                    (x2-10*math.cos(angle+.45),y2-10*math.sin(angle+.45))]
    draw.polygon(arrow, fill=color)
    x, y = x1+(x2-x1)*progress, y1+(y2-y1)*progress
    draw.ellipse((x-6,y-6,x+6,y+6), fill=color)


def stages(lang):
    ru = lang == "ru"
    def phrase(en, russian):
        return russian if ru else en
    main = EVIDENCE["main"]
    node = EVIDENCE["node"]
    size = f'{main["artifact"]["bytes"]/2**30:.1f}'
    duration = f'{node["transfer_seconds"]:.1f}'
    if ru:
        size, duration = size.replace(".", ","), duration.replace(".", ",")
    return [
        (phrase("Main verifies the model", "Main проверяет модель"),
         phrase(f"Stores {size} GiB under the verified SHA-256.", f"Сохраняет {size} ГиБ под проверенным SHA-256."),
         None, "main", BLUE),
        (phrase("Node connects to Main", "Нода подключается к Main"),
         phrase("Main checks free RAM, disk and the engine build.", "Main проверяет свободную RAM, диск и версию движка."),
         ("node","main"), "node", BLUE),
        (phrase("Main sends the approved GGUF", "Main передаёт утверждённый GGUF"),
         phrase(f"The verified transfer took {duration} seconds.", f"Проверенный перенос занял {duration} секунды."),
         ("main","node"), "node", TEAL),
        (phrase("OpenCode sends one request", "OpenCode отправляет запрос"),
         phrase("Main reads the model ID and selects a ready replica.", "Main находит готовую ноду по ID модели."),
         ("client","main"), "main", GOLD),
        (phrase("One Node owns the stream", "Поток выполняется на одной ноде"),
         phrase("Main keeps the request on the selected Node until it finishes.", "Main оставляет запрос на выбранной ноде до конца."),
         ("main","node"), "node", GOLD),
        (phrase("The answer returns through Main", "Ответ возвращается через Main"),
         phrase("Node streams text to Main. Main relays it to OpenCode.", "Нода отдаёт текст Main, а Main передаёт его в OpenCode."),
         ("node","main","client"), "client", TEAL),
        (phrase("The only Node is busy", "Единственная нода занята"),
         phrase("Main holds one waiting request. Extra requests get 429.", "Main ставит один запрос в очередь. Остальным отвечает 429."),
         ("client","main"), "main", GOLD),
        (phrase("The request exceeds the context", "Запрос не вмещается в контекст"),
         phrase("Main reports the actual input size and the Node's context limit.", "Main сообщает размер входа и предел контекста ноды."),
         ("main","client"), "client", ROSE),
        (phrase("A worker drops before dispatch", "Нода отключилась до передачи запроса"),
         phrase("Main excludes it and chooses a ready matching replica.", "Main исключает ноду и выбирает готовую реплику той же версии."),
         ("main","node2"), "node2", GOLD),
        (phrase("The stream breaks after dispatch", "Связь оборвалась во время ответа"),
         phrase("Main reports the interruption. The same call is never replayed.", "Main сообщает об обрыве. Тот же запрос автоматически не повторяется."),
         ("main","client"), "client", ROSE),
        (phrase("A Node has insufficient RAM or disk", "Ноде не хватает RAM или диска"),
         phrase("Main declines placement and keeps the verified file on Main.", "Main отклоняет размещение и сохраняет проверенный файл у себя."),
         ("node","main"), "main", ROSE),
        (phrase("The file transfer fails verification", "Файл не прошёл проверку"),
         phrase("Main waits for a matching hash before starting the model on that Node.", "Main ждёт совпадения SHA-256 и только потом запускает модель."),
         ("node","main"), "main", ROSE),
        (phrase("A Node needs an update", "Ноду нужно обновить"),
         phrase("Proposed rollout: drain, apply, verify and return to service.", "План: завершить текущие запросы, обновить, проверить и вернуть ноду."),
         ("main","node2"), "node2", BLUE),
    ]


def render(lang, step, progress):
    ru = lang == "ru"
    image = Image.new("RGB", (980, 580), "#101d30")
    draw = ImageDraw.Draw(image)
    for index, line_color in ((154, "#1a2b43"), (196, "#192a40"), (237, "#18293f")):
        draw.ellipse((477-index,271-index,477+index,271+index), outline=line_color, width=1)
    draw.rectangle((0,0,980,92), fill="#101d30")
    draw.text((34, 25), "Кластер Robot-System" if ru else "Robot-System cluster", fill="#f4f8ff", font=font(35,bold=True))
    draw.text((35, 68), "Управление и поток ответа" if ru else "Model deployment and request routing",
              fill=MUTED, font=font(17))
    title, description, route, focus, color = stages(lang)[step]
    for origin, target in (("client","main"),("main","node"),("main","node2"),("main","node3")):
        connection(draw, origin, target, TRACK)
    if route:
        for origin, target in zip(route,route[1:]):
            connection(draw, origin, target, color, progress)
    labels = {"client":("OpenCode","Домашний ПК" if ru else "Home computer"),
              "main":("Main Server","Каталог · выбор ноды" if ru else "Registry · routing"),
              "node":("Node 01","32 ГиБ · проверено" if ru else "32 GiB · verified"),
              "node2":("Node 02","Пример реплики" if ru else "Illustrative replica"),
              "node3":("Node 03","Пример реплики" if ru else "Illustrative replica")}
    for ident, (x, y) in POSITIONS.items():
        width,height=SIZES[ident]
        rect=(x-width/2,y-height/2,x+width/2,y+height/2)
        primary=ident=="main" or focus==ident
        outline=color if focus==ident else TEAL if ident=="main" else TRACK
        draw.rounded_rectangle(rect,18, fill="#243a55" if primary else "#182b43", outline=outline,width=2)
        label,sub=labels[ident]
        draw.text((x,y-13),label,anchor="mm",fill="#f4f8ff",font=font(22,bold=True))
        draw.text((x,y+17),sub,anchor="mm",fill="#c5d7ec" if primary else MUTED,font=font(14))
    draw.rounded_rectangle((33,479,947,555),14,fill="#172a40")
    draw.rectangle((33,493,37,541),fill=color)
    draw.text((54,490),title,fill="#f4f8ff",font=font(24,bold=True))
    draw.text((55,527),description,fill="#c5d7ec",font=font(16))
    return image


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    args=parser.parse_args()
    args.destination.mkdir(parents=True,exist_ok=True)
    for lang in ("en","ru"):
        images=[]
        for step in range(len(stages(lang))):
            for pulse in (.07,.27,.49,.72,.93):
                images.append(render(lang,step,pulse))
        stem=args.destination / f"cluster-flow.{lang}"
        render(lang,5,.57).save(str(stem)+".png")
        images[0].save(str(stem)+".gif",save_all=True,append_images=images[1:],duration=440,loop=0,optimize=True)


if __name__ == "__main__":
    main()
