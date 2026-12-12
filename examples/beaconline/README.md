# Moonward

An original Russian-language tower defense and a measured Robot-System CPU Node workload. [Play](https://zoriyai.github.io/Robot-System/play/moonward/) · [English report](https://zoriyai.github.io/Robot-System/play/moonward/notes.en.html) · [Отчёт по-русски](https://zoriyai.github.io/Robot-System/play/moonward/notes.html)

From this directory, install the locked development dependencies, build, and serve the static files.

```sh
npm ci
npm run typecheck
npm test
npm run build
python3 -B -m http.server 4193 --bind 127.0.0.1 --directory public
```

Open http://127.0.0.1:4193/. The game runs entirely in the browser. It uses Web Audio and stores campaign progress and preferences in the browser's local storage.

The Node tests run all three sectors. The repository browser test checks mobile controls and the published build. The [evidence](public/evidence.json) records the separate full touchscreen playthrough and the exact CPU Model Server request results. See [art production notes](ASSETS.md) for the fantasy illustration pack and provenance. The historical procedural draft is retained in the initial case commit.
