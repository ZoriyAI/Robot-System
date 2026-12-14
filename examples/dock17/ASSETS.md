# Dock‑17 assets and notices

The repository's [Noncommercial Source License](../../LICENSE) covers the original project source and artwork. Third-party libraries retain their own terms.

## Blender production

Build and revise Dock‑17 models, authored scenery, static material bakes and interface artwork in Blender. Preserve the editable scene or deterministic Blender script. Review the model at racing distance and in the landscape mobile view before spending geometry on details. Export game geometry to GLB with metres, +Y up and stable material and attachment names. Bake static lighting in Cycles and render artwork for the interface with transparent backgrounds when needed. Verify the exported asset in Three.js. The browser game supplies motion, live values and interactive controls.

Some procedurally rendered environment geometry still needs Blender source replacements. The original ComfyUI albedos and archive platforms are retained as earlier references.

| Files | Origin |
| --- | --- |
| models/iskra-01.glb, models/dock-17-start.glb | Original geometry constructed in Blender for this project. ComfyUI concept renders informed the bike and gantry. |
| models/iskra-01-r2.glb | Original Iskra R2 geometry built in Blender from [the source script](art/build_iskra_r2.py). The 274,416-byte export contains eight material batches, 5,256 triangles and the original attachment points. Blender 5.3.1 reimported the model and reproduced the same file hash on a second export. |
| models/dock17-tern-repair.glb | Original Tern /17 repair berth constructed in Blender 5.3.1 with [the source script](art/build_dock_sector.py). The export contains 29,920 triangles in seven material batches and has no external texture dependencies. A separate original ComfyUI concept informed the lighting and depth review. |
| models/iskra-01-r2-baked.glb, models/dock17-tern-repair-baked.glb | Runtime exports of the same original meshes with Cycles ambient occlusion in glTF occlusion textures. The bake procedures are [Iskra AO](art/bake_iskra_ao.py) and [Tern AO and irradiance](art/bake_tern_light.py). The Tern runtime export quantizes normals and UVs without changing float32 positions. |
| models/iskra-instrument.glb | The original Blender [telemetry instrument](art/build_iskra_instrument.py) has 1,277 triangles. Two independent emissive bars, `BOOST` and `HEAT`, display the simulation's player values. |
| art/ui/*.png | Transparent interface fittings, logo, instruments, menu and control icons created in [the base Blender kit](art/build_dock_ui.py), [the detail kit](art/build_dock_ui_detail.py) and [the low-profile control faces](art/build_dock_ui_faces.py). The minimap outline comes from the exact track projection in [minimap.mjs](src/minimap.mjs). The game renders translated labels and telemetry separately. |
| art/blender-materials/*.png | Original repeating graphite and ceramic material patterns authored in Blender. The [Blender generator](art/blender-materials/generate.py) uses Cycles CPU to bake the neutral 256×256 sRGB albedos. Lossless WebP copies supply both runtime albedos. The renderer supplies tint and metalness. |
| art/graphite-deck-albedo.webp, art/warm-ceramic-albedo.webp | Earlier ComfyUI albedo references. The game now uses the Blender bakes above. |
| art/tern-static-irradiance.webp | Cycles direct and indirect station diffuse irradiance, encoded for sRGB sampling in Three.js. The renderer uses it as supplemental static light on opaque Tern surfaces. |
| models/braking_beacon.glb | Original Blender model made for the turn cue. |
| art/blender-pads/*.glb | Original Blender boost and cooling platforms with cyan chevrons and green louvers. The platform bounds and two material groups match the existing placement contract. The [Blender generator](art/blender-pads/build_pads.py) produces both models. |
| art/blender-lighting/iskra-contact.webp | Soft overhead contact shadow cast by the original Iskra geometry, rendered over a Cycles shadow catcher by [bake_bike_contact.py](art/blender-lighting/bake_bike_contact.py). The lossless WebP preserves the alpha from the Blender render. The same moving decal supports both quality tiers. |
| art/blender-lighting/deck-response.webp | Packed linear texture, baked in Blender Cycles by [bake_deck_response.py](art/blender-lighting/bake_deck_response.py). Red stores the tiny staggered deck seams and coating relief. Green stores roughness. Lossless encoding preserves the data channels. |
| art/blender-lighting/runway-pool.png | Original Cycles emission bake for the additive light pools along the track. The [editable generator](art/blender-lighting/bake_runway_pool.py) produces the 128×128 map and Blender source scene. |
| art/blender-lighting/nebula-dust.webp | Original 512×256 Cycles emission bake from the [nebula generator](art/blender-lighting/bake_nebula.py). The packed WebP uses the Blender pixels. Three.js places the same asset on three distant sky layers. |
| art/blender-lighting/service-portal.glb, service-portal-diffuse.webp | Original service arch, light anchor points and Cycles diffuse illumination for a 14 × 30 m deck section. The [Blender source](art/blender-lighting/build_service_portal.py) exports three mesh batches, two light sockets and an editable scene. The renderer instances the arch and applies the same warm or cool tint to its lens, baked floor patch and moving spotlight. |
| public/icon-180.png, public/icon-192.png, public/icon-512.png | Home Screen icons rendered from the original Iskra R2 GLB in Cycles. The [Blender scene generator](art/build_app_icon.py) produces all three PNG sizes from the same lighting and camera. |
| models/boost_pad.glb, models/repair_pad.glb, audio/*.wav | Earlier platform art and audio from the Gemini production pack. The game uses the Blender exports above for platforms and retains the original audio. |
| art/garage/* | Vector, Manta, three cycle studio thumbnails, five visual upgrade modules, Relay arch and Eclipse rocks. Original Blender sources accompany the runtime GLBs. |
| art/garage/story/web/*.mp4 | Opening, Relay, Eclipse and epilogue. Six original Blender shots from [opening](art/garage/story/build_intro.py) and [campaign](art/garage/story/build_campaign.py) were animated locally through the ComfyUI Wan 2.2 TI2V workflow and edited into H.264 media. The opening has bilingual captions and an [original synthesized cue](art/garage/story/opening-sound.py). |
| audio/*.m4a | AAC encodes of the retained WAV effects for the standalone browser build. |
| src/scenery.mjs, src/visual.mjs | Original scene geometry, track presentation, procedural sky and player effects. |

The standalone HTML includes copyright and license notices for [Three.js r187](licenses/Three.js-MIT.txt) and the bundled [Meshoptimizer 1.1 decoder](licenses/Meshoptimizer-MIT.txt).
