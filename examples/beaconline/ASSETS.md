# Moonward artwork

The landscape, hero and building illustrations were generated with the built-in ImageGen tool. The images were downscaled to WebP and the portrait and creature sheets cropped. The game uses separate HTML text and controls. The forest guard is a native local ComfyUI render from an original prompt proposed by Huihui 9B and refined during visual review.

| Files under `public/art` | Illustration brief |
| --- | --- |
| `moon-grove.webp` | A moon mage with a golden silver-branch staff in an enchanted forest, ancient standing stones, a spectral stag, and a dark left side for the title. |
| `ashen-pass.webp` | An ash-covered mountain pass, a rune bridge, a remote keep, winged imps and an amber campfire against cold snow. |
| `rift-heart.webp` | The antlered Shadow King over a violet rift surrounded by standing stones, ancient stairs, an aurora and ribbons of magic. |
| `mira.webp`, `ivo.webp` | A matching portrait pair. The moon sorceress has a green embroidered hood and amber magic. The frost mage wears blue, with silver braids and a crystal clasp. |
| `pulse.webp`, `arc.webp`, `frost.webp`, `barracks.webp`, `scout.webp`, `ram.webp`, `swarm.webp`, `boss.webp` | Eight independent isometric miniature silhouettes on a charcoal background. An archer tower, ballista, mage tower, barracks, wolf, stone golem, winged imp and antlered king. |
| `playtest-*.webp` | Screenshots taken while playing the final browser build. |
| `forest-guard.webp` | An original moon-grove spearman in leaf-green wool with a bronze crescent shield. Local Z-Image Turbo render. [ComfyUI workflow](production-guard-workflow.json) · [Measured record](public/evidence.json). |
| `hero-warrior.webp`, `hero-mage.webp`, `hero-archer.webp` | Full-body playable heroes. Three native local Z-Image Turbo jobs, followed by ComfyUI BiRefNet foreground matting and game-ready alpha WebP exports. [Render graphs](workflows/) · [Timings](public/evidence.json). |
| `hero-movement.mp4`, `hero-movement.webp` | Actual 390 × 844 Chromium touchscreen recording and a still, shows Radan moving, casting, earning gold, and buying a live tower upgrade. The captions describe the recorded play. |
| `map-grove.webp`, `map-pass.webp`, `map-rift.webp` | Three native ComfyUI orthographic terrain illustrations for gameplay. Canvas places the actual roads, units and effects. [Render graphs](workflows/) · [Measurements](public/evidence.json). |
