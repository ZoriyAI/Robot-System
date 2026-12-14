import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { site } from "./playwright.config.js";

const receipt = JSON.parse(readFileSync(new URL("../../docs/CLUSTER-NODE32-RESULTS.json", import.meta.url), "utf8"));
const releases = JSON.parse(readFileSync(new URL("../../docs/RELEASE-PERFORMANCE.json", import.meta.url), "utf8"));
const version = releases.releases.at(-1).tag;

for (const [language, prefix, alternate, image] of [
  ["en", "", "/ru/tour/", "cluster-node32.en.png"],
  ["ru", "/ru", "/tour/", "cluster-node32.ru.png"],
]) {
  test(`the ${language} tour fits the 320px first screen and links to its localized proof`, async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 640 });
    const images = [];
    page.on("request", request => {
      if (request.resourceType() === "image") images.push(request.url());
    });
    await page.goto(site + prefix + "/");
    await page.locator(".hero-links").getByRole("link", { name: language === "ru" ? "Краткий тур" : "Guided tour" }).click();
    await expect(page.locator("html")).toHaveAttribute("lang", language);
    const hero = page.locator(".hero");
    const screenshot = hero.locator("img");
    await expect(screenshot).toHaveAttribute("src", new RegExp(image.replaceAll(".", "\\.") + "$"));
    await expect(screenshot).toBeInViewport({ ratio: 0.55 });
    await expect(hero.locator(".button")).toBeInViewport({ ratio: 1 });
    await expect(hero.locator(".button")).toHaveAttribute("href",
      "https://github.com/ZoriyAI/Robot-System/releases/download/" + version + "/Viewfinder-Studio-linux-x86_64.zip");
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
    await expect(page.locator(".scenario-card")).toHaveCount(4);
    const stage = page.locator("#cluster details").nth(2);
    await stage.locator("summary").focus();
    await page.keyboard.press("Enter");
    await expect(stage).toHaveAttribute("open", "");
    await expect(page.locator(".cluster-node.active")).toHaveCount(3);
    await expect(page.locator("#cluster figcaption")).toContainText(
      receipt.node.transfer_seconds.toFixed(3).replace(".", language === "ru" ? "," : "."));
    await expect(page.locator("#cluster a[href$='CLUSTER-NODE32-RESULTS.json']")).toHaveCount(1);
    expect(images.some(url => url.endsWith(".gif"))).toBe(false);
    await page.locator("nav a[href='#cluster']").click();
    await expect(page.locator("[data-language-switch]")).toHaveAttribute("href", site + alternate + "#cluster");
    await page.locator("#cluster a[href='#agent-team']").click();
    const team = page.locator("#agent-team");
    await expect(team.getByRole("heading", { level: 3 })).toHaveCount(2);
    await expect(team.locator("a[href='../#shared-model-workers']")).toBeVisible();
    await expect(team.locator("a[href='../#review-connector-discovery']")).toBeVisible();
    await expect(page.locator("[data-language-switch]")).toHaveAttribute("href", site + alternate + "#agent-team");
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  });
}

test("the tour respects reduced motion and keeps native stages with scripts disabled", async ({ browser, page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto(site + "/ru/tour/");
  const toggle = page.locator("#motion-toggle");
  await expect(toggle).toBeDisabled();
  await expect(toggle).toHaveAttribute("aria-pressed", "true");
  await expect(toggle).toHaveText("Уменьшить анимацию");
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await expect(toggle).toBeEnabled();
  await toggle.click();
  await expect(page.locator("html")).toHaveClass("reduce-motion");
  expect(await page.locator(".cluster-node").first().evaluate(node => getComputedStyle(node).transitionDuration)).toBe("0s");
  const context = await browser.newContext({ javaScriptEnabled: false });
  try {
    const noScript = await context.newPage();
    await noScript.goto(site + "/tour/");
    const details = noScript.locator(".cluster-steps details").last();
    await details.locator("summary").press("Space");
    await expect(details).toHaveAttribute("open", "");
    await expect(details).toContainText("HTTP 429");
    await expect(noScript.locator("#motion-toggle")).toBeHidden();
  } finally {
    await context.close();
  }
});
