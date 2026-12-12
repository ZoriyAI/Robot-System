# Moonward

[По-русски](README.ru.md)

An original Russian-language tower defense and a measured Robot-System CPU Node workload. [Play](https://zoriyai.github.io/Robot-System/play/moonward/) · [English report](https://zoriyai.github.io/Robot-System/play/moonward/notes.en.html) · [Отчёт по-русски](https://zoriyai.github.io/Robot-System/play/moonward/notes.html)

From this directory, install the locked development dependencies, build, and serve the static files.

```sh
npm ci
npm run typecheck
npm test
npm run build
python3 -B -m http.server 4193 --bind 127.0.0.1 --directory public
```

Open http://127.0.0.1:4193/. The game runs entirely in the browser. It uses Web Audio. The browser stores the player alias, campaign progress, preferences and active battle locally for this origin. Choose **Continue battle** after a reload to restore the current wave, towers, hero and gold.

To share a ranked table with other people on the same server, run the optional Node.js service. The service requires Node.js 22.13 or newer with SQLite available. Use Node.js 26 for the documented workflow.

```sh
npm run build
npm run test:leaderboard
npm run serve:leaderboard -- /path/outside/the/repository/scores.sqlite 4268
```

Open http://127.0.0.1:4268/, expand the leaderboard and choose **Начать рейтинговый бой**. Every participant starts the Lunar Grove with Mira and zero talents. On victory, the player can submit the recorded commands. The server derives integrity, defeated enemies and elapsed simulation steps by replaying the run. The table stores the best score per browser identity under the current rules. Keep the SQLite file outside the public directory and Git. A static GitHub Pages build has no ranking API. The player alias and active save stay in the browser, and there is no cross-device sign-in yet.

The Node tests run all three sectors. The repository browser test checks mobile controls and the published build. The [evidence](public/evidence.json) records the separate full touchscreen playthrough and the exact CPU Model Server request results. See [art production notes](ASSETS.md) for the fantasy illustration pack and provenance. The historical procedural draft is retained in the initial case commit.
