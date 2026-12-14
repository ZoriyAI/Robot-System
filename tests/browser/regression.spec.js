import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { site as defaultSite, studio } from "./playwright.config.js";

const site = defaultSite + "/ru/";

function pageSize(page) {
  return page.evaluate(() => [document.documentElement.clientWidth, document.documentElement.scrollWidth]);
}

for (const width of [320, 390, 768, 1440]) {
  test(`presentation fits a ${width}px viewport`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto(site);
    await expect(page.locator(".boot-nav")).toBeVisible();
    expect(await pageSize(page)).toEqual([width, width]);
  });
  test(`English showcase fits a ${width}px viewport`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto(defaultSite);
    await expect(page.getByRole("heading", { level: 1, name: "Robot-System", exact: true })).toBeVisible();
    expect(await pageSize(page)).toEqual([width, width]);
    expect(await page.locator(".bar nav").evaluate(nav => nav.scrollWidth <= nav.clientWidth)).toBe(true);
  });
}

const modelServerLab = JSON.parse(readFileSync(new URL("../../docs/MODEL-SERVER-RESULTS.json", import.meta.url), "utf8"));
const releaseHistory = JSON.parse(readFileSync(new URL("../../docs/RELEASE-PERFORMANCE.json", import.meta.url), "utf8"));

for (const [lang, base, width] of [["en", defaultSite, 1440], ["ru", site, 390]]) {
  test(`Model Server showcase charts and prototype work in ${lang}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto(base + "#model-server");
    const section = page.locator("#model-server");
    await expect(section.getByRole("heading", { level: 2 })).toBeVisible();
    expect(await pageSize(page)).toEqual([width, width]);
    const chartInput = modelServerLab.comparison;
    const plots = section.locator(":scope > .model-server-plots").getByRole("figure");
    await expect(plots).toHaveCount(2);
    const format = new Intl.NumberFormat(lang, { maximumFractionDigits: 1 });
    for (const [metric, size, index] of [
      ["prompt_tokens", chartInput.prompt_tokens, 0],
      ["generation_tokens", chartInput.generation_tokens, 1],
    ]) {
      for (const model of chartInput.models) {
        const row = plots.nth(index).getByRole("listitem").filter({ hasText: model.name });
        await expect(row).toContainText(format.format(model.bench.find(
          trial => trial.threads === chartInput.chart_threads && trial[metric] === size
        ).avg_tok_s));
      }
    }
    const speed = section.locator(".model-server-speed");
    await expect(speed).toBeVisible();
    const speedFormat = new Intl.NumberFormat(lang, { maximumFractionDigits: 2 });
    const rates = modelServerLab.beta_5.repeated_json.summary;
    await expect(speed.getByRole("listitem").nth(0)).toContainText(speedFormat.format(rates.standard.managed_generation_tps_median));
    await expect(speed.getByRole("listitem").nth(1)).toContainText(speedFormat.format(rates.ngram.managed_generation_tps_median));
    const agent = section.locator("#agent-comparison");
    await expect(agent).toContainText("10/10");
    await expect(agent).toContainText("2/10");
    await expect(agent).toContainText(/55[.,]6/);
    await expect(agent.locator("video")).toHaveAttribute("preload", "none");
    await expect(agent.locator("video")).toHaveAttribute("controls", "");
    await expect(agent.locator("source")).toHaveAttribute("src", new RegExp(`agent-journal-replay\\.${lang}\\.mp4$`));
    await expect(agent.locator('a[href$=".gif"]')).toHaveAttribute("href", new RegExp(`agent-journal-replay\\.${lang}\\.gif$`));
    await expect(section.locator('a[href="#model-server-panel"]')).toBeVisible();
    await expect(section.locator(`#model-server-panel a[href$="model-server-panel.${lang}.gif"]`)).toBeVisible();
    await expect(section.locator('a[href*="model-server-speed-preview."]')).toBeVisible();
    await expect(section.getByRole("link", { name: lang === "en" ? "Watch the model import GIF" : "Смотреть добавление модели в GIF" }))
      .toHaveAttribute("href", new RegExp("model-server-import-preview\\." + lang + "\\.gif$"));
    const importPanel = section.locator("#model-server-dashboard");
    await importPanel.scrollIntoViewIfNeeded();
    const photoWidth = width < 600 ? 358 : 1200;
    const photoFile = width < 600 ? `model-server-import-phone.${lang}.png` : "model-server-import.png";
    await expect.poll(() => importPanel.evaluate(img => [img.naturalWidth, new URL(img.currentSrc).pathname.split("/").at(-1)]))
      .toEqual([photoWidth, photoFile]);
    const prototype = section.getByRole("link", { name: lang === "en" ? "Open the installer prototype" : "Открыть макет установки" });
    await prototype.click();
    await expect(page.locator("html")).toHaveAttribute("lang", lang);
    expect(await pageSize(page)).toEqual([width, width]);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(lang === "en" ? "Model Server" : "Сервер моделей");
    await page.getByRole("button", { name: lang === "en" ? "Continue" : "Продолжить", exact: true }).click();
    await expect(page.locator("#machine")).toBeVisible();
    await expect(page.locator("#machine")).toContainText(lang === "en" ? "32 GiB" : "32 ГиБ");
    await page.locator('#machine input[name="ram"][value="32"]').check();
    await page.locator("#next").click();
    await expect(page.locator("#next")).toBeDisabled();
    await page.locator('[data-model="coder30"] button').click();
    await page.locator("#next").click();
    await page.locator("#run").click();
    await expect(page.locator("#next")).toBeEnabled();
    await page.locator("#next").click();
    const example = page.locator("#connection-config");
    const v1 = JSON.parse(await example.textContent());
    expect(v1.model).toBe("robot-cpu/coder30");
    expect(v1.provider["robot-cpu"].options.baseURL).toBe("http://127.0.0.1:18080/v1");
    await page.locator("#client-output").selectOption("4096");
    await expect(example).toContainText('"output": 4096');
    await page.locator("#client-version").selectOption("v2");
    const v2 = JSON.parse(await example.textContent());
    expect(v2.model).toBe(v1.model);
    expect(v2.providers["robot-cpu"].settings.baseURL).toBe(v1.provider["robot-cpu"].options.baseURL);
  });
}

for (const [lang, url, width] of [["en", defaultSite, 1440], ["ru", site, 320]]) {
  test("the measured charts and cluster stages work in " + lang, async ({ page }) => {
    await page.setViewportSize({ width, height: 840 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto(url + "#model-thread-comparison");
    const comparison = page.locator("#model-thread-comparison");
    await comparison.locator(":scope > summary").click();
    const graph = comparison.locator("canvas");
    await expect(graph).toBeVisible();
    await expect.poll(() => graph.evaluate(canvas => {
      const pixels = canvas.getContext("2d").getImageData(0, 0, canvas.width, canvas.height).data;
      for (let i = 0; i < pixels.length; i += 4) {
        if (pixels[i] === 120 && pixels[i + 1] === 225 && pixels[i + 2] === 210 && pixels[i + 3] === 255) return true;
      }
      return false;
    })).toBe(true);
    const filter = comparison.getByRole("combobox");
    await filter.selectOption("generation_tokens");
    await expect(graph).toHaveAttribute("aria-label", lang === "en" ? "Text generation · 8 tokens" : "Генерация ответа · 8 токенов");
    const numbers = comparison.locator("#model-comparison-source");
    await numbers.locator("summary").press("Enter");
    await expect(numbers).toContainText(lang === "en" ? "unmeasured" : "не измеряли");
    await expect(numbers.locator("dd")).toHaveCount(modelServerLab.comparison.models.length * 2);

    const task = page.locator("#cpu-tool-task");
    const longest = task.getByRole("button", { name: lang === "en" ? "Largest request" : "Самый длинный запрос" });
    await longest.press("Enter");
    await expect(longest).toHaveAttribute("aria-pressed", "true");
    await expect(task.locator("#cpu-tool-time")).toBeHidden();
    await expect(task.locator("#cpu-tool-input .bench-row")).toHaveCount(3);

    const cluster = page.locator("#model-cluster");
    const overload = cluster.getByRole("button", { name: lang === "en" ? "Busy node or refusal" : "Очередь и отказ" });
    await overload.press("Enter");
    await expect(overload).toHaveAttribute("aria-pressed", "true");
    const advice = cluster.locator("#cluster-stage-overload");
    await expect(advice).toBeVisible();
    await expect(advice).toContainText("429");
    expect(await advice.evaluate(node => node.getAnimations().length)).toBe(0);
    expect(await pageSize(page)).toEqual([width, width]);
  });
}

test("measured CPU comparisons have a numeric fallback without JavaScript", async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 390, height: 844 } });
  try {
    const page = await context.newPage();
    await page.goto(defaultSite + "#model-thread-comparison");
    const comparison = page.locator("#model-thread-comparison");
    await comparison.locator(":scope > summary").click();
    await comparison.locator("#model-comparison-source summary").click();
    await expect(comparison.getByText("Qwen3-4B Q4_K_M").first()).toBeVisible();
    await expect(comparison.locator("canvas")).toBeHidden();
  } finally {
    await context.close();
  }
});

const demonstrations = JSON.parse(readFileSync(new URL("../../presentation/demonstrations.json", import.meta.url), "utf8"));

for (const [lang, base] of [["en", defaultSite], ["ru", site]]) {
  test("every GIF opens in " + lang + " and the cluster plays on a phone", async ({ page, request }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto(base);
    await page.locator('.hero-links a[href="#cluster-flow"]').click();
    await expect(page).toHaveURL(/#cluster-flow$/);
    const player = page.locator("#cluster-play");
    const diagram = page.locator("#cluster-flow-preview");
    await expect(diagram).toHaveAttribute("src", /\.png$/);
    await player.click();
    await expect(player).toHaveAttribute("aria-pressed", "true");
    await expect(diagram).toHaveAttribute("src", new RegExp("cluster-flow\\." + lang + "\\.gif$"));
    await expect.poll(() => diagram.evaluate(image => image.complete && image.naturalWidth > 0)).toBe(true);
    await player.click();
    await expect(player).toHaveAttribute("aria-pressed", "false");
    await expect(diagram).toHaveAttribute("src", /\.png$/);
    const gallery = page.locator("#demo-gifs");
    await expect(gallery.locator("li")).toHaveCount(demonstrations.length);
    for (const { id, [lang]: name } of demonstrations) {
      const link = gallery.getByRole("link", { name, exact: true });
      const url = await link.evaluate(anchor => anchor.href);
      expect(new URL(url).pathname.split("/").at(-1)).toBe(id + "." + lang + ".gif");
      const response = await request.get(url);
      expect(response.ok()).toBeTruthy();
      expect(response.headers()["content-type"]).toContain("image/gif");
      expect((await response.body()).subarray(0, 6).toString()).toMatch(/^GIF8[79]a$/);
    }
    expect(await pageSize(page)).toEqual([390, 390]);
  });
}

test("the showcase switches between real screens and respects reduced motion", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.goto(defaultSite);
  const switcher = page.locator("#capture-switch");
  const clusterButton = switcher.getByRole("button", { name: "Cluster", exact: true });
  const modelButton = switcher.getByRole("button", { name: "Model Server", exact: true });
  const stage = page.locator("#capture-stage");
  const cluster = page.locator("#preview-cluster");
  const robot = page.locator("#preview-robot-x");
  const models = page.locator("#preview-models");
  await expect(switcher).toBeVisible();
  await expect(cluster).toBeVisible();
  await expect(clusterButton).toHaveAttribute("aria-pressed", "true");
  await expect(robot).toBeHidden();
  const before = (await stage.boundingBox()).height;
  const animated = await modelButton.evaluate(button => {
    button.click();
    return document.querySelector("#preview-models").getAnimations().some(animation =>
      animation.effect.getKeyframes().some(frame => frame.clipPath?.includes("inset")));
  });
  expect(animated).toBe(true);
  await expect(modelButton).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator("#hero-capture-caption")).toContainText("three GGUF parts");
  await modelButton.focus();
  await page.keyboard.press("ArrowLeft");
  await page.keyboard.press("ArrowRight");
  await expect(modelButton).toBeFocused();
  await expect(robot).toBeHidden();
  await expect(models).toBeVisible();
  expect((await stage.boundingBox()).height).toBe(before);

  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(page.locator(".motion-toggle")).toBeDisabled();
  await page.keyboard.press("ArrowLeft");
  await expect(robot).toBeVisible();
  await expect(models).toBeHidden();
  expect(await stage.evaluate(node => node.getAnimations({ subtree: true }).length)).toBe(0);
  expect(errors).toEqual([]);
});

test("the English phone view loads the portrait shot and keeps the replay above the charts", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto(defaultSite + "/");
  await page.locator('#use-cases a[href="#model-server"]').click();
  await expect(page).toHaveURL(defaultSite + "/#model-server");
  await expect(page.getByRole("link", { name: "Watch the model import GIF" })).toBeInViewport();
  const importPanel = page.locator("#model-server-dashboard");
  await importPanel.scrollIntoViewIfNeeded();
  await expect.poll(() => importPanel.evaluate(img => [img.naturalWidth, img.currentSrc.endsWith("model-server-import-phone.en.png")]))
    .toEqual([358, true]);
  expect(await pageSize(page)).toEqual([390, 390]);
});

test("English is the default and the language switch opens the Russian showcase", async ({ page }) => {
  await page.goto(defaultSite);
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await expect(page.locator('meta[property="og:locale"]')).toHaveAttribute("content", "en_US");
  await expect(page.getByRole("link", { name: "English documentation" }))
    .toHaveAttribute("href", "https://github.com/ZoriyAI/Robot-System/blob/main/docs/README.md");
  await expect(page.getByRole("link", { name: "Документация на русском" }))
    .toHaveAttribute("href", "https://github.com/ZoriyAI/Robot-System/blob/main/docs/README.ru.md");
  const workflow = page.locator("#workflow");
  await expect(workflow.getByRole("heading", { name: "Keep a robot's task result across a restart" })).toBeVisible();
  await expect(workflow.getByRole("link", { name: "Watch the workflow GIF" }))
    .toHaveAttribute("href", "mcp-workflow-preview.en.gif");
  await expect(workflow.getByRole("link", { name: "View the JSON receipt" }))
    .toHaveAttribute("href", "https://github.com/ZoriyAI/Robot-System/blob/main/docs/WORKFLOW-RESULTS.json");
  await page.getByRole("button", { name: "Recovery SAFE" }).click();
  await expect(page.locator("#scene-announcement")).toContainText("Screen 6 of 7");
  await page.getByRole("button", { name: "Disable animation" }).click();
  await expect(page.getByRole("button", { name: "Enable animation" })).toBeEnabled();
  await page.getByRole("link", { name: "Русская версия", exact: true }).click();
  await expect(page).toHaveURL(site);
  await expect(page.locator("html")).toHaveAttribute("lang", "ru");
  await expect(page.locator("#workflow").getByRole("link", { name: "Открыть квитанцию JSON" }))
    .toHaveAttribute("href", "https://github.com/ZoriyAI/Robot-System/blob/main/docs/WORKFLOW-RESULTS.json");
  await page.getByRole("link", { name: "English site" }).click();
  await expect(page).toHaveURL(defaultSite + "/");
});

