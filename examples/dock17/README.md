# Dock‑17

[Play on GitHub Pages](https://zoriyai.github.io/Robot-System/play/dock17/) · [Играть по-русски](https://zoriyai.github.io/Robot-System/play/dock17/ru/) · [Русская документация](README.ru.md)

Race the Iskra‑01 around an orbital shipyard. Race three opponents over two laps or run a solo time trial. Use boost and cooling pads, and stay behind a rival to recharge boost faster.

## Play

- On a phone, rotate left for a wider view. Move the circular stick up for throttle, down to brake and sideways to steer. The larger Brake and Boost buttons work with your other thumb.
- On a keyboard, use WASD or the arrow keys. Space applies boost. Escape pauses.
- On a compatible phone, open **Controls and sound → Enable tilt**, allow motion access and hold the phone in a comfortable position until it says **Tilt ready**. Use the HTTPS page for sensors. The game gives separate messages for blocked access and a missing sensor stream. [Device Orientation standard](https://www.w3.org/TR/orientation-event/).

## Build and verify

Use Node.js 20 or newer and npm from the example directory.

~~~sh
npm ci --ignore-scripts
npm test
npm run build
npm run verify:build
~~~

Open **public/index.html** for English or **public/ru/index.html** for Russian. Each file contains the renderer, models and audio required for a race. The language links work with both files served over HTTP from the public directory. The committed build uses pinned Three.js r187 and esbuild. **npm run build:qa** stages diagnostic builds under **.runs/qa/** for the same game.

## Robot-System workload

Qwen 27B through Main wrote the platform and slipstream functions. A cloud Bot Node wrote the braking cue. Huihui called an independent local test tool. After counterexamples, the two code submissions scored 10/10 and 8/8 in their focused test sets. The public source tests check the integrated implementation. [Recorded checks](public/evidence.json) · [Cluster follow-up](https://github.com/ZoriyAI/Robot-System/issues/141) · [Execution receipts](https://github.com/ZoriyAI/Robot-System/issues/142).

The r6 tests cover 69 input assertions, deterministic two-lap simulation, Chromium launch and touch emulation, and injected tilt events. Physical sensors and phone frame rates remain to be measured. [Source browser test](../../tests/browser/dock17.spec.js).

The assets are documented in [Assets and notices](ASSETS.md). The project is available under the [Robot-System Noncommercial Source License](../../LICENSE). Included MIT software has separate notices.
