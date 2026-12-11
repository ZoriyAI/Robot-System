import { defineConfig } from "@playwright/test";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../..", import.meta.url));
export const site = "http://127.0.0.1:4173";
export const studio = "http://127.0.0.1:4174";
const channel = process.env.ROBOT_BROWSER_CHANNEL;
export default defineConfig({
  testDir: ".",
  workers: 1,
  outputDir: "../../.runs/p0-browser/results",
  reporter: [["list"], ["json", { outputFile: "../../.runs/p0-browser/report.json" }]],
  use: { browserName: "chromium", ...(channel ? { channel } : {}) },
  webServer: [
    {
      command: "python3 -B presentation/build_pages.py .runs/p0-browser/site && python3 -B -m http.server 4173 --bind 127.0.0.1 --directory .runs/p0-browser/site",
      url: site,
      cwd: root
    },
    {
      command: "python3 -B studio.py --port 4174",
      url: studio,
      cwd: root
    }
  ]
});
