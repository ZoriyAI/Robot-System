import { readFile, writeFile } from "node:fs/promises";

const read = (file) => readFile(new URL(file, import.meta.url), "utf8");
const [template, css, script] = await Promise.all(["index.html", "style.css", "motion-app.js"].map(read));
const notices = await Promise.all(["../LICENSE", "../licenses/Motion-MIT.md",
  "../licenses/Framer-Motion-MIT.md"].map(read));
const icon = (await readFile(new URL("favicon.ico", import.meta.url))).toString("base64");
const studio = (await readFile(new URL("../docs/assets/studio-workspace.png", import.meta.url))).toString("base64");
const standalone = template
  .replace('<link rel="stylesheet" href="style.css">', () => `<style>\n${css}</style>`)
  .replace('href="favicon.ico"', `href="data:image/x-icon;base64,${icon}"`)
  .replace('src="../docs/assets/studio-workspace.png"', `src="data:image/png;base64,${studio}"`)
  .replace('  <script defer src="motion-app.js"></script>\n', "")
  .replace("</body>", () => `<script>\n${script}</script>\n</body>\n<!--\n${notices.join("\n\n")}\n-->`);
if (standalone === template || /<script[^>]+src=/.test(standalone)) {
  throw new Error("Presentation assets were not embedded");
}
await writeFile(new URL("complete.html", import.meta.url), standalone);