test("all scenes, keyboard, RAM presets, cost and reduced motion", async ({ page }) => {
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(site);
  const steps = page.locator(".step");
  await expect(steps).toHaveCount(7);
  for (const step of await steps.all()) {
    await step.click();
    await expect(page.locator("#" + await step.getAttribute("aria-controls"))).toBeVisible();
    await expect(page.locator(".scene:visible")).toHaveCount(1);
  }
  await steps.last().press("ArrowRight");
  await expect(steps.first()).toBeFocused();
  await expect(page.locator("#scene-uefi")).toBeVisible();
  for (const ram of [20, 30, 50]) {
    await page.locator(`[data-ram="${ram}"]`).click();
    await expect(page.locator("#training-command")).toContainText(`--ram-gib ${ram}`);
  }
  await page.locator("#gpu-minutes").fill("10");
  await expect(page.locator("#gpu-cost")).toHaveText("$0.1341");
  await page.locator("#cpu-minutes").fill("");
  await expect(page.locator("#cpu-cost")).toHaveText("—");
  await page.getByRole("button", { name: "Без анимации" }).click();
  await expect(page.getByRole("button", { name: "Включить анимацию" })).toBeEnabled();
  await page.getByRole("button", { name: "Включить анимацию" }).click();
  await expect(page.getByRole("button", { name: "Без анимации" })).toBeEnabled();
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(page.locator(".motion-toggle")).toBeDisabled();
  await steps.nth(1).click();
  expect(await page.locator("#scene-devices").evaluate(panel => panel.getAnimations({ subtree: true }).length)).toBe(0);
  expect(errors).toEqual([]);
});

test("training snippet is focusable and labelled", async ({ page }) => {
  await page.goto(site);
  const command = page.locator("#training-command");
  await expect(command).toHaveAttribute("tabindex", "0", { timeout: 500 });
  await command.focus();
  await expect(command).toBeFocused();
  await expect(command).toHaveAccessibleName(/Команда/);
});

test("presentation links release downloads, Studio, ISO and agent documentation", async ({ page }) => {
  await page.goto(site);
  for (const [name, file, language] of [["Документация на русском", "README.ru.md", "ru"],
                                        ["English documentation", "README.md", "en"]]) {
    const link = page.getByRole("link", { name, exact: true });
    await expect(link).toHaveAttribute("href", `https://github.com/ZoriyAI/Robot-System/blob/main/docs/${file}`);
    await expect(link).toHaveAttribute("hreflang", language);
  }
  const releaseAssets = `https://github.com/ZoriyAI/Robot-System/releases/download/${releaseHistory.releases.at(-1).tag}/`;
  await expect(page.getByRole("link", { name: "Скачать Studio для Linux" }))
    .toHaveAttribute("href", releaseAssets + "Viewfinder-Studio-linux-x86_64.zip");
  await expect(page.locator('a[href$="/Robot-X-x86_64.iso"]'))
    .toHaveAttribute("href", releaseAssets + "Robot-X-x86_64.iso");
  const studioSection = page.locator("#studio");
  for (const [label, file] of [["Studio", "STUDIO"], ["Robot X ISO", "ISO"],
                              ["Skills и MCP", "ROBOT-AGENTS"], ["Дорожная карта", "PUBLIC-ROADMAP"]]) {
    await expect(studioSection.getByRole("link", { name: label, exact: true }))
      .toHaveAttribute("href", `https://github.com/ZoriyAI/Robot-System/blob/main/docs/${file}.md`);
  }
  const screenshot = studioSection.getByRole("img");
  await screenshot.scrollIntoViewIfNeeded();
  await expect.poll(() => screenshot.evaluate(image => image.naturalWidth)).toBe(1152);
});

for (const [title, origin] of [["presentation", site], ["Studio", studio]]) {
  test(`${title} serves its favicon`, async ({ page, request }) => {
    await page.goto(origin);
    const icon = await page.locator('link[rel="icon"]').first().getAttribute("href", { timeout: 300 });
    expect((await request.get(new URL(icon, origin).href)).ok()).toBe(true);
  });
}

for (const kind of ["robot-workspace", "ubuntu", "training", "simulation", "robot-iso", "robot-import", "robot-install", "robot-grow", "robot-checklist"]) {
  test(`Studio cancels a running ${kind} job`, async ({ page }) => {
    let status = "running";
    await page.route("**/api/preflight", route => route.fulfill({ json: { ready: true, problems: [] } }));
    const job = () => ({ id: "test", kind, status, guest_ready: false, output: "Starting" });
    await page.route("**/api/status", route => route.fulfill({ json: { sessions: [], job: job() } }));
    await page.route("**/api/jobs/cancel", async route => {
      expect(route.request().postDataJSON()).toEqual({ id: "test" });
      expect(route.request().headers()["x-studio-token"]).toBeTruthy();
      status = "cancelling";
      await route.fulfill({ json: job() });
    });
    await page.goto(studio + "/#workspace");
    await expect(page.locator("#cancel-job")).toBeEnabled();
    await page.locator("#cancel-job").click();
    await expect(page.locator("#job-status")).toHaveText("Stopping");
    await expect(page.locator("#new-guest")).toBeDisabled();
    status = "cancelled";
    await expect(page.locator("#job-status")).toHaveText("Cancelled");
    await expect(page.locator("#new-guest")).toBeEnabled();
  });
}

test("Studio labels a training ETA range and hides it during evaluation", async ({ page }) => {
  const progress = {phase:"optimizing", optimizer_steps:7, total_steps:22,
                    optimizer_elapsed_ms:13000, input_tokens:2300};
  await page.route("**/api/status", route => route.fulfill({ json: {
    sessions: [], job: { id:"training", kind:"training", status:"running", output:"", progress },
  } }));
  await page.setViewportSize({width:390,height:844});
  await page.goto(studio + "/#setup");
  const status = page.locator("#job-progress");
  await expect(status).toContainText("Collecting step timings");
  progress.optimizer_estimate = {earliest_seconds:12,latest_seconds:21,sample_count:2,refresh_seconds:20};
  await expect(status).toContainText("Estimated training time left 12 s–21 s");
  await page.getByRole("button", {name:"RU", exact:true}).click();
  await expect(status).toContainText("Примерно осталось 12 с–21 с");
  delete progress.optimizer_estimate;
  progress.optimizer_estimate_stale = true;
  await expect(status).toContainText("Ожидаем свежих замеров");
  progress.phase = "evaluation";
  await expect(status).toContainText("Проверяем ответы на отложенных примерах");
  await expect(status).not.toContainText("замеров");
  expect(await pageSize(page)).toEqual([390,390]);
});

test("Studio explains a failed simulator task and shows the isolated replay command", async ({ page }) => {
  await page.route("**/api/status", route => route.fulfill({ json: {
    sessions: [], job: { id:"fixture", kind:"simulation", status:"running", output:"",
                        interactive_simulation:true, simulation_ready:true },
  } }));
  await page.route("**/api/skills", route => route.fulfill({json:{skills:[]}}));
  await page.route("**/api/tasks", route => route.fulfill({json:{tasks:[{
    id:"failed-demo", status:"failed", command:{operation:"drive.move"},
    response:{error:"emergency_stop_active"},
  }]}}));
  await page.setViewportSize({width:390,height:844});
  await page.goto(studio + "/#skills");
  const task = page.locator("#skill-tasks li");
  await expect(task).toContainText("The emergency stop is engaged. The drive stayed in place.");
  await task.locator("summary").click();
  await expect(task).toContainText("python3 -B vm_smoke.py --rejections-output robot-rejections.json");
  await page.getByRole("button", {name:"RU", exact:true}).click();
  await expect(task).toContainText("Привод остался на прежнем месте.");
  await expect(task.locator("details")).toHaveAttribute("open", "");
});

test("Studio explains missing KVM and leaves disk build available", async ({ page }) => {
  await page.route("**/api/preflight", route => {
    const kind = route.request().postDataJSON().kind;
    const report = kind === "robot-workspace"
      ? { ready: false, problems: [{ code: "kvm", message: "Нет доступа к /dev/kvm." }] }
      : { ready: true, problems: [] };
    return route.fulfill({ json: report });
  });
  await page.goto(studio + "/#workspace");
  await expect(page.locator("#prereq-guest")).toContainText("/dev/kvm");
  await expect(page.locator("#new-guest")).toBeDisabled();
  await page.locator('nav a[href="#setup"]').click();
  await expect(page.getByRole("button", { name: "Prepare disks" })).toBeEnabled();
});

test("Studio shows a localized KVM condition and saves only host diagnostics", async ({ page }) => {
  let status = "permission_denied";
  await page.route("**/api/setup", async route => {
    const response = await route.fetch();
    const setup = await response.json();
    setup.diagnostics.kvm = status === "available";
    setup.diagnostics.kvm_status = status;
    await route.fulfill({ json: setup });
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(studio + "/#tools");
  await expect(page.locator("#host-kvm")).toContainText("has no access to /dev/kvm");
  await page.getByRole("button", { name: "RU", exact: true }).click();
  await expect(page.locator("#host-kvm")).toContainText("нет доступа к /dev/kvm");
  const download = page.waitForEvent("download");
  await page.locator("#download-host").click();
  const file = await download;
  expect(file.suggestedFilename()).toBe("robot-system-host-report.json");
  const report = JSON.parse(readFileSync(await file.path(), "utf8"));
  expect(report.kvm_status).toBe("permission_denied");
  expect(report).not.toHaveProperty("token");
  expect(report).not.toHaveProperty("panel");
  status = "available";
  await page.locator("#check-host").click();
  await expect(page.locator("#host-kvm")).toContainText("KVM отвечает");
  expect(await pageSize(page)).toEqual([390, 390]);
});

test("Studio submits a simulator job with a journal checkpoint", async ({ page }) => {
  await page.route("**/api/preflight", route => route.fulfill({ json: { ready: true, problems: [] } }));
  await page.route("**/api/jobs", route => route.fulfill({ json: {
    id: "integrated", kind: "simulation", status: "running", output: "",
  } }));
  await page.goto(studio + "/#tools");
  await page.getByLabel("Use the running local Huihui model").check();
  await page.getByLabel("Call a skill through MCP and recover the result in Robot X").check();
  const request = page.waitForRequest("**/api/jobs");
  await page.getByRole("button", { name: "Run the check", exact: true }).click();
  expect((await request).postDataJSON()).toEqual({ kind: "simulation", model: true, integrated: true });
});

test("Studio lets the user start the simulator using TCG", async ({ page }) => {
  await page.route("**/api/preflight", route => route.fulfill({ json: { ready: true, problems: [] } }));
  await page.route("**/api/jobs", route => route.fulfill({ json: {
    id: "tcg-check", kind: "simulation", status: "running", output: "",
    simulation_startup: { accelerator: "tcg", stage: "guest_ready_pending", serial_tail_markers: ["kernel"] },
  } }));
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(studio + "/#tools");
  const selector = page.locator('#sim-form select[name="accelerator"]');
  await selector.selectOption("tcg");
  await expect(page.locator("#sim-acceleration-help")).toContainText("works without KVM");
  const request = page.waitForRequest("**/api/jobs");
  await page.getByRole("button", { name: "Run the check", exact: true }).click();
  expect((await request).postDataJSON()).toEqual({ kind: "simulation", model: false, integrated: false, accelerator: "tcg" });
});

test("Studio reports a failed check after Ubuntu reached readiness", async ({ page }) => {
  const result = { accelerator: "kvm", stage: "ready", outcome: "failed", verification_phase: "check_contract",
    failure: "protocol_or_io_error", ready_seconds: 12.27, serial_tail_markers: ["kernel"] };
  const job = { id: "late-check", kind: "simulation", status: "error", output: "", simulation_startup: result };
  await page.route("**/api/preflight", route => route.fulfill({ json: { ready: true, problems: [] } }));
  await page.route("**/api/jobs", route => route.fulfill({ json: job }));
  await page.route("**/api/jobs/late-check", route => route.fulfill({ json: job }));
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(studio + "/#tools");
  await page.getByRole("button", { name: "Run the check", exact: true }).click();
  await expect(page.locator("#job-progress")).toContainText("Ubuntu started. A later check failed.");
  await expect(page.locator("#startup-report")).toHaveAttribute("href", "/api/startup/late-check");
  await page.locator('[data-language="ru"]').click();
  await expect(page.locator("#job-progress")).toContainText("Ubuntu загрузилась. Ошибка произошла");
  expect(await pageSize(page)).toEqual([390, 390]);
});

test("copy uses the selected preset and command remains readable without JavaScript", async ({ page, context, browser }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"], { origin: defaultSite });
  await page.goto(site);
  await page.locator('[data-ram="50"]').click();
  await page.getByRole("button", { name: "Скопировать команду обучения" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Команда скопирована." })).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain("--ram-gib 50");
  const noScript = await browser.newContext({ javaScriptEnabled: false });
  try {
    const fallback = await noScript.newPage();
    await fallback.goto(site);
    await expect(fallback.locator("#training-command")).toContainText("--ram-gib 30");
    await expect(fallback.locator('[data-copy="training-command"]')).toBeHidden();
  } finally {
    await noScript.close();
  }
});

test("Studio applies a RAM preset and checks only the affected operation", async ({ page }) => {
  const requests = [];
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route("**/api/setup", async route => {
    const response = await route.fetch();
    await route.fulfill({ json: { ...(await response.json()), panel: "setup" } });
  });
  await page.route("**/api/preflight", route => {
    requests.push(route.request().postDataJSON());
    return route.fulfill({ json: { ready: true, problems: [] } });
  });
  await page.goto(studio + "/#setup");
  await expect.poll(() => requests.length).toBe(9);
  await expect(page.locator("#prereq-training")).toHaveText("Ready to launch.");
  expect(await pageSize(page)).toEqual([390, 390]);
  requests.length = 0;
  const training = page.locator("#training-form");
  await training.getByRole("button", { name: "30 GiB" }).click();
  await expect(training.locator('[name="ram"]')).toHaveValue("30");
  await expect(training.getByRole("button", { name: "30 GiB" })).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator("#prereq-training")).toHaveText("Ready to launch.");
  expect(requests.map(({ kind, ram }) => [kind, ram])).toEqual([["training", 30]]);
  requests.length = 0;
  await training.locator('[name="ram"]').fill("37");
  await expect(training.getByRole("button", { pressed: true })).toHaveCount(0);
  await expect(page.locator("#prereq-training")).toHaveText("Ready to launch.");
  expect(requests.map(({ kind, ram }) => [kind, ram])).toEqual([["training", 37]]);
  requests.length = 0;
  await page.locator("#training-package > summary").click();
  await expect(page.locator("#prereq-training-package")).toHaveText("Ready to launch.");
  expect(requests.map(({ kind }) => kind)).toEqual(["training-package"]);
});

test("Studio starts checkpointed training on the first tap after editing the interval", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route("**/api/preflight", route => route.fulfill({ json: { ready: true, problems: [] } }));
  await page.route("**/api/jobs", route => route.fulfill({ json: {
    id: "training", kind: "training", status: "running", output: "",
  } }));
  await page.goto(studio + "/#setup");
  const form = page.locator("#training-form");
  await form.locator('[name="payload"]').fill("/var/tmp/lora-cpu.iso");
  await form.locator('[name="run"]').check();
  await form.locator('[name="checkpoint_every"]').fill("4");
  const launch = form.getByRole("button", { name: "Prepare training VM" });
  await expect(launch).toBeEnabled();
  const [request] = await Promise.all([page.waitForRequest("**/api/jobs"), launch.click()]);
  expect(request.postDataJSON()).toMatchObject({ kind: "training", run: true, checkpoint_every: 4 });
});

test("Studio renders guest checklist progress without calculating from displayed rows", async ({ page }) => {
  await page.route("**/api/status", route => route.fulfill({ json: { sessions: [], job: {
    id: "reading", kind: "robot-workspace", status: "running", guest_ready: true, output: "",
    snapshot: ["journal 9/1024 ready", "[x] #2 Inspect virtual camera", "[ ] #5 Review map", "checklist-progress 2/3"],
  } } }));
  await page.goto(studio + "/#workspace");
  await expect(page.getByLabel("Checklist progress")).toHaveAttribute("max", "3");
  await expect(page.getByLabel("Checklist progress")).toHaveAttribute("value", "2");
  await expect(page.locator("#checklist-count")).toHaveText("2 of 3");
  const pending = page.getByRole("checkbox", { name: "Show only unfinished tasks" });
  await pending.check();
  await expect(page.locator("#checklist li:visible")).toHaveCount(1);
  await expect(page.locator("#checklist li:visible")).toContainText("#5 Review map");
  await expect(page.locator("#checklist-count")).toHaveText("2 of 3");
  await pending.uncheck();
  await expect(page.locator("#checklist li:visible")).toHaveCount(2);
});

test("both showcases explain the measured Studio changes and render the live hero screenshot", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 900 });
  for (const [url, title, guide] of [
    [defaultSite, "Pick up where your checklist left off", "STUDIO.en.md"],
    [site, "Следующая сессия начинается с вашего прогресса", "STUDIO.md"],
  ]) {
    await page.goto(url + (url.endsWith("/") ? "" : "/") + "#studio-update");
    const update = page.locator("#studio-update");
    await expect(update.getByRole("heading", { name: title })).toBeVisible();
    await expect(update.locator("dd")).toHaveText(["7 → 1", "1 / 4"]);
    await expect(update.getByRole("link")).toHaveAttribute("href", `https://github.com/ZoriyAI/Robot-System/blob/main/docs/${guide}`);
    const image = page.locator("#hero-studio-preview");
    await page.locator('#capture-switch button[aria-controls="preview-robot-x"]').click();
    await expect(image).toBeVisible();
    await expect.poll(() => image.evaluate(element => element.naturalWidth)).toBe(1152);
    const pending = page.locator("#robot-x-pending");
    await expect(pending).toContainText("checklist pending");
    await expect(pending.locator('a[href$="ROBOT-X-PENDING-RESULTS.json"]')).toBeVisible();
    await pending.locator("img").scrollIntoViewIfNeeded();
    await expect.poll(() => pending.locator("img").evaluate(element => element.naturalWidth)).toBe(390);
    expect(await pageSize(page)).toEqual([390, 390]);
  }
});

