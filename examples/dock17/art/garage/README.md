# Original Blender garage assets

All mesh construction is original native Blender geometry. No downloaded models,
textures, or recreated franchise silhouettes. `build_garage.py` authors Vector
and Manta; `build_modules.py` authors physical upgrades and modular scenery.
Editable source pieces are preserved in the generated `.blend` evidence files.

| Runtime GLB | Bytes | Triangles | Material batches |
| --- | ---: | ---: | ---: |
| `vector.glb` | 108648 | 3732 | 8 |
| `manta.glb` | 118400 | 4080 | 8 |
| `upgrade-modules.glb` | 64488 | 2320 | 15, in 5 physical groups |
| `relay-arch.glb` | 19896 | 692 | 3 |
| `eclipse-rocks.glb` | 6744 | 152 | 2 |

Runtime GLBs use EXT_meshopt_compression and the application's existing bundled
MeshoptDecoder. The `*-source.glb` files are original uncompressed Blender
exports; float quantization is disabled during compression. `verify_runtime.mjs`
decodes both through the real project GLTFLoader and compares exact triangles,
mesh names, material names, sockets and bounds. `runtime-readback.json` records
the measured result and hashes. `verify_native.py` fresh-imports all five native
exports into Blender and renders the imported geometry; `native-readback.json`
records the actual source import bounds.

Bike coordinates match Iskra: glTF metres, +Y up, +Z forward, base-relative origin.
Both models preserve exact `root_bike`, `socket_thruster_L`,
`socket_thruster_R`, `socket_pilot` and `socket_cam_anchor` names.

| Bike | Overall width | Length | Engine sockets X / Y / Z |
| --- | ---: | ---: | --- |
| Vector | 1.40 m | 4.253 m | ±0.49 / 0.355 / -2.035 |
| Manta | 2.230 m | 4.938 m | ±0.77 / 0.365 / -2.37 |

Vector uses narrow amber armour, teal compact pods, open triangulated frame and
upright split V tail. Manta uses a long cobalt arrowhead, broad swept stabilizers,
outboard pontoons, horizontal rear lamps and red accent slashes. Both include an
original crouched pilot. The square `*-thumb.webp` files are encoded from native
Cycles renders, 512 × 512 pixels, below 12 KB each.

Upgrade empties are exact `Thruster`, `Stabilizer`, `Brake`, `Capacitor`, `Cooling`.
Each owns physical meshes in bike-root coordinates based on Iskra's mounting
envelope. They may be shown independently. Capacitor sits on the rear trunk;
Cooling inserts sit next to the saddle; Brake panels rise on both shoulders;
Stabilizer blades extend outboard; Thruster collars surround the original ports.
Renderer alignment to alternate engine spacing remains runtime responsibility.

Relay arch travels along +Z, is base-centred at Y=0, and spans 16.4 m overall,
11.12 m high, 1.7 m deep. Inner leg clearance exceeds 14 m, roof clearance 10 m.
Eclipse rocks are a base-relative opaque cluster, width 35.957 m, height 27.2 m,
depth 21.498 m. They belong outside the road footprint.

Reproduce from `examples/dock17`, supplying new retained evidence directories:

```sh
/snap/blender/current/blender -b --python-exit-code 1 --python art/garage/build_garage.py -- --evidence /absolute/evidence/bikes
/snap/blender/current/blender -b --python-exit-code 1 --python art/garage/build_modules.py -- --evidence /absolute/evidence/modules
/snap/blender/current/blender -b --python-exit-code 1 --python art/garage/verify_native.py -- --evidence /absolute/evidence/native
```

For each asset, compress with the pinned command (substitute its basename), then
run the bundled-decoder comparison:

```sh
npm exec --yes --package=gltfpack@1.3.0 -- gltfpack -i art/garage/vector-source.glb -o art/garage/vector.glb -cc -kn -km -noq
node art/garage/verify_runtime.mjs
```

No deletion operators are used. Runtime browser integration and owner visual
acceptance are separate from native DCC and exact decoder verification.

## Русский

Модели оригинальные, созданы геометрией Blender. Vector — узкий янтарный гонщик
с бирюзовыми двигателями, открытой рамой и V-хвостом. Manta — длинный кобальтовый
гонщик с красными акцентами, широкими стабилизаторами и горизонтальными фонарями.
Обе модели имеют оригинального низко пригнувшегося пилота. Масштаб и направления
совпадают с «Искрой», имена точек двигателей сохранены точно.

Пять физических улучшений доступны отдельными именованными группами. Арка и
скальный кластер — тоже оригинальные Blender-ассеты. Исходные GLB сохранены;
Meshopt-копии не используют квантование и после декодирования содержат точно те
же треугольники. Реальный повторный импорт Blender и рендеры выполнены.
Браузерное подключение и визуальная приёмка владельца проверяются отдельно.
