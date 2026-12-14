# Original Blender course hardware

Both models are authored by `build_course.py` using native Blender meshes and
Principled PBR materials. No downloaded geometry, textures, or external decoder
is required. All authoring pieces remain editable in the generated `.blend`;
the GLBs contain five material batches each.

| Asset | Origin and glTF basis | Contract |
| --- | --- | --- |
| `jump-ring.glb` | Centre; +Y up, normal +Z | 4.70 m clear opening; approximately 5.80 m outer diameter and 0.45 m depth. `Gate_Emission` is a separately tintable luminous guide. |
| `jump-ring-meshopt.glb` | Same geometry and material/node names | Lossless Meshopt-compressed runtime copy, 74,472 bytes; requires the application's existing MeshoptDecoder. Original GLB is retained. |
| `split-ramp.glb` | Base at Y=0, centred across X; +Z runs uphill | 5.86 m overall width, 4.31 m length, 1.111 m maximum height. Split deck climbs from Y=0.14 to 1.05. `Ramp_Emission` is independently tintable. |

The ramp is presentation hardware, not a collision definition. Runtime course
geometry and jump/landing contracts remain controlled by the simulation.

Reproduce from any directory with absolute script/output paths, or from this
example directory:

```sh
/snap/blender/current/blender --background --python-exit-code 1 --python art/space-course/build_course.py -- --evidence /absolute/retained/evidence --render
/snap/blender/current/blender --background --python-exit-code 1 --python art/space-course/verify_course.py -- --evidence /absolute/retained/roundtrip
npm exec --yes --package=gltfpack@1.3.0 -- gltfpack -i art/space-course/jump-ring.glb -o art/space-course/jump-ring-meshopt.glb -cc -kn -km -noq
node art/space-course/verify_meshopt.mjs
```

The verifier fresh-imports each delivered GLB, checks five material batches and
the ring opening/axis, produces actual imported-model renders, and records exact
bytes, SHA-256, triangles and bounding boxes in `technical-readback.json`.
It preserves prior scenes and performs no deletion. Build artifacts and previews
are generated in the supplied evidence directory. Use a new evidence directory
for each retained revision.

The Meshopt copy preserves all 3,860 triangles exactly after decoding with the
application's Three.js GLTFLoader and bundled MeshoptDecoder. Quantization is
disabled; named material batches remain independently tintable. Exact comparison
and packed SHA-256 are recorded in `meshopt-readback.json`. The runtime copy is
postprocessed from the original Blender geometry, with no mesh substitution.
See the [gltfpack documentation](https://meshoptimizer.org/gltf/) for the preserved
name and compression flags.

## Русский

Обе модели оригинальные и создаются нативными средствами Blender. Источник
сохраняет отдельные редактируемые детали, GLB содержит по пять групп материалов.
Кольцо имеет просвет 4,70 м и центр в начале координат; +Y вверх, нормаль +Z.
Рампа поднимается вдоль +Z, её размеры 5,86 × 4,31 × 1,111 м. Материалы
`Gate_Emission` и `Ramp_Emission` допускают отдельное окрашивание в игре.
Рампа не задаёт физическую коллизию: ею управляет симуляция. Скрипт проверки
заново импортирует готовые GLB в Blender и сохраняет рендеры, размеры и хеши.
Отдельная Meshopt-копия кольца занимает 74 472 байта; квантование отключено,
все 3860 треугольников после декодирования точно совпадают с оригиналом.
Используется уже включённый в приложение MeshoptDecoder. Оригинал сохранён.