test("a late Studio status response cannot replace a newly launched guest", async ({ page }) => {
  let releaseOldStatus;
  const oldStatus = new Promise(resolve => { releaseOldStatus = resolve; });
  let served = 0;
  const job = { id: "new", kind: "robot-workspace", status: "running", guest_ready: false, output: "" };
  await page.route("**/api/preflight", route => route.fulfill({ json: { ready: true, problems: [] } }));
  await page.route("**/api/jobs", route => route.fulfill({ json: job }));
  await page.route("**/api/status", async route => {
    if (++served === 1) {
      await oldStatus;
      await route.fulfill({ json: { sessions: [], job: null } });
    } else {
      await route.fulfill({ json: { sessions: [], job } });
    }
  });
  await page.goto(studio + "/#workspace");
  await page.locator("#new-guest").click();
  await expect(page.locator("#job-status")).toHaveText("Running");
  const stale = page.waitForResponse(response => response.url().endsWith("/api/status"));
  releaseOldStatus();
  await stale;
  await expect(page.locator("#cancel-job")).toBeVisible();
  await expect(page.locator("#new-guest")).toBeDisabled();
});

test("Studio switches language in place and retains a draft and the running Robot X view", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route("**/api/status", route => route.fulfill({ json: { sessions: [], job: {
    id: "running-guest", kind: "robot-workspace", status: "running", guest_ready: true, output: "",
    snapshot: ["journal 9/1024 ready", "checklist-progress 2/3", "[ ] #3 Next action"],
  } } }));
  await page.goto(studio + "/#workspace");
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  const note = page.locator("#note-form input");
  await expect(page.locator("#checklist-count")).toHaveText("2 of 3");
  await note.fill("Keep the draft");
  await page.getByRole("button", { name: "RU", exact: true }).click();
  await expect(page.locator("html")).toHaveAttribute("lang", "ru");
  await expect(page.locator("#run-title")).toHaveText("Сессия Robot X");
  await expect(page.locator("#checklist-count")).toHaveText("2 из 3");
  await expect(note).toHaveValue("Keep the draft");
  await expect(page).toHaveURL(/#workspace$/);
  expect(await pageSize(page)).toEqual([390, 390]);
  const missing = await page.evaluate(() => {
    const bound = [...document.querySelectorAll("[data-copy], [data-copy-label], [data-copy-placeholder]")]
      .flatMap(node => [node.dataset.copy, node.dataset.copyLabel, node.dataset.copyPlaceholder]).filter(Boolean);
    return [...new Set([...Object.keys(studioCopy), ...bound])]
      .filter(key => studioCopy[key]?.length !== 2 || studioCopy[key].some(text => !text));
  });
  expect(missing).toEqual([]);
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("lang", "ru");
});

test("Team status explains a waiting task and distinguishes an unreachable queue from an empty one", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const id = "12345678-0000-4000-8000-000000000001";
  const blocker = "87654321-0000-4000-8000-000000000010";
  const inspected_at = "2026-12-14T09:10:41.000Z";
  let observed_at = "2026-12-14T09:08:18.000Z";
  const item = { id: id.slice(0, 8), title: "Check release evidence", role: "queue", block_type: "dependency" };
  let offline = false;
  await page.route("**/api/service-node/status", route => route.fulfill({ json: { configured: true, node: null } }));
  await page.route("**/api/service-node/team-status", route => {
    const input = route.request().postDataJSON();
    if (offline) return route.fulfill({ status: 400, json: { error: "teamStatusUnavailable" } });
    if (input.task_id) {
      expect(input.task_id).toBe(id.slice(0, 8));
      return route.fulfill({ json: { observed_at: inspected_at, item: { ...item, id }, lease: { state: "unclaimed" },
        gate: { can_advance: false, reason: "dependency", missing_note_count: 0, dependency_count: 1,
          dependency_ids: [blocker] } } });
    }
    return route.fulfill({ json: { observed_at, ready: { total: 0, items: [] }, active: { total: 0, items: [] },
      blocked: { total: 10, items: [item], truncated: true }, wait_reason: "dependency_unmet",
      claim_counts: { active: 0, expired: 1, unclaimed: 2 } } });
  });
  await page.goto(studio + "/#setup");
  const panel = page.locator("#team-status-panel");
  await panel.locator(":scope > summary").click();
  await expect(panel.getByText("Showing 1 of 10")).toBeVisible();
  await panel.getByRole("button", { name: item.title }).click();
  await expect(panel.getByText(id)).toBeVisible();
  await expect(panel.getByText("Waiting for an earlier task (1).")).toBeVisible();
  await expect(panel.getByRole("button", { name: blocker })).toBeVisible();
  await page.getByRole("button", { name: "RU", exact: true }).click();
  await expect(panel.getByText("Ждёт предыдущие задачи (1).")).toBeVisible();
  const detail = panel.locator("#team-status-detail");
  await expect(detail.locator("time")).toHaveAttribute("datetime", inspected_at);
  observed_at = "2026-12-14T09:12:00.000Z";
  await panel.getByRole("button", { name: "Обновить состояние очереди" }).click();
  await expect(panel.locator("#team-status-overview time")).toHaveAttribute("datetime", observed_at);
  await expect(detail.locator("time")).toHaveAttribute("datetime", inspected_at);
  offline = true;
  await panel.getByRole("button", { name: "Обновить состояние очереди" }).click();
  await expect(panel.getByRole("status")).toContainText("Очередь не подтвердила состояние");
  await expect(panel.locator("#team-status-overview")).toBeHidden();
  expect(await pageSize(page)).toEqual([390, 390]);
});

test("both showcase languages publish the repair evidence and live simulator capture", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 850 });
  for (const [language, url, heading, changelog] of [
    ["en", defaultSite, "Changes and fixes", "CHANGELOG.md"],
    ["ru", site, "Что изменилось и что исправили", "docs/CHANGELOG.ru.md"],
  ]) {
    await page.goto(url);
    const update = page.locator("#latest-update");
    await expect(update.getByRole("heading", { name: heading })).toBeVisible();
    const capture = update.locator("#skills-run-preview");
    await capture.scrollIntoViewIfNeeded();
    await expect.poll(() => capture.evaluate(img => img.naturalWidth)).toBe(370);
    await expect(capture).toHaveAttribute("src", new RegExp("studio-skills\\." + language + "\\.webp$"));
    await expect(update.locator(".robot-x-response-measurements dd")).toHaveCount(2);
    await expect(update.locator('a[href$="ROBOT-X-RESPONSE.json"]')).toBeVisible();
    await expect(update.locator('a[href$="/blob/main/' + changelog + '"]')).toBeVisible();
    expect(await pageSize(page)).toEqual([390, 390]);
  }
});

test("Agent Node finds a Main model, starts one role and localizes the work receipt", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const paths = [];
  const profile = { binary: "/opt/opencode/bin/opencode", main_url: "http://127.0.0.1:41305/v1",
    team_url: "http://127.0.0.1:41306", model: "local-gguf", context: 8192 };
  const work = { role: "worker-one", task_id: "00000000-0000-4000-8000-000000000001", attempt_id: "a".repeat(24),
    status: "awaiting_review", elapsed_s: 12.4, result: { summary: "Hold this change until a task owner is assigned.",
      evidence: ["Team Memory SHA-256 verified"] } };
  let running = false;
  await page.route("**/api/agent-node", async route => {
    const data = route.request().postDataJSON();
    paths.push(data.action);
    const schedule = { active: running, pending: false, settings: running ? { interval: 300 } : null };
    if (data.action === "probe") return route.fulfill({ json: { version: "2.5.1", models: ["local-gguf"], memory: true } });
    if (data.action === "configure") {
      expect(data.model).toBe("local-gguf");
      expect(data.role).toBe("worker-one");
      expect(data.viewer_token).toBe("viewer-test-token");
      running = true;
      return route.fulfill({ json: { version: "2.5.1", models: ["local-gguf"], memory: true, profile,
        schedule: { ...schedule, active: true, settings: { interval: 300 } } } });
    }
    if (data.action === "pause") {
      return route.fulfill({ json: { schedule: { ...schedule, active: false } } });
    }
    return route.fulfill({ json: { profile: running ? profile : null, schedule, attempts: running ? [work] : [],
      capacity: running ? {state: "busy", model: profile.model, observed_at: "2026-12-14T08:19:00Z"} : null } });
  });
  await page.goto(studio + "/#setup");
  const panel = page.locator("#agent-node-panel");
  await panel.locator(":scope > summary").click();
  await expect(panel.getByRole("status")).toBeVisible();
  await panel.getByLabel("OpenCode 2 executable").fill(profile.binary);
  await panel.locator(":scope > summary").click();
  await panel.locator(":scope > summary").click();
  await expect(panel.getByLabel("OpenCode 2 executable")).toHaveValue(profile.binary);
  await panel.getByLabel("Main API address").fill(profile.main_url);
  await panel.getByLabel("Main client key").fill("main-test-key");
  await panel.getByLabel("Team MCP gateway address").fill(profile.team_url);
  await panel.getByLabel("Worker role token").fill("worker-test-token");
  await panel.getByLabel("Viewer role token for OpenCode").fill("viewer-test-token");
  const save = panel.getByRole("button", { name: "Save and start" });
  await expect(save).toBeDisabled();
  await panel.getByRole("button", { name: "Check connections and find models" }).click();
  await expect(panel.getByLabel("Model from Main")).toHaveValue("local-gguf");
  await save.click();
  await expect(panel.getByRole("status")).toContainText("local-gguf");
  await expect(panel.getByLabel("Viewer role token for OpenCode")).toHaveValue("");
  await page.getByRole("button", { name: "RU", exact: true }).click();
  await panel.getByRole("button", { name: "Обновить результаты" }).click();
  await expect(panel.locator("#agent-node-capacity")).toContainText("Все слоты local-gguf были заняты");
  await expect(panel.getByText(work.result.summary)).toBeVisible();
  await panel.getByText("ID задачи и подтверждения", { exact: false }).click();
  await expect(panel.getByText(work.task_id)).toBeVisible();
  await panel.getByRole("button", { name: "Приостановить опрос" }).click();
  await expect(panel.getByText(work.result.summary)).toBeVisible();
  expect(paths).toEqual(["status", "probe", "configure", "status", "pause"]);
  expect(await pageSize(page)).toEqual([390, 390]);
});

test("Agent Node and the paired productivity chart render in both showcase languages", async ({ page }) => {
  for (const [language, url, width, serial, parallel] of [
    ["en", defaultSite, 1280, "52.82 s", "30.52 s"], ["ru", site, 390, "52,82 с", "30,52 с"],
  ]) {
    await page.setViewportSize({ width, height: 880 });
    await page.goto(url + "#studio-agent-node");
    const scene = page.locator("#studio-agent-node");
    const capture = scene.getByRole("img");
    await capture.scrollIntoViewIfNeeded();
    await expect(capture).toHaveAttribute("src", new RegExp("studio-agent-node[.]" + language + "[.]png$"));
    await expect.poll(() => capture.evaluate(node => node.complete && node.naturalWidth > 0)).toBe(true);
    await expect(scene.locator('a[href$="AGENT-NODE-RESULTS.json"]')).toBeVisible();
    const chart = page.locator("#team-productivity");
    await expect(chart.locator("dd")).toHaveText([serial, parallel]);
    await expect(chart.locator('a[href$="TEAM-PRODUCTIVITY-RESULTS.json"]')).toBeVisible();
    expect(await pageSize(page)).toEqual([width, width]);
  }
});

test("Model Server guides setup and explains a context refusal on a phone", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const model = { id: "connection-check", name: "Connection check", bytes: 900000000, context: 8192 };
  const state = {
    active: null, job: null, catalog: [], models: [], disk_available: 8 * 1024 ** 3,
    memory: { MemTotal: 32 * 1024 ** 2, MemAvailable: 24 * 1024 ** 2 }, threads: 4,
  };
  const row = { model: model.id, recorded_at: "2026-12-12T05:00:00Z", outcome: "context_length_exceeded",
    input_tokens: 10012, context: 8192, status: 400, wall_ms: 28, queue_ms: 0 };
  await page.route("**/dashboard.*", route => {
    const filename = new URL(route.request().url()).pathname.split("/").at(-1);
    const types = { "dashboard.html": "text/html", "dashboard.css": "text/css", "dashboard.js": "text/javascript" };
    return route.fulfill({ contentType: types[filename],
      body: readFileSync(new URL("../../model_server/" + filename, import.meta.url), "utf8") });
  });
  await page.route("**/manage/**", route => {
    const endpoint = new URL(route.request().url()).pathname;
    const responses = {
      "/manage/status": state, "/manage/measurements": { capacity: 24, records: [] },
      "/manage/connect": { active: model, key: "fixture-client-key" },
      "/manage/traffic": { records: [row] },
    };
    return route.fulfill({ json: responses[endpoint] });
  });
  await page.goto(defaultSite + "/dashboard.html");
  await page.locator("#gate input").fill("fixture-dashboard-key");
  await page.getByRole("button", { name: "Open dashboard" }).click();
  const action = page.locator("#first-run-action");
  await expect(action).toHaveText("Choose a model source");
  await action.press("Enter");
  await expect(page.locator("#import-heading")).toBeFocused();

  state.job = { state: "running", phase: "inspect" };
  await expect(action).toHaveText("See operation");
  state.job = null;
  state.models = [model];
  await expect(action).toHaveText("Open model library");
  state.active = model;
  await expect(action).toHaveText("Set up OpenCode");
  await action.click();
  await expect(page.locator("#connect-heading")).toBeFocused();
  const network = page.locator("details").filter({ has: page.locator("#network-guide") });
  await expect(network).not.toHaveAttribute("open", "");
  await network.locator("summary").press("Enter");
  await expect(network).toContainText("through your SSH tunnel");
  await expect(network.getByRole("link")).toHaveAttribute("href", /MODEL-SERVER\.md#when-the-vm-needs-internet$/);
  await page.getByRole("button", { name: "Prepare connection" }).click();
  const config = page.locator("#config");
  await expect(config).toContainText("{env:ROBOT_MODEL_API_KEY}");
  await expect(config).not.toContainText("fixture-client-key");
  await expect(action).toHaveText("Inspect client requests");
  await action.click();
  await expect(page.locator("#traffic-heading")).toBeFocused();
  const requests = page.locator("#traffic-rows");
  await expect(requests).toContainText("Context too small");
  await expect(requests).toContainText("10,012 / 8,192 tokens");
  await page.getByRole("button", { name: "Русский" }).click();
  await expect(network.locator("summary")).toHaveText("Когда виртуалке нужен интернет");
  await expect(network.getByRole("link")).toHaveAttribute("href", /MODEL-SERVER\.ru\.md#когда-виртуалке-нужен-интернет$/);
  await expect(action).toHaveText("Посмотреть запросы клиентов");
  await expect(requests).toContainText("Запрос не помещается в контекст");
  expect(await pageSize(page)).toEqual([390, 390]);
});

test("both showcases show the cluster preview in the first screen at 320 pixels", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const url of [defaultSite + "/", site]) {
    await page.goto(url);
    const preview = page.locator("#hero-cluster-preview");
    await expect(preview).toBeInViewport({ ratio: .5 });
    await expect.poll(() => preview.evaluate(image => image.naturalWidth)).toBe(880);
    await expect(preview).toHaveAttribute("src", url === site ? /cluster-node32\.ru\.png$/ : /cluster-node32\.en\.png$/);
  }
});

