import assert from "node:assert/strict";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { templateText } from "./src/words.mjs";

const root = fileURLToPath(new URL(".", import.meta.url));
const flags = process.argv.slice(2);
assert.ok(flags.every((flag) => flag === "--qa" || flag === "--check") && flags.length <= 1,
    "Pass either --qa or --check, or run without flags to build the public files.");
const qa = flags.includes("--qa");
const check = flags.includes("--check");
const read = (name) => readFile(join(root, name), "utf8");
const escapeHtml = (text) => text.replace(/[&<>"']/g, (char) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);

const [template, style, ...licenses] = await Promise.all([
    read("index.template.html"),
    read("src/style.css"),
    read("../../LICENSE"),
    read("licenses/Three.js-MIT.txt"),
    read("licenses/Meshoptimizer-MIT.txt"),
]);
const notices = licenses.map((license) => license.trim()).join("\n\n");
assert.ok(!notices.includes("-->"), "A license needs escaping before it can appear in an HTML comment.");
const bundled = await build({
    absWorkingDir: root,
    entryPoints: ["src/game.mjs"],
    write: false,
    bundle: true,
    minify: true,
    platform: "browser",
    format: "esm",
    legalComments: "inline",
    supported: { "inline-script": false },
    loader: { ".glb": "dataurl", ".wav": "dataurl" },
    define: { __DOCK17_QA__: JSON.stringify(qa) },
});
for (const lang of ["en", "ru"]) {
    const page = template.replace(/\{\{(\w+)\}\}/g, (_, key) => {
        assert.ok(Object.hasOwn(templateText[lang], key), "Missing " + lang + " copy for " + key);
        return escapeHtml(templateText[lang][key]);
    }).replace("<!--INLINE_CSS-->", () => style)
        .replace("<!--INLINE_JS-->", () => bundled.outputFiles[0].text)
        .replace("<!--LICENSE_NOTICES-->", () => "<!--\n" + notices + "\n-->");
    const bytes = Buffer.byteLength(page);
    assert.ok(bytes <= 4_400_000, "The standalone build exceeds the 4,400,000-byte budget.");
    const destination = join(root, qa ? ".runs/qa" : "public", lang === "ru" ? "ru/index.html" : "index.html");
    if (check) {
        assert.equal(await readFile(destination, "utf8"), page, "Regenerate the committed " + lang + " build.");
    } else {
        await mkdir(dirname(destination), { recursive: true });
        await writeFile(destination, page);
    }
    console.log(lang + " · " + bytes + " bytes");
}
