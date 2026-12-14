# Original Dock17 intro keyframes

`build_intro.py` produces editable native Blender scenes and 1536 × 864 Cycles
frames with no text. It imports only the already authored Dock17 Iskra and ring;
station hulls, rescue tug, console gauges, beacon, stars, planetary shapes,
hangar and ribbon track are newly authored native meshes. No video provider or
ComfyUI job is launched by this script.

- A, `a-station-eclipse`: blue-lit relay aperture against a dark planetary limb,
  with a stranded orange rescue tug in front of its lower sector.
- B, `b-iskra-distress`: close amber analog instruments and red distress beacon
  on the imported original Iskra cockpit.
- C, `c-hangar-launch`: Iskra ignition in a hangar aisle, facing a thin edge-lit
  ribbon bending out into space.

Run from `examples/dock17` with a new retained output directory:

```sh
/snap/blender/current/blender -b --python-exit-code 1 --python art/garage/story/build_intro.py -- --out /absolute/retained/output
```

Each scene remains editable in `dock17-intro-editable.blend`. For a single shot,
append `--only a-station-eclipse`, `--only b-iskra-distress`, or
`--only c-hangar-launch`. Single-shot builds save a snapshot containing that shot.
Video motion, audio, I2V output and editing require separate production proof.

`build_campaign.py` adds three original 1152 × 648 Cycles story shots using the
same authored hardware: `d-relay-transmitter`, `e-eclipse-rings`, and
`f-warm-docking`. These show an original communications mast/dish, paired active
navigation rings against an eclipsed world, and a warm rescue tug arrival with
lit habitat windows and implied passengers. It saves `campaign-shots-editable.blend`.
Use `--out /absolute/retained/output` and optional `--only` with the shot basename.

During framing, the initial launch camera stood inside the right hangar wall,
producing a black frame. The camera was moved into the clear hangar aisle at
glTF `(2.2, 2.2, -8)` and aimed toward `(0, 1, 8)`; old renders are retained.
Only a visually inspected nonblack frame should be selected for I2V.

`assemble_snapshot.py` can combine three inspected single-shot revisions into
one `.blend` without deleting old source snapshots. It appends the selected scenes,
names them `FINAL A`, `FINAL B`, `FINAL C`, copies PNGs and records their hashes.

## Русский

Три оригинальных кадра вступления создаются в Blender/Cycles без надписей.
A — станция и аварийный спасательный буксир на фоне тёмного края планеты.
B — янтарные аналоговые приборы и красный аварийный маяк «Искры».
C — запуск «Искры» из ангара к тонкой светящейся трассе.
Все новые объекты созданы нативной геометрией. Скрипт сохраняет редактируемую
сцену; генерация видео и звука является отдельным этапом. Первый чёрный кадр C
возник из-за камеры внутри стены ангара; камера перенесена в свободный проход.