test("both README quickstarts link to the current release assets", () => {
  const tag = releaseHistory.releases.at(-1).tag;
  const assetRoot = "https://github.com/ZoriyAI/Robot-System/releases/download/";
  for (const name of ["README.md", "README.ru.md"]) {
    const markdown = readFileSync(new URL("../../" + name, import.meta.url), "utf8");
    for (const asset of ["Viewfinder-Studio-linux-x86_64.zip", "Robot-X-x86_64.iso"]) {
      const urls = markdown.match(/https:\/\/github\.com\/ZoriyAI\/Robot-System\/releases\/download\/[^) ]+/g);
      const activeLinks = urls.filter(url => url.endsWith("/" + asset));
      expect(activeLinks.length).toBeGreaterThan(0);
      expect(new Set(activeLinks)).toEqual(new Set([assetRoot + tag + "/" + asset]));
    }
  }
});

test("Studio opens Main with a forwarding-only connection key", async ({ page }) => {
  await page.goto(studio + "/#setup");
  const opened = page.context().waitForEvent("page");
  await page.getByRole("button", { name: "Open cluster panel", exact: true }).click();
  const main = await opened;
  await main.getByRole("button", { name: "Add Node", exact: true }).click();
  await main.locator("#connection-help summary").click();
  const key = main.locator("#connection-key");
  await expect(key).toHaveText(/^command="\/bin\/false",restrict,port-forwarding,permitopen="127\.0\.0\.1:8788" ssh-ed25519 /);
  expect(new URL(main.url()).hash).toBe("");
});

test("the phone showcase keeps download, demo, and language access in the first screen", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 780 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto(site);
  const actions = page.locator(".hero-actions");
  const download = actions.getByRole("link", { name: "Скачать Studio для Linux" });
  const demo = actions.getByRole("link", { name: "Смотреть демо" });
  const language = page.getByRole("link", { name: "English site" });
  for (const target of [download, demo, language]) {
    await expect(target).toBeVisible();
    const box = await target.boundingBox();
    expect(box.height).toBeGreaterThanOrEqual(44);
    expect(box.y + box.height).toBeLessThan(600);
  }
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "К содержанию" })).toBeFocused();
  await demo.click();
  await expect(page).toHaveURL(site + "#workflow");
  await expect(page.getByRole("heading", { name: "Как робот помнит результат после перезапуска" })).toBeInViewport();
  await expect(language).toHaveAttribute("href", defaultSite + "/#workflow");
  await language.click();
  await expect(page).toHaveURL(defaultSite + "/#workflow");
  await expect(page.getByRole("heading", { name: "Keep a robot's task result across a restart" })).toBeInViewport();
});

test("each phone showcase explains all six scenarios and links to their practical guides", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const [url, locale] of [[defaultSite + "/", "en"], [site, "ru"]]) {
    await page.goto(url);
    await page.locator('.hero-links a[href="#use-cases"]').click();
    const choices = page.locator("#use-cases");
    await expect(choices.locator("h2")).toBeInViewport();
    await expect(choices.locator(".use-case h3")).toHaveCount(6);
    for (const [index, id] of ["model-server", "workflow", "training", "kernel"].entries()) {
      await choices.locator(".use-case").nth(index).locator("a").click();
      await expect(page.locator(`#${id} h2`).first()).toBeInViewport();
      await expect(page.locator(`#${id} .mode-explainer h3`)).toHaveCount(3);
    }
    for (const [index, id] of [[4, "shared-model-workers"], [5, "cluster-readiness"]]) {
      await choices.locator(".use-case").nth(index).locator("a").click();
      await expect(page.locator(`#${id}`).getByRole("heading").first()).toBeInViewport();
    }
    const glossary = choices.locator(".use-case-glossary").first();
    await glossary.locator("summary").focus();
    await page.keyboard.press("Enter");
    await expect(glossary.locator("dt").first()).toBeVisible();
    expect(await pageSize(page)).toEqual([390, 390]);
    const photo = page.locator("#training-resume-preview");
    await photo.scrollIntoViewIfNeeded();
    await expect.poll(() => photo.evaluate(image => image.naturalWidth)).toBe(370);
    await expect(photo).toHaveAttribute("src", new RegExp(`training-resume-phone\\.${locale}\\.png$`));
    await expect(page.locator("#kernel-paired-results .bench")).toHaveCount(8);
    const panel = page.locator("#model-server-panel");
    const video = panel.locator("video");
    const movie = `model-server-panel.${locale}.mp4`;
    await expect(panel.locator("ol li")).toHaveCount(5);
    await expect(video).toHaveAttribute("controls", "");
    await expect(video).toHaveAttribute("preload", "none");
    const mediaPath = await video.locator("source").getAttribute("src");
    expect(mediaPath.split("/").at(-1)).toBe(movie);
    expect((await page.request.head(new URL(mediaPath, page.url()).href)).ok()).toBe(true);
    expect((await video.boundingBox()).width).toBeLessThanOrEqual(390);
    const prefill = page.locator("#model-prefill-microbatch");
    await expect(prefill.locator(".bench li")).toHaveCount(8);
    await expect(prefill).toContainText(/77[.,]92/);
    await expect(prefill.locator('a[href$="MODEL-PREFILL-MICROBATCH-RESULTS.json"]')).toBeVisible();
  }
});

test("the public problem table works at phone and desktop widths in both languages", async ({ page }) => {
  const cases = JSON.parse(readFileSync(new URL("../../presentation/user-problems.json", import.meta.url), "utf8"));
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const width of [390, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    for (const [url, locale] of [[defaultSite + "/", "en"], [site, "ru"]]) {
      await page.goto(url);
      await page.locator('.hero-links a[href="#user-problems"]').click();
      const section = page.locator("#user-problems");
      const table = section.getByRole("table");
      await expect(section.getByRole("heading")).toBeInViewport();
      await expect(table.getByRole("rowheader")).toHaveCount(cases.length);
      const outputBudget = cases.find(entry => entry.id === "model-token-limit");
      await expect(table.getByRole("rowheader", {name: outputBudget[locale].problem})).toBeVisible();
      await expect(table.getByRole("columnheader")).toHaveCount(3);
      const rows = table.locator("tbody tr");
      const links = await rows.locator("a").evaluateAll(anchors =>
        anchors.map(anchor => [anchor.getAttribute("href"), anchor.textContent.trim(), anchor.offsetHeight]));
      expect(links).toHaveLength(cases.length * 2);
      for (const [index, [href, text, height]] of links.entries()) {
        expect(text).toBeTruthy();
        expect(height).toBeGreaterThanOrEqual(44);
        if (index % 2 === 0) {
          await expect(page.locator(href)).toHaveCount(1);
        } else {
          expect(href).toMatch(/github\.com\/ZoriyAI\/Robot-System\/blob\/main\/docs\/.+\.json$/);
        }
      }
      await expect(section.locator(".problem-roadmap a")).toHaveAttribute("href",
        locale === "en" ? /PUBLIC-ROADMAP\.en\.md#tasks-from-user-problems$/ : /PUBLIC-ROADMAP\.md#задачи-по-проблемам-пользователей$/);
      const firstRow = await rows.first().evaluate(row => ({
        display: getComputedStyle(row).display,
        contentFits: row.scrollWidth <= row.clientWidth,
      }));
      expect(firstRow).toEqual({ display: width === 390 ? "grid" : "table-row", contentFits: true });
      expect(await pageSize(page)).toEqual([width, width]);
      const language = page.locator("[data-language-switch]");
      await expect(language).toHaveAttribute("href", /#user-problems$/);
    }
  }
});

test("phone visitors can copy the first command and verify where each mode runs", async ({ page, context }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await context.grantPermissions(["clipboard-read", "clipboard-write"], { origin: defaultSite });
  for (const [url, language] of [[defaultSite, "en"], [site, "ru"]]) {
    await page.goto(url + (language === "en" ? "/" : "") + "#first-launch");
    await expect(page.locator("#first-launch li")).toHaveCount(4);
    await page.locator('[data-copy="studio-start-command"]').click();
    await expect(page.locator("#first-copy-feedback")).toHaveText(language === "en" ? "Command copied." : "Команда скопирована.");
    expect(await page.evaluate(() => navigator.clipboard.readText())).toBe("./start-studio.sh");
    await expect(page.locator("#verified-scope article")).toHaveCount(3);
    await expect(page.locator("#lora-results li")).toHaveCount(4);
    await expect(page.locator("#lora-results a")).toHaveAttribute("href", /CPU-TRAINING-RESULTS\.json$/);
    await expect(page.locator("#studio-first-demo")).toHaveAttribute("controls", "");
    await expect(page.locator("#studio-first-demo-source")).toHaveAttribute("src", /studio-first-launch\.mp4$/);
  }
});

test("the training, model activation and Ubuntu startup graphs link to measured receipts", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  for (const url of [defaultSite + "/", site]) {
    await page.goto(url);
    const studioPackage = page.locator("#studio-training-package");
    await expect(studioPackage.locator(".bench-row")).toHaveCount(2);
    await expect(studioPackage.locator('a[href$="TRAINING-STUDIO-PACKAGER-RESULTS.json"]')).toBeVisible();
    const training = page.locator("#own-corpus-results");
    await expect(training.locator(".bench")).toHaveCount(2);
    await expect(training).toContainText("3 / 12");
    await expect(training).toContainText("10 / 12");
    await expect(training.locator('a[href$="SFT-PROJECTION-RESULTS.json"]')).toBeVisible();
    const audit = page.locator("#intent-audit-results");
    await expect(audit.locator(".bench li")).toHaveCount(4);
    await expect(audit).toContainText(/139–154/);
    await expect(audit.locator('a[href$="CPU-INTENT-AUDIT-RESULTS.json"]')).toBeVisible();
    const trainerEval = page.locator("#training-eval-results");
    await expect(trainerEval.locator(".bench-row")).toHaveCount(4);
    await expect(trainerEval).toContainText(/1[.,]99/);
    await expect(trainerEval.locator('a[href$="SFT-BATCHED-EVAL-RESULTS.json"]')).toBeVisible();
    const memory = page.locator("#model-memory-results");
    await expect(memory.locator(".bench-row")).toHaveCount(2);
    await expect(memory.locator('a[href$="MODEL-MEMORY-RESULTS.json"]')).toBeVisible();
    const memoryImage = page.locator("#model-memory-preview");
    await memoryImage.scrollIntoViewIfNeeded();
    await expect.poll(() => memoryImage.evaluate(img => img.naturalWidth)).toBe(358);
    const activation = page.locator("#model-activation-results");
    await expect(activation.locator(".bench-row")).toHaveCount(2);
    await expect(activation.locator('a[href$="MODEL-ACTIVATION-RESULTS.json"]')).toBeVisible();
    const presets = page.locator("#cpu-preset-results");
    await expect(presets.locator(".bench-row")).toHaveCount(6);
    await expect(presets.locator('a[href$="MODEL-CPU-PRESET-RESULTS.json"]')).toBeVisible();
    await expect(presets.locator('a[href$="MODEL-BENCHMARK-HISTORY-RESULTS.json"]')).toBeVisible();
    const warm = page.locator("#model-warm-prefix-results");
    await expect(warm.locator(".bench-row")).toHaveCount(4);
    await expect(warm).toContainText(/0[.,]567/);
    await expect(warm).toContainText(/5[.,]074/);
    await expect(warm.locator('a[href$="MODEL-WARM-PREFIX-RESULTS.json"]')).toBeVisible();
    await expect(warm.locator('a[href*="MODEL-SERVER"][href*="#"]')).toHaveAttribute("href",
      /^https:\/\/github\.com\/ZoriyAI\/Robot-System\/blob\/main\/docs\/MODEL-SERVER(?:\.ru)?\.md#/);
    const warmImage = warm.locator("#model-warm-followup-preview");
    await warmImage.scrollIntoViewIfNeeded();
    await expect.poll(() => warmImage.evaluate(img => img.naturalWidth)).toBe(324);
    const recovery = page.locator("#robot-x-recovery-replay");
    const repack = page.locator("#model-repack-results");
    await expect(repack.locator(".bench-row")).toHaveCount(4);
    await expect(repack.locator('a[href$="MODEL-CPU-REPACK-RESULTS.json"]')).toBeVisible();
    const ramPlanner = page.locator("#model-kv-cache-results");
    await expect(ramPlanner.locator(".bench-row")).toHaveCount(2);
    await expect(ramPlanner).toContainText(/2[.,]39/);
    await expect(ramPlanner.locator('a[href$="MODEL-KV-CACHE-RESULTS.json"]')).toBeVisible();
    await ramPlanner.locator("img").scrollIntoViewIfNeeded();
    await expect.poll(() => ramPlanner.locator("img").evaluate(img => img.naturalWidth)).toBe(324);
    const traffic = page.locator("#model-client-traffic");
    await expect(traffic.locator(".bench-row")).toHaveCount(3);
    await expect(traffic).toContainText(/76[.,]36/);
    await expect(traffic.locator('a[href$="MODEL-TRAFFIC-RESULTS.json"]')).toBeVisible();
    await traffic.locator("img").scrollIntoViewIfNeeded();
    await expect.poll(() => traffic.locator("img").evaluate(img => img.naturalWidth)).toBe(324);
    const queue = page.locator("#model-client-queue");
    await expect(queue.locator(".bench-row")).toHaveCount(3);
    await expect(queue).toContainText(/91[.,]4/);
    await expect(queue).toContainText(/10[.,]9/);
    await expect(queue.locator('a[href$="MODEL-CLIENT-QUEUE-RESULTS.json"]')).toBeVisible();
    await queue.locator("img").scrollIntoViewIfNeeded();
    await expect.poll(() => queue.locator("img").evaluate(img => img.naturalWidth)).toBe(324);
    const downloadResume = page.locator("#model-download-resume");
    await expect(downloadResume.locator(".bench-row")).toHaveCount(2);
    await expect(downloadResume).toContainText(/513[.,]8/);
    await expect(downloadResume.locator('a[href$="MODEL-DOWNLOAD-RESUME-RESULTS.json"]')).toBeVisible();
    await downloadResume.locator("img").scrollIntoViewIfNeeded();
    await expect.poll(() => downloadResume.locator("img").evaluate(img => img.naturalWidth)).toBe(298);
    const measuredProfile = page.locator("#model-profile-comparison");
    await expect(measuredProfile.locator(".bench-row")).toHaveCount(4);
    await expect(measuredProfile).toContainText(/13[.,]32/);
    await expect(measuredProfile.locator('a[href$="MODEL-CPU-MEMORY-MODES.json"]')).toBeVisible();
    await measuredProfile.locator("img").scrollIntoViewIfNeeded();
    await expect.poll(() => measuredProfile.locator("img").evaluate(img => img.naturalWidth)).toBe(324);
    const trainingLive = page.locator("#studio-training-live");
    await expect(trainingLive.locator(".bench-row")).toHaveCount(3);
    await expect(trainingLive).toContainText(/29[.,]16/);
    await expect(trainingLive.locator("video")).toHaveAttribute("preload", "none");
    await expect(trainingLive.locator("source")).toHaveAttribute("src", /studio-training-live\.(en|ru)\.mp4$/);
    await expect(trainingLive.locator('a[href$=".gif"]')).toBeVisible();
    const inventory = page.locator("#release-inventory");
    await expect(inventory).toContainText("CycloneDX");
    await expect(inventory.locator('a[href$="Robot-System.cdx.json"]')).toHaveAttribute("href",
      `https://github.com/ZoriyAI/Robot-System/releases/download/${releaseHistory.releases.at(-1).tag}/Robot-System.cdx.json`);
    await expect(inventory.locator('a[href$="DEPENDENCY-INTEGRITY-RESULTS.json"]')).toBeVisible();
    const release = releaseHistory.releases.at(-1).tag;
    for (const name of ["SHA256SUMS", "PREVIEW-VERIFICATION.json"]) {
      await expect(inventory.locator(`a[href$="/${name}"]`)).toHaveAttribute("href",
        `https://github.com/ZoriyAI/Robot-System/releases/download/${release}/${name}`);
    }
    const sata = page.locator("#robot-x-sata-results");
    await expect(sata.getByRole("row")).toHaveCount(4);
    await expect(sata.getByRole("cell", { name: /Passed|Пройдено/ })).toHaveCount(6);
    await expect(sata.locator('a[href$="ROBOT-X-SATA-RESULTS.json"]')).toBeVisible();
    const journal = page.locator("#robot-x-journal-backends");
    await expect(journal.getByRole("row")).toHaveCount(5);
    await expect(journal.getByRole("cell", { name: "9", exact: true })).toHaveCount(4);
    await expect(journal.locator('a[href$="ROBOT-X-JOURNAL-BACKENDS-RESULTS.json"]')).toBeVisible();
    await expect(journal.locator("video")).toHaveAttribute("preload", "none");
    await expect(journal.locator("source")).toHaveAttribute("src", /journal-write\.(en|ru)\.mp4$/);
    await expect(journal.locator('a[href$="ROBOT-X-JOURNAL-REPLAY-RESULTS.json"]')).toBeVisible();
    await expect(recovery).toHaveAttribute("preload", "none");
    await expect(recovery).toHaveAttribute("controls", "");
    await expect(page.locator("#robot-x-recovery-replay-source")).toHaveAttribute("src", /robot-x-console-recovery\.mp4$/);
    const startup = page.locator("#ubuntu-startup");
    await expect(startup.locator(".bench-row")).toHaveCount(2);
    await expect(startup).toContainText(/123[.,]55/);
    await expect(startup.locator('a[href$="UBUNTU-STARTUP-PHASE-RESULTS.json"]')).toBeVisible();
    await expect(startup.locator('a[href$="FEDORA-FIRMWARE-RESULTS.json"]')).toBeVisible();
    const sftMemory = page.locator("#sft-corpus-memory");
    await expect(sftMemory.locator(".bench-row")).toHaveCount(2);
    await expect(sftMemory).toContainText(/21[.,]2/);
    await expect(sftMemory.locator('a[href$="SFT-CORPUS-MEMORY-RESULTS.json"]')).toBeVisible();
    const hub = page.locator("#model-hub-capacity");
    await expect(hub.locator(".bench-row")).toHaveCount(2);
    await expect(hub).toContainText(/22[.,]7/);
    await expect(hub.locator('a[href$="MODEL-HUB-CAPACITY-RESULTS.json"]')).toBeVisible();
    await hub.locator("img").scrollIntoViewIfNeeded();
    await expect.poll(() => hub.locator("img").evaluate(img => img.naturalWidth)).toBe(298);
    const studioStartup = page.locator("#studio-simulator-startup");
    await expect(studioStartup).toContainText(/117[.,]24/);
    await expect(studioStartup.locator('a[href$="HOSTED-SIMULATOR-STARTUP.json"]')).toBeVisible();
    expect(await pageSize(page)).toEqual([390, 390]);
  }
});

test("the real demo plays on demand with native controls and reduced motion", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  const movieRequests = [];
  page.on("request", request => {
    if (new URL(request.url()).pathname.endsWith("/mcp-workflow.mp4")) movieRequests.push(request);
  });
  await page.goto(defaultSite + "/#workflow");
  const video = page.locator("#mcp-demo");
  await expect(video).toHaveAccessibleName("Recording of the MCP and Robot X workflow");
  await expect(video).toHaveAttribute("controls", "");
  await expect(video).toHaveAttribute("preload", "none");
  expect(await video.evaluate(media => [media.autoplay, media.paused, media.currentTime])).toEqual([false, true, 0]);
  expect(movieRequests).toHaveLength(0);
  await video.evaluate(media => media.play());
  await expect.poll(() => video.evaluate(media => media.currentTime)).toBeGreaterThan(0.2);
  expect(movieRequests.length).toBeGreaterThan(0);
  await video.evaluate(media => media.pause());
  expect(await video.evaluate(media => media.paused)).toBe(true);
  const dimensions = await video.evaluate(media => [media.videoWidth, media.videoHeight]);
  expect(dimensions).toEqual([780, 424]);
});

test("showcase essentials remain available without JavaScript", async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  try {
    const page = await context.newPage();
    await page.goto(defaultSite);
    await expect(page.getByRole("link", { name: "Download Studio for Linux" })).toBeVisible();
    await page.getByRole("link", { name: "Watch the demo", exact: true }).click();
    await expect(page).toHaveURL(defaultSite + "/#workflow");
    await expect(page.locator("#mcp-demo")).toHaveAttribute("controls", "");
    await expect(page.getByRole("link", { name: "View the JSON receipt" })).toBeVisible();
    await page.getByRole("link", { name: "Русская версия", exact: true }).click();
    await expect(page.locator("html")).toHaveAttribute("lang", "ru");
  } finally {
    await context.close();
  }
});

