"""Render the original Beaconline textures and icons as portable WebP assets."""
from PIL import Image, ImageDraw, ImageFilter
from math import cos,sin,pi
from pathlib import Path
import random

root = Path(__file__).resolve().parent / "public/assets"
root.mkdir(parents=True, exist_ok=True)

def blend(a, b, x):
    return tuple(round(i*(1-x)+j*x) for i,j in zip(a,b))

def gradient(width,height,top,bottom):
    image = Image.new("RGB",(width,height))
    draw = ImageDraw.Draw(image)
    for y in range(height):
        draw.line((0,y,width,y),fill=blend(top,bottom,y/height))
    return image

def save(image,name):
    path=root/(name+".webp")
    if not path.exists():
        image.save(path,quality=88,method=6)

for stage,(name,color,sky) in enumerate([
    ("coast","#ffa96a",(21,66,94)),("canal","#b1a1ff",(45,51,83)),("storm","#ff788b",(37,46,74))]):
    rng=random.Random(30+stage)
    source=gradient(1200,660,sky,(7,27,39))
    d=ImageDraw.Draw(source)
    d.ellipse((793,86,984,277),fill=color)
    for layer in range(3):
        ridge=[(x,292+layer*39+rng.randrange(45)) for x in range(0,1250,75)]
        d.polygon([(-10,660),*ridge,(1250,660)], fill=blend((40,103,118),(8,32,48),.23+layer*.22))
    for y in range(352,660,6):
        for _ in range(5):
            x=rng.randrange(1200)
            d.line((x,y,x+rng.randrange(10,160),y), fill=blend((21,81,94),(75,147,152),rng.random()*.48),width=2)
    d.polygon([(440,660),(762,431),(906,414),(1062,660)],fill="#29374c")
    d.polygon([(713,660),(818,452),(885,452),(959,660)],fill="#43566d")
    d.line([(725,652),(828,469),(870,469),(944,652)],fill="#7ebcb5",width=4)
    d.polygon([(796,450),(820,173),(885,185),(902,450)], fill="#9aaeb3")
    d.polygon([(853,448),(860,179),(885,184),(902,450)], fill="#607b90")
    d.rectangle((828,226,880,241),fill="#31506a")
    d.rectangle((812,149,895,208),fill="#223954")
    d.rectangle((820,161,888,194),fill=color)
    d.polygon([(805,153),(853,110),(904,154)],fill="#526d87")
    d.line((853,110,853,75),fill="#b3cbd0",width=4)
    d.ellipse((847,67,859,79),fill="#eff7ee")
    glow=Image.new("RGBA",source.size)
    g=ImageDraw.Draw(glow)
    g.polygon([(855,177),(1200,113),(1200,249)],fill=(158,238,228,70))
    g.ellipse((800,115,930,232),fill=(238,197,150,76))
    source=Image.alpha_composite(source.convert("RGBA"),glow.filter(ImageFilter.GaussianBlur(20))).convert("RGB")
    d=ImageDraw.Draw(source)
    if stage>=1:
        for x,y in [(640,265),(1022,370),(700,403)]:
            d.rectangle((x,y,x+48,y+58),fill="#23364e")
            d.line((x,y+12,x+48,y+12),fill=color,width=2)
    if stage==2:
        d.ellipse((966,185,1112,294), fill="#322e48",outline="#ff8fa0",width=5)
        d.ellipse((1001,204,1077,273), fill="#6c3352",outline="#f4a89c",width=3)
        d.ellipse((1036,228,1058,250),fill="#ffe9cc")
    save(source,name)

swatches={"pulse":"#76eed9","arc":"#ffbd68","frost":"#c2a8ff","scout":"#f99172","ram":"#ffbb70","swarm":"#c296fa","boss":"#ff708c","mira":"#67e0ce","ivo":"#c5adff"}
for index,(name,color) in enumerate(swatches.items()):
    source=gradient(320,320,(33,60,82),(9,20,36))
    d=ImageDraw.Draw(source)
    d.ellipse((26,26,294,294),outline="#37566c",width=3)
    if name in {"mira","ivo"}:
        d.ellipse((42,173,278,423),fill=color,outline="#14283c",width=10)
        skin="#c98f71" if name=="mira" else "#e1aa80"
        hair="#733f42" if name=="mira" else "#b9b7c8"
        d.rectangle((137,179,188,236),fill=skin)
        d.ellipse((99,67,221,221),fill=skin,outline="#503c51",width=5)
        d.pieslice((88,59,227,199),180,356,fill=hair)
        d.arc((88,59,229,224),192,338,fill="#1b314e",width=10)
        d.rounded_rectangle((89,123,113,181),radius=6,fill="#253f59",outline=color,width=4)
        for x in (137,178):
            d.rounded_rectangle((x,134,x+14,143),radius=3,fill="#181c2a")
        d.arc((146,157,183,181),10,155,fill="#753d45",width=2)
        d.line((102,177,136,196),fill="#caddec",width=6)
        d.polygon([(78,213),(127,239),(109,278),(59,245)],fill="#25475b")
        d.polygon([(224,213),(191,240),(202,277),(261,245)],fill="#25475b")
    else:
        sides={"pulse":8,"arc":6,"frost":5,"scout":3,"ram":5,"swarm":4,"boss":8}[name]
        for rad,fill,edge in [(109,"#172d43","#50778d"),(86,"#22516a",color),(62,"#294d62",None)]:
            points=[(160+rad*cos(2*pi*i/sides-pi/2),160+rad*sin(2*pi*i/sides-pi/2)) for i in range(sides)]
            d.polygon(points,fill=fill)
            if edge: d.line(points+[points[0]],fill=edge,width=5)
        for i in range(sides):
            angle=2*pi*i/sides-pi/2
            x,y=160+76*cos(angle),160+76*sin(angle)
            d.ellipse((x-6,y-6,x+6,y+6),fill=color)
        d.ellipse((124,124,196,196),fill="#182d45",outline=color,width=6)
        d.ellipse((145,145,175,175),fill="#fff3c9",outline=color,width=5)
    save(source,name)
