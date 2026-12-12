import { expect, test } from "@playwright/test";
import { site } from "./playwright.config.js";

test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

test("Moonward opens from the tour, accepts touch input and saves preferences", async ({ page, request }) => {
  await page.goto(site + "/ru/tour/");
  await page.locator("#beaconline").getByRole("link", { name: "Играть" }).tap();
  await expect(page.getByRole("heading", { name: "Печать Луны" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);

  await page.getByRole("button", { name: "Настройки", exact: true }).first().tap();
  await page.locator("#reduced").check();
  await page.getByRole("button", { name: "Готово" }).tap();
  await page.reload();
  await expect(page.locator("html")).toHaveClass("reduce-motion");
  await page.getByRole("button", { name: "Начать кампанию" }).tap();
  await expect(page.locator("#briefing-title")).toHaveText("Лунная роща");
  await page.locator("#briefing-start").tap();

  const gold = page.locator("#gold");
  const initialGold = Number(await gold.textContent());
  expect(initialGold).toBeGreaterThan(0);
  await page.locator('[data-tower="arc"]').tap();
  await page.locator('[data-slot="1"]').tap();
  await page.locator("#build").tap();
  expect(Number(await gold.textContent())).toBeLessThan(initialGold);
  await page.locator("#next-wave").tap();
  await expect(page.locator("#next-wave")).toBeDisabled();

  await page.getByRole("button", { name: "Пауза", exact: true }).tap();
  await page.locator("#restart").tap();
  await expect(page.locator("#briefing")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.locator("#pause-dialog")).toBeVisible();
  await page.locator("#resume").tap();
  await expect(page.locator("#pause-dialog")).toBeHidden();

  const evidence = await request.get(site + "/play/moonward/evidence.json");
  expect(evidence.ok()).toBe(true);
  expect((await evidence.json()).browser_playtest.report.map(sector => sector.liveBrowserWin)).toEqual([true, true, true]);
});

test("spell targeting ends with a wave and the next pad can be selected", async ({ page }) => {
  await page.clock.install();
  await page.goto(site + "/play/moonward/");
  await page.getByRole("button", { name: "Начать кампанию" }).tap();
  await page.locator("#briefing-start").tap();
  await page.locator('[data-tower="arc"]').tap();
  await page.locator('[data-slot="1"]').tap();
  await page.locator("#build").tap();
  await page.locator('[data-tower="pulse"]').tap();
  await page.locator('[data-slot="3"]').tap();
  await page.locator("#build").tap();
  await page.locator("#speed").tap();
  await page.locator("#speed").tap();
  await page.locator("#next-wave").tap();
  await page.locator("#ability").tap();
  await expect(page.locator("#field")).toHaveClass("aiming");
  await page.clock.runFor(18_000);
  await expect(page.locator("#next-wave")).toHaveText("Начать волну 2");
  await expect(page.locator("#field")).not.toHaveClass("aiming");
  await page.locator('[data-slot="5"]').tap();
  await expect(page.locator('[data-slot="5"]')).toHaveAttribute("aria-pressed", "true");
});