test("release performance separates fresh measurements from missing runs", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(defaultSite + "/#release-performance");
  const performance = page.locator("#release-performance");
  await expect(performance.getByRole("heading", { name: "Performance by release" })).toBeVisible();
  const measured = releaseHistory.releases.filter(release => release.receipts.length).length;
  await expect(performance.locator("meter")).toHaveCount(measured);
  await expect(performance.getByText("Not measured for this release")).toHaveCount(releaseHistory.releases.length - measured);
  await expect(performance.getByText("No speedup is proven", { exact: false })).toBeVisible();
  for (const { tag } of releaseHistory.releases) await expect(performance.getByRole("link", { name: tag, exact: true })).toBeVisible();
  expect(await pageSize(page)).toEqual([390, 390]);
});

test("Studio copies a selected training example file through its local route", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(studio + "/#setup");
  await page.locator("#training-package > summary").click();
  await expect(page.locator("#prereq-training-package")).not.toHaveText("Checking requirements…");
  const seed = page.getByLabel("Training seed");
  await expect(seed).toHaveValue("142");
  await seed.fill("317");
  await page.getByLabel("Training JSONL file", { exact: true }).setInputFiles({
    name: "studio-browser-example.jsonl", mimeType: "application/octet-stream",
    buffer: Buffer.from('{"instruction":"A fixture","response":"An answer"}\n'),
  });
  await expect(page.locator("#train-file-status")).toHaveText("Selected: studio-browser-example.jsonl");
  await expect(page.locator('input[name="train_jsonl"]')).toHaveValue(/training-inputs\/examples-[^/]+\/examples\.jsonl$/);
  await page.locator('[data-language="ru"]').click();
  await expect(page.locator("#train-file-status")).toContainText("Выбран файл");
  await expect(page.getByLabel("Начальное число (seed)")).toHaveValue("317");
  expect(await pageSize(page)).toEqual([390, 390]);
});

test("Model Server selects a measured profile only from comparable exact runs", async ({ page }) => {
  const basis = { build: "b13171-9dfd06783e12", vcpus: 4, fixture_version: 1 };
  const active = { id: "lab", name: "Lab", context: 4096, threads: 4, prompt_threads: 4,
    repack: false, repack_preference: "off", decoding: "standard", kv_cache: "f16" };
  const model = { id: "lab", name: "Lab", bytes: 1_048_576 };
  const trial = (workload, settings, base, { exact = true, scope = basis } = {}) =>
    [0, 10, 20].map((offset, index) => ({ id: `${workload}-${settings.decoding}-${settings.threads}-${index}`,
      workload, settings, exact, wall_ms: base + offset, profile_comparison: scope }));
  const fast = { ...active, decoding: "ngram", prompt_threads: 3 };
  const samples = [
    ...trial("repeated-json", active, 5000), ...trial("repeated-json", fast, 3500),
    ...trial("repeated-json", {...active, threads: 2}, 999, { exact: false }),
    ...trial("repeated-json", {...active, threads: 3}, 999, { scope: { ...basis, vcpus: 8 } }),
    ...trial("registry", active, 5000), ...trial("registry", fast, 3500, { scope: null }),
  ];
  const writes = [];
  const base = "http://127.0.0.1:33117";
  const asset = {
    "/": ["dashboard.html", "text/html"],
    "/dashboard.css": ["dashboard.css", "text/css"],
    "/dashboard.js": ["dashboard.js", "text/javascript"],
  };
  await page.route(base + "/**", async route => {
    const target = new URL(route.request().url()).pathname;
    if (asset[target]) {
      const [file, contentType] = asset[target];
      return route.fulfill({ contentType, body: readFileSync(new URL("../../model_server/" + file, import.meta.url)) });
    }
    if (target === "/manage/measurements") return route.fulfill({json: {capacity: 24, records: samples}});
    if (target === "/manage/status") return route.fulfill({json: {active, job: null, threads: 4,
      profile_comparison: basis, models: [model], catalog: [], memory: {MemTotal: 32 * 2**30, MemAvailable: 22 * 2**30}}});
    if (target === "/manage/activate") {
      writes.push(route.request().postDataJSON());
      return route.fulfill({json: {accepted: true}});
    }
    return route.fulfill({ status: 404, json: {error: "Not needed for this test"} });
  });
  await page.setViewportSize({width: 390, height: 844});
  await page.goto(base + "/#access=browser-regression");
  await page.locator("#measurement-history summary").click();
  const headline = page.locator("#measured-profile-summary");
  await expect(headline).toContainText("N-gram");
  await expect(headline).toContainText("3.51 s");
  await expect(page.locator("#comparison-rows li")).toHaveCount(4);
  await page.locator("#workload").selectOption("registry");
  await expect(page.locator("#measured-profile")).toBeHidden();
  await page.locator("#workload").selectOption("repeated-json");
  await page.locator("#load-measured-profile").click();
  await expect(page.locator("#profile-prepared")).toBeVisible();
  await expect(page.locator("#decoding")).toHaveValue("ngram");
  await expect(page.locator("#prompt-threads")).toHaveValue("3");
  expect(writes).toEqual([]);
  await page.locator("#apply-settings").click();
  await expect.poll(() => writes.length).toBe(1);
  expect(writes[0]).toMatchObject({id: "lab", decoding: "ngram", prompt_threads: 3, repack: "off"});
  expect(await pageSize(page)).toEqual([390, 390]);
});

test("Model Server identifies an output limit reached before the visible reply in either language", async ({ page }) => {
  const base = "http://127.0.0.1:33118";
  const assets = {
    "/": ["dashboard.html", "text/html"],
    "/dashboard.css": ["dashboard.css", "text/css"],
    "/dashboard.js": ["dashboard.js", "text/javascript"],
  };
  const row = { model: "flint11", recorded_at: "2026-12-12T01:30:00Z", outcome: "completed",
    first_text_ms: null, queue_ms: 0, wall_ms: 46700, decode_tokens_per_second: 12.02,
    input_tokens: 358, output_tokens: 480 };
  await page.route(base + "/**", async route => {
    const target = new URL(route.request().url()).pathname;
    if (assets[target]) {
      const [file, contentType] = assets[target];
      return route.fulfill({ contentType, body: readFileSync(new URL("../../model_server/" + file, import.meta.url)) });
    }
    if (target === "/manage/status") return route.fulfill({
      json: {active: null, job: null, threads: 6, models: [], catalog: []},
    });
    if (target === "/manage/traffic") return route.fulfill({
      json: {records: [{...row, output_limit_before_reply: true}, row]},
    });
    return route.fulfill({status: 404});
  });
  await page.setViewportSize({width: 390, height: 844});
  await page.goto(base + "/#access=browser-regression");
  await page.locator("#request-traffic summary").click();
  const rows = page.locator("#traffic-rows li");
  await expect(rows.nth(0)).toContainText("Token limit before reply");
  await expect(rows.nth(0)).toContainText("Increase the output limit in your client if the context allows it.");
  await expect(rows.nth(1)).toContainText("Completed");
  await page.locator("#language").click();
  await expect(rows.nth(0)).toContainText("Лимит токенов исчерпан до ответа");
  await expect(rows.nth(1)).toContainText("Завершён");
  expect(await pageSize(page)).toEqual([390, 390]);
});

test("OpenCode export uses the selected output budget and follows the active context", async ({ page }) => {
  const base = "http://127.0.0.1:33119";
  const asset = {
    "/": ["dashboard.html", "text/html"],
    "/dashboard.css": ["dashboard.css", "text/css"],
    "/dashboard.js": ["dashboard.js", "text/javascript"],
  };
  let context = 8192;
  const active = () => ({id: "flint11", name: "Flint 1.1", context, threads: 6});
  await page.route(base + "/**", async route => {
    const target = new URL(route.request().url()).pathname;
    if (asset[target]) {
      const [file, contentType] = asset[target];
      return route.fulfill({contentType, body: readFileSync(new URL("../../model_server/" + file, import.meta.url))});
    }
    if (target === "/manage/status") return route.fulfill({json: {
      active: active(), job: null, threads: 6, models: [], catalog: [],
      memory: {MemTotal: 64 * 2**30, MemAvailable: 58 * 2**30},
    }});
    if (target === "/manage/connect") return route.fulfill({json: {active: active(), key: "fixture-token"}});
    if (target === "/manage/measurements") return route.fulfill({json: {records: [], capacity: 24}});
    return route.fulfill({status: 404});
  });
  await page.setViewportSize({width: 390, height: 844});
  await page.goto(base + "/#access=browser-regression");
  const output = page.locator("#client-output-limit");
  await expect(output).toBeEnabled();
  await expect(output).toHaveValue("1024");
  await expect(output.locator('option[value="8192"]')).toBeDisabled();
  await page.locator("#connect").click();
  const connection = page.locator("#config");
  const readConfig = async () => JSON.parse(await connection.textContent());
  await expect(connection).toBeVisible();
  expect((await readConfig()).provider["robot-cpu"].models.flint11.limit).toEqual({context: 8192, output: 1024});
  await output.selectOption("4096");
  await expect.poll(async () => (await readConfig()).provider["robot-cpu"].models.flint11.limit.output).toBe(4096);
  await page.locator("#version").selectOption("2");
  expect((await readConfig()).providers["robot-cpu"].models.flint11.limit).toEqual({context: 8192, output: 4096});
  expect(await connection.textContent()).not.toContain("fixture-token");
  context = 4096;
  await expect(output).toHaveValue("max");
  await expect.poll(async () => (await readConfig()).providers["robot-cpu"].models.flint11.limit)
    .toEqual({context: 4096, output: 2048});
  await page.locator("#language").click();
  await expect(page.locator("#client-output-max")).toContainText("Максимум");
  expect(await pageSize(page)).toEqual([390, 390]);
});

