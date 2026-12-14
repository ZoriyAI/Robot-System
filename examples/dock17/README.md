# Dock‑17

[Play on GitHub Pages](https://zoriyai.github.io/Robot-System/play/dock17/) · [Играть по-русски](https://zoriyai.github.io/Robot-System/play/dock17/ru/) · [Русская документация](README.ru.md)

Race the Iskra‑01 around an orbital shipyard. Race three or five opponents over two laps or run a solo time trial. Use boost and cooling pads, and stay behind a rival to recharge boost faster.

The start screen shows the live shipyard and Iskra. On the first straight you pass the Tern /17 repair berth. Iskra and the berth use baked ambient occlusion. Nine service portals alternate cool and warm pools of light baked in Blender, and in Standard quality the two nearest fixtures also light the moving bike and trace visible beams near the arches. The start gate, service arches and nearby structures cast shadows across the deck and onto the racers. Each bike casts its own shadow, with a soft Blender-baked contact shadow present in both quality settings. The orbital backdrop includes distant stars, Blender nebulae and an inhabited planet. At speed, the outer stars stretch and the twin engine wakes lengthen under boost. Low keeps the baked scene lighting and uses the direct render path. Each language ships in a standalone HTML file of about 4.36 MB.

## The Last Beacon

The story campaign opens with a short, captioned film. A stranded passenger tug needs Dock‑17's racing beacons to guide it home. An orbital time trial restores contact, a rival race carries a transmitter to Relay, and two rings on Eclipse supply the approach coordinates. Each completed objective unlocks the next chapter. Free racing and practice remain available from the menu.

Earn credits from completed events and use them in the garage. Vector trades a little top speed for grip and braking. Manta favours top speed and boost. Five per-bike upgrade categories change their physics and Blender-authored equipment. Progress, credits and equipment are saved in the browser. Both languages share the same profile on the same site.

The preview ran the campaign on a fresh stock Iskra in Chromium with simulated controls, including a failed objective, retry, final chapter, epilogue and reload. A separate browser run bought Vector and its first thrust upgrade with race earnings. Physical iPhone tilt and subjective racing feel are separate playtests. [Asset and media provenance](ASSETS.md).

## Play

Landing is confirmed only when the bike descends onto the supported deck. Glancing the edge or reaching the deck from below returns the rider to the approach. On small touch screens the speed and resource gauges leave the Brake target clear. Chromium checked seven mobile viewport configurations. [Course checks](tests/course-catalog-check.mjs)

After a short jump, the bike stops with a clear run-up and explains how to retry. The course tests verify a normal-throttle landing after recovery on each route. [Course checks](tests/course-catalog-check.mjs)

Manual keyboard steering takes priority over tilt even with a driving pedal focused. When the bike is airborne, neutral steering uses the same quarter-strength steering limit as direct input. Faster approaches show ring lane guidance sooner, and braking guidance takes priority before a bend. Both graphics modes show peripheral speed cues during a run. Low uses a softer cue and respects reduced motion. A held analog Throttle keeps its setting when Boost is pressed. A manual brake wins if a controller and touch or keyboard apply competing pedal inputs. [Input regression](tests/controls-check.mjs) · [Flight and handling regression](tests/simulation-check.mjs)

- On a phone, steer with the left thumb and use Throttle, Brake and Boost on the right. Holding Throttle gives full power; slide down to ease off. Controls and sound also offers the original two-axis stick. On Android, start from Chrome to enter fullscreen, or use **Full screen** in the pause menu.
- On a keyboard, use WASD or the arrow keys. Space applies boost. Escape pauses.
- With a standard-mapped gamepad, steer with the left stick or D-pad. RT accelerates, LT brakes, and the bottom face button applies boost.
- On a compatible phone, open **Controls and sound → Enable tilt**, allow motion access and hold the phone in a comfortable position until it says **Tilt ready**. Right edge down steers right. Tilt the top away to accelerate or toward you to brake. On HTTPS, the game can calibrate using orientation or accelerometer readings. It fuses accelerometer and gyroscope readings when both are available on the motion fallback. If readings stop during a run, resume with the on-screen stick or recalibrate. [Device Orientation standard](https://www.w3.org/TR/orientation-event/).
- **Tilt sensitivity** adjusts steering and throttle/brake independently from 60 to 150%. Values above 100% need less movement. Settings are stored in the browser. The steering response is softer near the centre, and releasing the steering input helps the bike settle into its current lane.

### Full screen and Home Screen

Starting a race requests fullscreen on browsers that support game elements in fullscreen. On iPhone, open the HTTPS address in Safari, choose **Share → Add to Home Screen**, enable **Open as Web App**, then tap the new Dock-17 icon. Leave the first launch online until it says **Available offline**. The local app cache holds both languages. [Apple's Home Screen instructions](https://support.apple.com/guide/iphone/iphea86e5236/ios).

During a race, steering, the camera and the HUD use one landscape coordinate system. The game keeps the last stable viewport during rotation and uses the full visible area once the dimensions settle. The HUD respects the notch and Home indicator. If an iPhone still rotates while you are steering, turn on Portrait Orientation Lock before opening the game, start a race and turn the phone to the left. For tilt calibration in that setup, pause the race and enable tilt while holding the phone sideways. [Apple’s rotation controls](https://support.apple.com/guide/iphone/rotate-your-iphone-screen-iph3badf94ec/ios).

### The orbital circuit

The original 1.29 km track rises to a ramp, opens into a 34 m jump and climbs into a 44 m vertical loop. The jump follows a ballistic trajectory. Move the stick up or down in the air to trim the nose for landing, or use Q and E. Taking an optional ring in a solo trial subtracts time from the score. In a race, it gives a speed impulse. A run with a successful jump can save a ghost on the unadjusted clock. A fall returns the bike to the approach and costs time.

### Cinematic effects

Open **Controls and sound → Cinematic effects** in Standard quality to compare SSAO, expanded bloom and depth of field. Contrast, saturation, temperature, exposure, vignette and grain are adjustable. SSAO, expanded bloom and depth of field default to off. **Reduce camera motion** keeps the sky and camera steady and suppresses motion streaks and animated grain.

### Race your own ghost

Choose **Time trial**. The first run coaches you through throttle, steering, braking and boost as you drive. Finish once to save your line. On the next run, the cyan ghost follows your fastest recorded line and you see the time gap at three gates. The ghost has no collision and does not change the bike's handling. The results screen lists all three readings. Turn off **Show your ghost in time trials** in settings to hide the bike and keep the times. Your browser stores the replay locally. If storage is unavailable, it remains usable until the page is closed or reloaded.

### Race AI rivals

Choose **Race rivals** to open the starting grid. Select three or five opponents and Rookie, Standard or Expert difficulty, then choose **Start race**. Each race has two laps. Rivals pick passing lines and change pace before turns. The HUD shows your position, the current leader and their lead in metres along the course. The finish screen shows each pilot’s position and completion status.

### Practise the first turn

Select **Practice a turn** in the main menu. Each attempt starts at the same rolling speed on the first straight and displays your distance to the apex, then to the end of the exercise. The result shows elapsed time, speed at the curve exit and whether you touched the wall. Choose **Repeat the turn** to try a different braking point. Practice does not write race or time-trial records. [Turn practice checks](tests/corner-practice-check.mjs).

## Build and verify

The new Iskra R2 model uses eight mesh batches and 5,256 triangles. The race and time trial retain separate personal bests and show the finish-time comparison before retry. The fixed-step driving tests cover countersteer, stationary steering, brake priority, and loss of a gamepad connection. The two-lap replay finished in 53.622 seconds with zero wall-contact ticks. [Asset recipe](ASSETS.md) · [Driving checks](tests/simulation-check.mjs)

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

The preview has 272 synthetic input checks, including both landscape directions, rotated touch coordinates, independent tilt gains, motion-only input and interrupted sensor streams. The replay tests cover three gate readings, an identical repeat, a one-second delay, invalid saved data and an incomplete lap. [Input checks](tests/controls-check.mjs) · [Filter checks](tests/gravity-filter-check.mjs) · [Replay checks](tests/trial-trace-check.mjs).

Chromium with SwiftShader verified the ghost after reload, touch and tilt preferences, native element fullscreen and the two render paths. The owner confirmed tilt input on an iPhone Pro Max in the previous preview. The revised handling, Home Screen launch and frame rate on that phone still need a device run.

The assets are documented in [Assets and notices](ASSETS.md). The project is available under the [Robot-System Noncommercial Source License](../../LICENSE). Included MIT software has separate notices.

Blender is the authoring source for new models, scenery, material bakes and UI artwork. The deck and ceramic surfaces use new Cycles albedo bakes. The asset inventory identifies the existing sources and the work that still needs a Blender replacement. [Blender production workflow](ASSETS.md#blender-production).