test("cluster preview explains the placement gates and local storage checks on a phone", async ({ page }) => {
  await page.setViewportSize({width: 390, height: 844});
  for (const [language, url] of [["en", defaultSite + "/"], ["ru", site]]) {
    await page.goto(url + "#model-cluster");
    const preview = page.locator("#model-cluster");
    await expect(preview.locator("#model-cluster-title")).toBeVisible();
    await expect(preview.locator("#cluster-flow-preview")).toBeVisible();
    await expect(preview.locator(`a[href$="cluster-flow.${language}.gif"]`)).toBeVisible();
    const flint = preview.locator("details").filter({hasText:"Flint 1.1"});
    const nodeTable = flint.getByRole("table");
    await expect(nodeTable).toBeHidden();
    await flint.locator("summary").click();
    await expect(nodeTable).toBeVisible();
    await expect(nodeTable.getByRole("row").filter({hasText:"lab-48"}))
      .toContainText(language === "ru" ? "Мало RAM" : "Insufficient RAM");
    await expect(nodeTable.getByRole("row").filter({hasText:"lab-64-a"}))
      .toContainText(language === "ru" ? "Выбрана" : "Selected");
    await expect(preview).toContainText(language === "ru" ? "64 КиБ" : "64 KiB");
    await expect(preview.locator('a[href$="CLUSTER-PREVIEW-RESULTS.json"]')).toBeVisible();
    expect(await pageSize(page)).toEqual([390, 390]);
  }
});

for (const [language, base, width] of [["en", defaultSite, 1440], ["ru", site, 390]]) {
  test(`MCP Node artwork and guide match the ${language} showcase`, async ({ page }) => {
    await page.setViewportSize({ width, height: 820 });
    await page.goto(base + "#studio-mcp-node");
    const section = page.locator("#studio-mcp-node");
    await expect(section.getByRole("heading")).toBeVisible();
    await expect.poll(() => section.evaluate(card => {
      const heading = card.querySelector("h3").getBoundingClientRect();
      const header = document.querySelector("header").getBoundingClientRect();
      return heading.top >= header.bottom && heading.top < innerHeight;
    })).toBe(true);
    const image = section.getByRole("img");
    await image.scrollIntoViewIfNeeded();
    await expect(image).toHaveAttribute("src", new RegExp(`studio-mcp-node[.]${language}[.]png$`));
    await expect.poll(() => image.evaluate(element => element.naturalWidth)).toBe(370);
    const guide = section.getByRole("link", { name: language === "ru" ? "Подключить агента" : "Connect an agent" });
    await expect(guide).toHaveAttribute("href", new RegExp(language === "ru" ? "CLUSTER-MCP[.]md#mcp-node$" : "CLUSTER-MCP[.]en[.]md#mcp-node$"));
    expect(await pageSize(page)).toEqual([width, width]);
  });
}

for (const [language, base, width] of [["en", defaultSite, 1440], ["ru", site, 390]]) {
  test(`Service Node evidence and setup link use ${language}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 820 });
    await page.goto(base + "#studio-service-node");
    const section = page.locator("#studio-service-node");
    await expect.poll(() => section.evaluate(card => {
      const heading = card.querySelector("h3").getBoundingClientRect();
      const header = document.querySelector("header").getBoundingClientRect();
      return heading.top >= header.bottom && heading.top < innerHeight;
    })).toBe(true);
    const image = section.getByRole("img");
    await image.scrollIntoViewIfNeeded();
    await expect(image).toHaveAttribute("src", new RegExp(`studio-service-node[.]${language}[.]png$`));
    await expect.poll(() => image.evaluate(element => element.naturalWidth)).toBe(370);
    const link = section.getByRole("link", { name: language === "ru" ? "Настроить Service Node" : "Set up Service Node" });
    await expect(link).toHaveAttribute("href", new RegExp(language === "ru" ? "SERVICE-NODE[.]md$" : "SERVICE-NODE[.]en[.]md$"));
    expect(await pageSize(page)).toEqual([width, width]);
  });
}

test("Studio waits for the saved worker profile before accepting schedule edits", async ({ page }) => {
  const requests = [];
  let unblockRead;
  const allowRead = new Promise(resolve => { unblockRead = resolve; });
  const runner = "/tmp/Approved adapter %n $literal";
  const state = { role: "worker-one", pending: false, active: false, settings: null };
  await page.route("**/api/service-node/status", route => route.fulfill({ json: { configured: true, node: null } }));
  await page.route("**/api/service-node/results", route => route.fulfill({ json: { attempts: [] } }));
  await page.route("**/api/service-node/schedules", async route => {
    if (route.request().method() === "GET") {
      await allowRead;
      return route.fulfill({ json: { schedules: [state] } });
    }
    const data = route.request().postDataJSON();
    requests.push(data);
    if (data.action === "configure") {
      state.active = true;
      state.settings = { runner: data.runner, interval: data.interval, timeout: data.timeout };
    }
    if (data.action === "pause") state.active = false;
    return route.fulfill({ json: state });
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(studio + "/#setup");
  const schedule = page.locator("#service-schedule");
  const adapter = schedule.locator('[name="runner"]');
  await schedule.locator("summary").click();
  try {
    await expect(adapter).toBeDisabled();
  } finally {
    unblockRead();
  }
  await adapter.fill(runner);
  await schedule.locator('[name="interval"]').fill("60");
  await schedule.getByRole("button", { name: "Save and start" }).click();
  await expect(schedule.getByRole("status")).toHaveText("The schedule is active. The next check is automatic.");
  await schedule.getByRole("button", { name: "Pause checks" }).click();
  await expect(schedule.getByRole("button", { name: "Resume checks" })).toBeVisible();
  await page.getByRole("button", { name: "RU", exact: true }).click();
  await expect(schedule.getByRole("status")).toHaveText("Опрос на паузе. Уже запущенная задача может завершиться.");
  expect(await pageSize(page)).toEqual([390, 390]);
  expect(requests).toEqual([
    { action: "configure", role: "worker-one", runner, interval: 60, timeout: 600 },
    { action: "pause", role: "worker-one" }
  ]);
});

test("Team MCP shows the same verified roles and controls in both showcase languages", async ({ page }) => {
  for (const [language, base, width, role] of [
    ["en", defaultSite, 1280, "Worker 2"], ["ru", site, 390, "Агент 2"]
  ]) {
    await page.setViewportSize({ width, height: 844 });
    await page.goto(base + "#team-mcp");
    const panel = page.locator("#team-mcp");
    const expandable = panel.locator("summary").filter({ hasText: role });
    await expect(panel.locator("details")).toHaveCount(3);
    await expandable.focus();
    await expandable.press("Enter");
    await expect(expandable.locator("..")).toHaveAttribute("open", "");
    await expect(panel).toContainText(language === "ru" ? "35,009 с" : "35.009 s");
    await expect(panel.getByRole("link").first()).toHaveAttribute("href",
      language === "ru" ? /TEAM-MCP\.md$/ : /TEAM-MCP\.en\.md$/);
    await expect(panel.getByRole("link").nth(1)).toHaveAttribute("href", /TEAM-MCP-RESULTS\.json$/);
    expect(await pageSize(page)).toEqual([width, width]);
  }
});

test("Team Plan pages show localized captures, repeatable instructions and actual results", async ({ page }) => {
  for (const [language, base, width] of [["en", defaultSite, 1280], ["ru", site, 390]]) {
    await page.setViewportSize({ width, height: 844 });
    await page.goto(base + "#studio-team-plan");
    const panel = page.locator("#studio-team-plan");
    await expect(panel).toContainText(language === "ru" ? "47,372 с" : "47.372 s");
    await expect(panel.getByRole("link").first()).toHaveAttribute("href",
      language === "ru" ? /TEAM-PLAN\.md$/ : /TEAM-PLAN\.en\.md$/);
    await expect(panel.getByRole("link").nth(1)).toHaveAttribute("href", /TEAM-PLAN-RESULTS\.json$/);
    const capture = panel.getByRole("img");
    await expect(capture).toHaveAttribute("src", new RegExp(`studio-team-plan[.]${language}[.]png$`));
    await capture.scrollIntoViewIfNeeded();
    await expect.poll(() => capture.evaluate(image => image.complete && image.naturalWidth > 0)).toBe(true);
    await expect(page.locator("#problem-overlapping-agent-edits a").first()).toHaveAttribute("href", "#studio-team-plan");
    expect(await pageSize(page)).toEqual([width, width]);
  }
});

test("Studio shows a dependency cleared only after an authenticated approval response", async ({ page }) => {
  const planId = "c4ddf105-e205-486c-bae6-42c56c4eb753";
  const before = "f9ad92ff-a893-4ec7-9057-b349ff9e54bb";
  const after = "bdbd0ff9-7d38-4db7-b922-0774bf275a74";
  const approval = "622da45a-8a54-4708-937a-549b68b7aa83";
  const requests = [];
  await page.route("**/api/service-node/status", route => route.fulfill({ json: { configured: true, node: null } }));
  await page.route("**/api/service-node/team-plan", async route => {
    const data = route.request().postDataJSON();
    requests.push(data);
    const approved = data.action === "approve";
    return route.fulfill({ json: {
      id: planId, title: "Review cluster instructions", plan_sha256: "a".repeat(64),
      tasks: [{ id: before, title: "Review the guide", role: approved ? "terminal" : "work", paths: ["docs"] },
        { id: after, title: "Update the reference", role: "queue", paths: ["docs/quick.md"] }],
      approvals: [{ id: approval, role: approved ? "terminal" : "queue", after_task_id: before,
        ...(approved ? { evidence: data.evidence } : {}) }],
      dependencies: [{ from: before, to: after, approval_id: approval }],
    } });
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(studio + "/#setup");
  const panel = page.locator("#service-team-plan");
  await panel.locator(":scope > summary").click();
  await panel.locator('input[name="id"]').fill(planId);
  await panel.getByRole("button", { name: "Open plan" }).click();
  await expect(panel.getByText("Waiting for approval on an earlier task")).toBeVisible();
  await panel.locator("summary").filter({ hasText: "Approve this task" }).press("Enter");
  await panel.getByLabel("What did you verify?").fill("Checked the path and the successful test.");
  await panel.getByRole("button", { name: "Approve this task" }).click();
  await expect(panel.getByText(/cleared this dependency/)).toBeVisible();
  await expect(panel.getByText("Waiting for approval on an earlier task")).toHaveCount(0);
  await panel.locator("summary").filter({ hasText: "Approval recorded for dependent work." }).click();
  await expect(panel.getByText("Checked the path and the successful test.")).toBeVisible();
  expect(requests.at(-1)).toEqual({ action: "approve", id: planId, task_id: before, approval_id: approval,
    evidence: "Checked the path and the successful test." });
});

test("a large bilingual Team Plan download stays within the Git verifier input limit", async ({ page }) => {
  let previewed;
  await page.route("**/api/service-node/status", route => route.fulfill({ json: { configured: true, node: null } }));
  await page.route("**/api/service-node/team-plan", route => {
    previewed = route.request().postDataJSON().plan;
    return route.fulfill({ json: { dependencies: [], sha256: "f".repeat(64) } });
  });
  await page.goto(studio + "/#setup");
  const panel = page.locator("#service-team-plan");
  await panel.locator(":scope > summary").click();
  const form = panel.locator("#team-plan-draft");
  await form.locator('[name="title"]').fill("Full plan");
  await form.locator('[name="outcome"]').fill("Review eight parts");
  const add = panel.getByRole("button", { name: "Add a task" });
  for (let index = 0; index < 6; index++) await add.click();
  const members = panel.locator("#team-plan-members > fieldset");
  for (let index = 0; index < 8; index++) {
    const row = members.nth(index);
    await row.locator('[name="task-title"]').fill(`Task ${index}`);
    await row.locator('[name="task-outcome"]').fill("ю".repeat(1864));
    await row.locator('[name="task-paths"]').fill(Array.from({ length: 16 }, (_, path) => `d/${index}/${path}`).join("\n"));
  }
  await panel.getByRole("button", { name: "Preview the plan" }).click();
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    panel.getByRole("button", { name: "Download plan JSON" }).click(),
  ]);
  const file = readFileSync(await download.path());
  expect(Buffer.byteLength(JSON.stringify(previewed, null, 2))).toBeGreaterThan(32768);
  expect(file.byteLength).toBeLessThan(32768);
  expect(JSON.parse(file)).toEqual(previewed);
});

test("Team Memory has a working bilingual first publication flow", async ({ page }) => {
  const reference = "approved/" + "3".repeat(64) + ".md";
  const checksum = "e".repeat(64);
  let running = false;
  const actions = [];
  await page.route("**/api/service-node/status", route => route.fulfill({ json: { configured: true, node: null } }));
  await page.route("**/api/service-node/team-memory", async route => {
    const value = route.request().postDataJSON();
    actions.push(value.action);
    if (value.action === "start") running = true;
    if (value.action === "stop") running = false;
    if (value.action === "publish") return route.fulfill({ json: {
      reference, checksum, title: value.title, content: value.body,
    } });
    return route.fulfill({ json: { configured: true, running, port: 34567 } });
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(studio + "/#setup");
  const panel = page.locator("#team-memory");
  await panel.locator(":scope > summary").press("Enter");
  await panel.getByRole("button", { name: "Start Team Memory" }).click();
  await expect(panel.getByText("34567")).toBeVisible();
  await page.locator('[data-language="ru"]').click();
  await panel.getByLabel("Название заметки").fill("Первое решение команды");
  await panel.getByLabel("Утверждённый текст в Markdown").fill("Проверяем общий результат.");
  await panel.getByRole("button", { name: "Поделиться с командой" }).click();
  const result = panel.locator("#team-memory-result");
  await expect(result).toHaveText(new RegExp(checksum));
  await expect(result).toContainText(reference);
  await expect(result).toBeFocused();
  expect(await pageSize(page)).toEqual([390, 390]);
  await panel.getByRole("button", { name: "Остановить Team Memory" }).click();
  await expect(result).toBeHidden();
  expect(actions).toEqual(["status", "start", "publish", "stop"]);
});

test("Team Memory showcase keeps its localized verified note within the viewport", async ({ page }) => {
  for (const [lang, base, width] of [["en", defaultSite, 1280], ["ru", site, 390]]) {
    await page.setViewportSize({ width, height: 844 });
    await page.goto(base + "#studio-team-memory");
    const section = page.locator("#studio-team-memory");
    const capture = section.getByRole("img");
    await capture.scrollIntoViewIfNeeded();
    await expect(capture).toHaveAttribute("src", new RegExp(`studio-team-memory[.]${lang}[.]png$`));
    await expect.poll(() => capture.evaluate(image => image.complete && image.naturalWidth > 0)).toBe(true);
    await expect(section.getByRole("link").first()).toHaveAttribute("href",
      lang === "ru" ? /TEAM-MEMORY\.md$/ : /TEAM-MEMORY\.en\.md$/);
    await expect(section.getByRole("link").nth(1)).toHaveAttribute("href", /TEAM-MEMORY-RESULTS\.json$/);
    expect(await pageSize(page)).toEqual([width, width]);
  }
});

test("Team status showcase includes localized live evidence and fits both viewports", async ({ page }) => {
  for (const [lang, base, width] of [["en", defaultSite, 1280], ["ru", site, 390]]) {
    await page.setViewportSize({ width, height: 844 });
    await page.goto(base + "#studio-team-status");
    const section = page.locator("#studio-team-status");
    const capture = section.getByRole("img");
    await capture.scrollIntoViewIfNeeded();
    await expect(capture).toHaveAttribute("src", new RegExp(`studio-team-status[.]${lang}[.]png$`));
    await expect.poll(() => capture.evaluate(image => image.complete && image.naturalWidth > 0)).toBe(true);
    await expect(section).toContainText(lang === "ru" ? "19,476" : "19.476");
    await expect(section.getByRole("link").first()).toHaveAttribute("href",
      lang === "ru" ? /TEAM-STATUS\.md$/ : /TEAM-STATUS\.en\.md$/);
    await expect(section.getByRole("link").nth(1)).toHaveAttribute("href", /TEAM-STATUS-RESULTS\.json$/);
    expect(await pageSize(page)).toEqual([width, width]);
  }
});

test("GitHub evidence shows the actual running job and clears it for a changed commit", async ({ page }) => {
  const head = "d".repeat(40);
  const older = "c".repeat(40);
  const repo = "example/robot-system";
  let settings = null;
  let respondToSettings;
  const firstSettings = new Promise(resolve => { respondToSettings = resolve; });
  await page.setViewportSize({ width: 390, height: 820 });
  await page.route("**/api/service-node/status", route => route.fulfill({ json: { configured: true, node: null } }));
  await page.route("**/api/service-node/github-evidence", async route => {
    const request = route.request().postDataJSON();
    if (request.action === "settings") await firstSettings;
    if (request.action === "save") {
      settings = { repository: request.repository, workflow: request.workflow, enabled: request.enabled };
    }
    if (request.action !== "read") return route.fulfill({ json: { settings } });
    expect(settings).toEqual({ repository: repo, workflow: "ci.yml", enabled: true });
    expect(request.pull_request).toBe(12);
    const changed = request.expected_head !== head;
    return route.fulfill({ json: { repository: repo, head_sha: head, expected_head: request.expected_head,
      observed_at: "2026-12-14T06:10:00Z", pull_request: 12, pull_url: "https://github.com/example/robot-system/pull/12",
      state: changed ? "head_changed" : "reported", run: changed ? null : { id: 40, attempt: 2, scope: "commit",
        url: "https://github.com/example/robot-system/actions/runs/40", status: "in_progress", conclusion: null,
        jobs: [{ id: 45, name: "Verify", status: "in_progress", conclusion: null }] } } });
  });
  await page.goto(studio + "/#setup");
  const panel = page.locator("#github-evidence-panel");
  const repository = panel.getByLabel("Public repository");
  await expect(repository).toBeDisabled();
  await panel.locator(":scope > summary").click();
  await expect(repository).toBeDisabled();
  respondToSettings();
  await expect(repository).toBeEnabled();
  await repository.fill(repo);
  await panel.locator(":scope > summary").click();
  await panel.locator(":scope > summary").click();
  await expect(repository).toHaveValue(repo);
  await panel.getByRole("button", { name: "Save GitHub source" }).click();
  await panel.getByLabel("Pull request number").fill("12");
  await panel.getByLabel("Expected commit (optional)").fill(head);
  await panel.getByRole("button", { name: "Read GitHub checks" }).click();
  const result = panel.locator("#github-evidence-result");
  await expect(result).toBeFocused();
  await expect(result.getByText("Verify · Running")).toBeVisible();
  await page.getByRole("button", { name: "RU", exact: true }).click();
  await expect(result.getByText("Verify · Выполняется")).toBeVisible();
  await panel.getByLabel("Ожидаемый коммит (необязательно)").fill(older);
  await panel.getByRole("button", { name: "Прочитать результаты GitHub" }).click();
  await expect(result.getByText("Коммит в pull request сменился.", { exact: false })).toBeVisible();
  await expect(result.getByText("Verify", { exact: false })).toHaveCount(0);
  expect(await pageSize(page)).toEqual([390, 390]);
});

test("GitHub evidence showcase shows the localized live payload comparison", async ({ page }) => {
  for (const [language, url, width] of [["en",defaultSite,1280],["ru",site,390]]) {
    await page.setViewportSize({ width, height: 844 });
    await page.goto(url + "#studio-github-evidence");
    const panel = page.locator("#studio-github-evidence");
    const capture = panel.getByRole("img");
    await capture.scrollIntoViewIfNeeded();
    await expect(capture).toHaveAttribute("src", new RegExp(`studio-github-evidence[.]${language}[.]png$`));
    await expect.poll(() => capture.evaluate(image => image.complete && image.naturalWidth > 0)).toBe(true);
    await expect(panel).toContainText(language === "ru" ? "3,718 с" : "3.718 s");
    await expect(panel.getByRole("link").first()).toHaveAttribute("href",
      language === "ru" ? /GITHUB-EVIDENCE\.md$/ : /GITHUB-EVIDENCE\.en\.md$/);
    expect(await pageSize(page)).toEqual([width, width]);
  }
});

test("Model availability showcase shows the localized busy-worker handoff", async ({ page }) => {
  for (const [language, url, width] of [["en", defaultSite, 1280], ["ru", site, 390]]) {
    await page.setViewportSize({ width, height: 844 });
    await page.goto(url + "#studio-agent-capacity");
    const panel = page.locator("#studio-agent-capacity");
    const capture = panel.getByRole("img");
    await capture.scrollIntoViewIfNeeded();
    await expect(capture).toHaveAttribute("src", new RegExp(`studio-agent-capacity[.]${language}[.]png$`));
    await expect.poll(() => capture.evaluate(image => image.complete && image.naturalWidth > 0)).toBe(true);
    await expect(panel).toContainText(language === "ru" ? "105,706 с" : "105.706 s");
    await expect(panel.getByRole("link").last()).toHaveAttribute("href", /MODEL-ADMISSION-RESULTS\.json$/);
    expect(await pageSize(page)).toEqual([width, width]);
  }
});

test("Team task shows an exact shared receipt on mobile and can recover after a read error", async ({ page }) => {
  const id = "9a9a9a9a-2e2e-4333-8111-124312431241";
  const time = "2026-12-14T01:41:17+00:00";
  const key = "agent-attempt-" + "a".repeat(32);
  const digest = "f".repeat(64);
  let calls = 0;
  await page.route("**/api/service-node/status", route => route.fulfill({
    json: {configured: true, node: null, attempt_sharing: true},
  }));
  await page.route("**/api/service-node/team-status", route => {
    const task = {id, title: "Signed review", role: "work"};
    if (route.request().postDataJSON().task_id) return route.fulfill({json: {
      item: task, observed_at: time, lease: {state: "unclaimed"},
      gate: {can_advance: false, reason: "note", missing_note_count: 1, dependency_ids: []},
    }});
    return route.fulfill({json: {observed_at: time, ready: {items: [], total: 0}, active: {items: [task], total: 1},
      blocked: {items: [], total: 0}, claim_counts: {held: 0, expired: 0}}});
  });
  await page.route("**/api/service-node/team-attempts", route => {
    expect(route.request().postDataJSON()).toEqual({task_id: id});
    calls += 1;
    if (calls === 1) return route.fulfill({status: 400, json: {error: "teamAttemptRead"}});
    return route.fulfill({json: {task_id: id, enabled: true, truncated: false, attempts: [
      {receipt_id: key, worker: "worker-two", model: "qwen3-4b-q4-k-m", outcome: "awaiting_review", elapsed_ms: 53841,
        receipt_sha256: digest, stored_at: time},
    ]}});
  });
  await page.route("**/api/service-node/team-attempt-metrics", route => {
    expect(route.request().postDataJSON()).toEqual({task_id: id});
    return route.fulfill({json: {task_id: id, enabled: true, truncated: false, attempts: 1, adapter_ms_sum: 53841,
      outcomes: {awaiting_review: 1}, usage: {fully_metered_attempts: 0, coverage_complete: false,
        known_totals: {input_tokens: null, output_tokens: null}}}});
  });
  await page.setViewportSize({width: 390, height: 844});
  await page.goto(studio + "/#setup");
  const panel = page.locator("#team-status-panel");
  await panel.locator(":scope > summary").press("Enter");
  await panel.getByRole("button", {name: "Signed review"}).click();
  await panel.getByRole("button", {name: "Read shared results"}).click();
  const readout = panel.locator("#team-attempt-readout");
  await expect(readout).toBeFocused();
  await expect(readout).toContainText("did not return a valid shared receipt");
  await panel.getByRole("button", {name: "Refresh shared results"}).click();
  await expect(readout).toContainText("Result ready for review");
  await page.locator('[data-language="ru"]').click();
  await expect(readout).toContainText("Результат готов к проверке");
  await expect(readout).toContainText("53,841 с");
  await readout.getByText("ID и контрольная сумма отчёта").click();
  await expect(readout.getByText(digest, {exact: true})).toBeVisible();
  await expect(readout.getByText(key, {exact: true})).toBeVisible();
  await readout.getByRole("button", {name: "Показать время и токены"}).click();
  const metrics = readout.locator("#team-attempt-metrics");
  await expect(metrics).toBeFocused();
  await expect(metrics.getByText("Нет данных", {exact: true})).toHaveCount(2);
  await expect(metrics).toContainText("Полные счётчики входа и выхода · 0 из 1");
  expect(await pageSize(page)).toEqual([390, 390]);
  expect(calls).toBe(2);
});

test("Shared attempt showcase opens bilingual results and the real Studio capture", async ({ page }) => {
  for (const [language, url, width] of [["en", defaultSite, 1280], ["ru", site, 390]]) {
    await page.setViewportSize({width, height: 844});
    await page.goto(url + "#studio-shared-attempt");
    const panel = page.locator("#studio-shared-attempt");
    const capture = panel.getByRole("img");
    await capture.scrollIntoViewIfNeeded();
    await expect(capture).toHaveAttribute("src", new RegExp(`studio-shared-attempt[.]${language}[.]png$`));
    await expect.poll(() => capture.evaluate(image => image.complete && image.naturalWidth > 0)).toBe(true);
    await expect(panel).toContainText(language === "ru" ? "0,909 с" : "0.909 s");
    await expect(panel.getByRole("link").last()).toHaveAttribute("href", /TEAM-ATTEMPTS-RESULTS\.json$/);
    expect(await pageSize(page)).toEqual([width, width]);
  }
});

test("Attempt metrics showcase charts three measured reviews at desktop and phone widths", async ({ page }) => {
  for (const [language, url, width] of [["en", defaultSite, 1280], ["ru", site, 390]]) {
    await page.setViewportSize({width, height: 844});
    await page.goto(url + "#studio-attempt-metrics");
    const panel = page.locator("#studio-attempt-metrics");
    const bars = panel.locator(".attempt-token-bars li");
    await expect(bars).toHaveCount(3);
    await expect(bars.first()).toContainText("519");
    await expect(bars.last()).toContainText("100");
    await expect(panel).toContainText(language === "ru" ? "44,168 с" : "44.168 s");
    const capture = panel.getByRole("img");
    await capture.scrollIntoViewIfNeeded();
    await expect(capture).toHaveAttribute("src", new RegExp(`studio-attempt-metrics[.]${language}[.]png$`));
    await expect.poll(() => capture.evaluate(image => image.complete && image.naturalWidth > 0)).toBe(true);
    expect(await pageSize(page)).toEqual([width, width]);
  }
});

test("Worker lease recovery shows the tested QEMU outcomes on both showcases", async ({ page }) => {
  for (const [language, url, width] of [["en", defaultSite, 1280], ["ru", site, 390]]) {
    await page.setViewportSize({width, height: 844});
    await page.goto(url + "#studio-lease-recovery");
    const panel = page.locator("#studio-lease-recovery");
    const capture = panel.getByRole("img");
    await capture.scrollIntoViewIfNeeded();
    await expect(capture).toHaveAttribute("src", new RegExp(`studio-lease-recovery[.]${language}[.]png$`));
    await expect.poll(() => capture.evaluate(image => image.complete && image.naturalWidth > 0)).toBe(true);
    await expect(panel).toContainText(language === "ru" ? "32,332 с" : "32.332 s");
    await expect(panel.getByRole("link").last()).toHaveAttribute("href", /WORKER-LEASE-RESULTS\.json$/);
    expect(await pageSize(page)).toEqual([width, width]);
  }
});

test("Named team worker results load in both showcase languages", async ({page}) => {
  for (const [language, url, width] of [["en", defaultSite, 1280], ["ru", site, 390]]) {
    await page.setViewportSize({width, height: 844});
    await page.goto(url + "#studio-named-worker");
    const panel = page.locator("#studio-named-worker");
    const capture = panel.getByRole("img");
    await capture.scrollIntoViewIfNeeded();
    await expect(capture).toHaveAttribute("src", new RegExp(`studio-named-worker[.]${language}[.]png$`));
    await expect.poll(() => capture.evaluate(image => image.complete && image.naturalWidth > 0)).toBe(true);
    await expect(panel).toContainText("worker-qa");
    await expect(panel).toContainText(language === "ru" ? "28,617 с" : "28.617 s");
    await expect(panel.getByRole("link").last()).toHaveAttribute("href", /TEAM-WORKERS-RESULTS\.json$/);
    expect(await pageSize(page)).toEqual([width, width]);
  }
});

test("Team connection verification is presented in both showcase languages", async ({page}) => {
  for (const [language, url, width] of [["en", defaultSite, 1280], ["ru", site, 390]]) {
    await page.setViewportSize({width, height: 844});
    await page.goto(url + "#studio-team-connection");
    const panel = page.locator("#studio-team-connection");
    const capture = panel.getByRole("img");
    await capture.scrollIntoViewIfNeeded();
    await expect(capture).toHaveAttribute("src", new RegExp(`studio-team-connection[.]${language}[.]png$`));
    await expect.poll(() => capture.evaluate(image => image.complete && image.naturalWidth > 0)).toBe(true);
    await expect(panel).toContainText(language === "ru" ? "6,414 с" : "6.414 s");
    await expect(panel.getByRole("link").last()).toHaveAttribute("href", /TEAM-CONNECTION-RESULTS\.json$/);
    expect(await pageSize(page)).toEqual([width,width]);
  }
});

test("Studio checks Team MCP on its own and clears stale results after an edit", async ({page}) => {
  const role = "worker-one";
  const task = "483a56ac-75ce-4a2b-b539-9db20f1a4eb9";
  await page.route("**/api/agent-node", async route => {
    const input = route.request().postDataJSON();
    if (input.action === "status") return route.fulfill({json: {profile: null, schedule: {active: false}, attempts: []}});
    expect(input).toEqual({ action:"team-check", role, team_url:"http://127.0.0.1:31492", worker_token:"", viewer_token:"", task_id:task });
    return route.fulfill({json:{ready:false,roles:[{role,catalog:"denied",queue:"skipped"},
      {role:"viewer",catalog:"verified",queue:"verified"}],profile:{instructions:"verified",skill:"verified",
      verified_skill:{name:"robot-system-agent",revision:1}},advertised:{receipts:true},task_id:task,elapsed_ms:6211}});
  });
  await page.setViewportSize({width:390,height:844});
  await page.goto(studio + "/#setup");
  const agent = page.locator("#agent-node-panel");
  await agent.locator(":scope > summary").press("Enter");
  await agent.locator("input[name=team_url]").fill("http://127.0.0.1:31492");
  const check = agent.locator("#agent-node-team-check");
  await check.locator(":scope > summary").press("Enter");
  await check.locator("input").fill(task);
  await check.locator("button").click();
  await expect(check.getByRole("status")).toBeFocused();
  await expect(check.getByText(/Token was refused/)).toBeVisible();
  await expect(check.getByText(/robot-system-agent@1/)).toBeVisible();
  await check.locator("input").fill("");
  await expect(check.locator("dl")).toBeHidden();
  expect(await pageSize(page)).toEqual([390,390]);
});

test("Outside task review shows the live scoped access outcomes in both showcase languages", async ({page}) => {
  for (const [language, url, width] of [["en", defaultSite, 1280], ["ru", site, 390]]) {
    await page.setViewportSize({width, height: 844});
    await page.goto(url + "#studio-cloud-review");
    const panel = page.locator("#studio-cloud-review");
    const capture = panel.getByRole("img");
    await capture.scrollIntoViewIfNeeded();
    await expect(capture).toHaveAttribute("src", new RegExp(`studio-cloud-review[.]${language}[.]png$`));
    await expect.poll(() => capture.evaluate(image => image.complete && image.naturalWidth > 0)).toBe(true);
    await expect(panel).toContainText(language === "ru" ? "10,737 с" : "10.737 s");
    await expect(panel.getByRole("link").last()).toHaveAttribute("href", /CLOUD-REVIEW-RESULTS\.json$/);
    expect(await pageSize(page)).toEqual([width,width]);
  }
});

test("Task-bound review tokens show both exact task results in the translated showcase", async ({page}) => {
  for (const [language, url, width] of [["en", defaultSite, 1280], ["ru", site, 390]]) {
    await page.setViewportSize({width, height: 844});
    await page.goto(url + "#studio-cloud-task-token");
    const panel = page.locator("#studio-cloud-task-token");
    const capture = panel.getByRole("img");
    await capture.scrollIntoViewIfNeeded();
    await expect(capture).toHaveAttribute("src", new RegExp(`studio-cloud-task-token[.]${language}[.]png$`));
    await expect.poll(() => capture.evaluate(image => image.complete && image.naturalWidth > 0)).toBe(true);
    await expect(panel).toContainText(language === "ru" ? "10,267 с" : "10.267 s");
    await expect(panel.getByRole("link").last()).toHaveAttribute("href", /CLOUD-TASK-TOKENS-RESULTS\.json$/);
    expect(await pageSize(page)).toEqual([width,width]);
  }
});

test("Studio makes outside review opt-in and confirms a withdrawn task on a phone", async ({page}) => {
  const taskId = "483a56ac-75ce-4a2b-b539-9db20f1a4eb9";
  await page.route("**/api/service-node/status", route => route.fulfill({json: {
    configured:true, node:{task_mcp:"http://127.0.0.1:31492/mcp",project:"robot-service-aabbccddeeff"},
    workers:["worker-one","worker-two"],cloud_review:true
  }}));
  await page.route("**/api/service-node/task", route => {
    const data = route.request().postDataJSON();
    expect(data.cloud_review).toBe(true);
    return route.fulfill({json:{id:taskId,cloud_review:true}});
  });
  const claims = {project:"robot-service-aabbccddeeff",role:"cloud-reviewer",sub:"cloud-reviewer",task_id:taskId};
  await page.route("**/api/service-node/cloud-visibility", route => route.fulfill({
    json:{id:taskId,cloud_review:true,token_claims:claims}
  }));
  await page.route("**/api/service-node/withdraw-cloud-review", route => {
    expect(route.request().postDataJSON()).toEqual({task_id:taskId});
    return route.fulfill({json:{id:taskId,cloud_review:false}});
  });
  await page.setViewportSize({width:390,height:844});
  await page.goto(studio + "/#setup");
  const task = page.locator("#service-node-task-form");
  const share = task.getByRole("checkbox");
  await expect(share).toBeVisible();
  await expect(share).not.toBeChecked();
  await task.locator("[name=title]").fill("Approved fixture");
  await task.locator("[name=description]").fill("Compare a published date.");
  await share.check();
  await task.getByRole("button").click();
  await expect(task.getByRole("status")).toContainText("available for outside review");
  const review = page.locator("#service-node-cloud-review");
  await review.locator(":scope > summary").press("Enter");
  await review.getByRole("textbox").fill(taskId);
  await review.getByRole("button",{name:"Check outside access"}).click();
  const scopedClaims = review.locator("#cloud-review-claims");
  await scopedClaims.locator(":scope > summary").click();
  await expect(scopedClaims.getByRole("textbox")).toHaveValue(JSON.stringify(claims,null,2));
  await review.getByRole("button",{name:"Withdraw outside access"}).click();
  await expect(review.getByRole("status")).toHaveText("Outside access withdrawn. The task is still in the team queue.");
  await expect(review.getByRole("button",{name:"Withdraw outside access"})).toBeHidden();
  await expect(scopedClaims).toBeHidden();
  expect(await pageSize(page)).toEqual([390,390]);
});

test("Studio registers a named Service Node worker and opens its role on a phone", async ({page}) => {
  await page.route("**/api/service-node/status", route => route.fulfill({
    json: {configured:true, node:null, attempt_sharing:true, workers:["worker-one","worker-two"], agent_workers:[]},
  }));
  await page.route("**/api/service-node/register-worker", route => {
    expect(route.request().postDataJSON()).toEqual({role:"worker-qa"});
    return route.fulfill({json:{worker:"worker-qa", workers:["worker-one","worker-two","worker-qa"]}});
  });
  const queriedRoles=[];
  await page.route("**/api/agent-node", route => {
    queriedRoles.push(route.request().postDataJSON().role);
    return route.fulfill({json:{profile:null, schedule:{settings:null}, attempts:[], capacity:null}});
  });
  await page.setViewportSize({width:390,height:844});
  await page.goto(studio + "/#setup");
  const registry=page.locator("#service-node-workers");
  await registry.locator(":scope > summary").press("Enter");
  await registry.getByLabel("Worker ID").fill("worker-qa");
  await registry.getByRole("button",{name:"Add worker"}).click();
  await expect(registry.locator("#service-node-worker-result")).toContainText("Worker worker-qa is registered");
  await expect(registry.locator("#service-node-worker-result")).toBeFocused();
  await expect(page.locator("#service-node-role")).toHaveValue("worker-qa");
  const panel=page.locator("#agent-node-panel");
  await panel.locator(":scope > summary").press("Enter");
  await panel.locator("select[name=role]").selectOption("worker-qa");
  await expect.poll(() => queriedRoles.at(-1)).toBe("worker-qa");
  await panel.getByText("Use a worker from another Service Node",{exact:true}).click();
  await panel.locator("#agent-node-named-role input").fill("worker-remote");
  await panel.getByRole("button",{name:"Select this worker"}).click();
  await expect.poll(() => queriedRoles.at(-1)).toBe("worker-remote");
  await page.locator('[data-language="ru"]').click();
  await expect(panel.locator("select[name=role]")).toHaveValue("worker-remote");
  expect(await pageSize(page)).toEqual([390,390]);
});

test("Outside reports display the native receipt and evidence on both showcase versions", async ({page}) => {
  for (const [language, url, width] of [["en", defaultSite, 1280], ["ru", site, 390]]) {
    await page.setViewportSize({width, height: 844});
    await page.goto(url + "#studio-cloud-proposals");
    const panel = page.locator("#studio-cloud-proposals");
    const capture = panel.getByRole("img");
    await capture.scrollIntoViewIfNeeded();
    await expect(capture).toHaveAttribute("src", new RegExp("studio-cloud-proposals[.]" + language + "[.]png$"));
    await expect.poll(() => capture.evaluate(image => image.complete && image.naturalWidth > 0)).toBe(true);
    await expect(panel).toContainText(language === "ru" ? "В очереди один отчёт" : "One saved report");
    await expect(panel.getByRole("link").last()).toHaveAttribute("href", /CLOUD-PROPOSALS-RESULTS\.json$/);
    expect(await pageSize(page)).toEqual([width, width]);
  }
});

test("Studio reads an outside report after withdrawal and displays agent content as text", async ({page}) => {
  const taskId = "483a56ac-75ce-4a2b-b539-9db20f1a4eb9";
  const digest = "7319a2f6d0b3".repeat(5) + "7319";
  const summary = "<strong>External, untrusted text</strong>";
  await page.route("**/api/service-node/status", route => route.fulfill({json: {
    configured:true, node:{task_mcp:"http://127.0.0.1:31492/mcp",project:"robot-service-aabbccddeeff"},
    workers:["worker-one","worker-two"],cloud_review:true,cloud_proposals:true,
  }}));
  await page.route("**/api/service-node/cloud-visibility", route => route.fulfill({
    json:{id:taskId,cloud_review:false},
  }));
  await page.route("**/api/service-node/cloud-proposals", route => {
    expect(route.request().postDataJSON()).toEqual({task_id:taskId});
    return route.fulfill({json:{task_id:taskId,truncated:false,
      proposals:[{summary,evidence:["A public release reference"],receipt_sha256:digest,source_current:false}],
    }});
  });
  await page.setViewportSize({width:320,height:844});
  await page.goto(studio + "/#setup");
  const parent = page.locator("#service-node-cloud-review");
  await parent.locator(":scope > summary").press("Enter");
  await parent.locator("[name=task_id]").fill(taskId);
  await parent.getByRole("button",{name:"Check outside access"}).click();
  await expect(parent.locator("#cloud-review-withdraw")).toBeHidden();
  await parent.getByRole("button",{name:"Read outside reports"}).click();
  const results = parent.locator("#cloud-proposal-results");
  await expect(results.getByText(summary,{exact:true})).toBeVisible();
  await expect(results.locator("strong")).toHaveCount(0);
  await expect(results.getByText("The task text has changed since this report.")).toBeVisible();
  await results.locator("details > summary").press("Enter");
  await expect(results.getByText(digest,{exact:true})).toBeVisible();
  expect(await pageSize(page)).toEqual([320,320]);
});

test("Studio prepares a single signed report ID on a phone without altering the task ID", async ({page}) => {
  const taskId = "483a56ac-75ce-4a2b-b539-9db20f1a4eb9";
  const reportId = "e7788dbd-110b-4761-8980-30cd82f91acf";
  const claims = {project:"robot-service-aabbccddeeff",role:"cloud-reviewer",sub:"cloud-reviewer",task_id:taskId};
  await page.route("**/api/service-node/status", route => route.fulfill({json: {
    configured:true, node:{task_mcp:"http://127.0.0.1:31492/mcp",project:claims.project},
    workers:["worker-one","worker-two"],cloud_review:true,cloud_proposals:true,
  }}));
  await page.route("**/api/service-node/cloud-visibility", route => route.fulfill({
    json:{id:taskId,cloud_review:true,token_claims:claims},
  }));
  await page.route("**/api/service-node/prepare-cloud-submission", route => {
    expect(route.request().postDataJSON()).toEqual({task_id:taskId});
    return route.fulfill({json:{id:taskId,cloud_review:true,token_claims:{...claims,submission_id:reportId}}});
  });
  await page.setViewportSize({width:320,height:844});
  await page.goto(studio+"/#setup");
  const parent=page.locator("#service-node-cloud-review");
  await parent.locator(":scope > summary").press("Enter");
  await parent.locator("input[name=task_id]").fill(taskId);
  await parent.getByRole("button",{name:"Check outside access"}).click();
  await expect(parent.locator("#cloud-review-status")).toHaveText("The outside reviewer can read this task.");
  const claimPanel=parent.locator("#cloud-review-claims");
  await claimPanel.locator(":scope > summary").press("Enter");
  await expect(claimPanel).toHaveAttribute("open", "");
  await expect(claimPanel.locator("#cloud-submission-value")).toBeHidden();
  await claimPanel.getByRole("button",{name:"Prepare one report ID"}).click();
  await expect(claimPanel.locator("#cloud-submission-id")).toHaveValue(reportId);
  await expect(claimPanel.locator("#cloud-submission-status")).toBeFocused();
  const actual=JSON.parse(await claimPanel.locator("textarea").inputValue());
  expect(actual).toEqual({...claims,submission_id:reportId});
  await parent.locator("input[name=task_id]").fill("d5acfacb-5ded-412d-822a-b45573d65abc");
  await expect(claimPanel).toBeHidden();
  expect(await pageSize(page)).toEqual([320,320]);
});

test("The signed invitation evidence and captures fit the localized showcase", async ({page}) => {
  for (const [language,url,width] of [["en",defaultSite,1280],["ru",site,390]]) {
    await page.setViewportSize({width,height:844});
    await page.goto(url+"#studio-signed-invitation");
    const panel=page.locator("#studio-signed-invitation");
    const image=panel.getByRole("img");
    await image.scrollIntoViewIfNeeded();
    await expect(image).toHaveAttribute("src",new RegExp("studio-signed-invitation[.]"+language+"[.]png$"));
    await expect.poll(()=>image.evaluate(element=>element.complete && element.naturalWidth>0)).toBe(true);
    await expect(panel.getByRole("link").last()).toHaveAttribute("href",/CLOUD-SIGNED-INVITATION-RESULTS\.json$/);
    expect(await pageSize(page)).toEqual([width,width]);
  }
});

test("Both locales show the verified Bot Node decision and native receipt", async ({page}) => {
  for (const [language,url,width] of [["en",defaultSite,1280],["ru",site,390]]) {
    await page.setViewportSize({width,height:844});
    await page.goto(url+"#studio-outside-review-bot");
    const panel=page.locator("#studio-outside-review-bot");
    const preview=panel.getByRole("img");
    await preview.scrollIntoViewIfNeeded();
    await expect(preview).toHaveAttribute("src",new RegExp("studio-outside-review-bot[.]"+language+"[.]png$"));
    await expect.poll(()=>preview.evaluate(image=>image.complete && image.naturalWidth>0)).toBe(true);
    await expect(panel).toContainText(language==="ru"?"79,844 с":"79.844 s");
    await expect(panel.getByRole("link").last()).toHaveAttribute("href",/OUTSIDE-REVIEW-BOT-RESULTS\.json$/);
    expect(await pageSize(page)).toEqual([width,width]);
  }
});

test("A custom Service Node range stays editable after an overlap and is shown after startup", async ({page}) => {
  const first="10.233.224.0/26";
  const second="10.233.225.0/26";
  const requests=[];
  await page.route("**/api/service-node/status", route=>route.fulfill({json:{configured:false}}));
  await page.route("**/api/service-node/start", route=>{
    const input=route.request().postDataJSON();
    requests.push(input.network_pool);
    if(input.network_pool===first)
      return route.fulfill({status:400,json:{error:"serviceNodeNetworkOverlap"}});
    return route.fulfill({json:{task_mcp:"http://127.0.0.1:31492/mcp",project:"robot-service-aabbccddeeff",
                                network_pool:second,tasks:true,memory:true}});
  });
  await page.setViewportSize({width:320,height:844});
  await page.goto(studio+"/#setup");
  const network=page.locator("#service-node-network-options");
  await network.locator(":scope > summary").press("Enter");
  await network.getByRole("textbox",{name:"Private IPv4 range"}).fill(first);
  const start=page.locator("#service-node-start");
  await start.click();
  const status=page.locator("#service-node-status");
  await expect(status).toContainText("overlaps an existing Docker network");
  await expect(network).toBeVisible();
  await network.getByRole("textbox",{name:"Private IPv4 range"}).fill(second);
  await start.click();
  await expect(status).toHaveText("The task queue and project notes responded.");
  await expect(network).toBeHidden();
  await expect(page.locator("#service-node-network-active")).toContainText(second);
  expect(requests).toEqual([first,second]);
  expect(await pageSize(page)).toEqual([320,320]);
});

test("The showcase explains private coverage and the one-slot result in both languages", async ({page}) => {
  for (const [language,url,width] of [["en",defaultSite,1280],["ru",site,390]]) {
    await page.setViewportSize({width,height:844});
    await page.goto(url + "#cluster-readiness");
    const status=page.locator("#cluster-readiness");
    await expect(status).toContainText(/Vultr/);
    await expect(status).toContainText(/VMware Workstation/);
    await expect(status).toContainText(/Grok Deep/);
    await expect(status.locator("a[href$='GROK-MCP-PHONE-RESULTS.json']")).toBeVisible();
    await expect(status.locator("#review-connector-discovery a[href$='GROK-MCP-DISCOVERY-RESULTS.json']")).toBeVisible();
    await expect(status.getByRole("link").last()).toHaveAttribute("href",
      language==="en"?/CLUSTER-READINESS\.en\.md$/:/CLUSTER-READINESS\.md$/);
    const pair=page.locator("#shared-model-workers");
    await expect(pair).toContainText(language==="en"?"1.465 s":"1,465 с");
    await expect(pair).toContainText(language==="en"?"127.403 s":"127,403 с");
    await expect(pair.getByRole("link").last()).toHaveAttribute("href",/OPENCODE-SHARED-MODEL-RESULTS\.json$/);
    expect(await pageSize(page)).toEqual([width,width]);
  }
});
