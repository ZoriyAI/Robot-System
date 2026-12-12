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
  await buildTower(page, 1, "arc");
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
  await buildTower(page, 1, "arc");
  await buildTower(page, 3, "pulse");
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

test("three hero roles can be selected and a warrior moves on the map using touch", async ({ page }) => {
  await page.clock.install();
  await page.goto(site + "/play/moonward/");
  for (const kind of ["warrior", "mira", "archer"]) {
    const hero = page.locator('[data-hero="' + kind + '"]');
    await expect(hero).toBeEnabled();
    await expect.poll(() => hero.locator("img").evaluate(image => image.naturalWidth)).toBeGreaterThan(0);
    await hero.tap();
    await expect(hero).toHaveAttribute("aria-pressed", "true");
  }
  await page.locator('[data-hero="warrior"]').tap();
  await page.reload();
  await expect(page.locator('[data-hero="warrior"]')).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: "Начать кампанию" }).tap();
  await page.locator("#briefing-start").tap();
  await expect(page.locator("#operator-name")).toHaveText("Радан");
  await expect(page.locator("#ability")).toHaveText("Лунный топот");
  const map = page.locator("#board");
  await page.locator("#move-hero").tap();
  await map.scrollIntoViewIfNeeded();
  const bounds = await map.boundingBox();
  await page.touchscreen.tap(bounds.x + bounds.width * .14, bounds.y + bounds.height * .75);
  await expect(page.locator("#hero-status")).toHaveText("В движении");
  await page.clock.runFor(4_800);
  await expect(page.locator("#hero-status")).toHaveText("На позиции");
  await map.press("ArrowRight");
  await expect(page.locator("#hero-status")).toHaveText("В движении");
  await page.clock.runFor(500);
  await page.locator("#next-wave").tap();
  await page.locator("#move-hero").tap();
  await map.scrollIntoViewIfNeeded();
  const battleMap = await map.boundingBox();
  await page.touchscreen.tap(battleMap.x + battleMap.width * .71, battleMap.y + battleMap.height * .76);
  await expect(page.locator("#hero-status")).toHaveText("В движении");
  await expect(page.locator("#next-wave")).toHaveText("Отбиваем волну");
});

test("a pre-heroes campaign save can spend earned XP and retain upgrades on reload", async ({ page }) => {
  await page.goto(site + "/play/moonward/");
  await page.evaluate(() => localStorage.setItem("moonward-campaign-v1", JSON.stringify({
    cleared: 1, best: [16, 0, 0], xp: 36, hero: "ivo", music: false
  })));
  await page.reload();
  await expect(page.locator('[data-hero="ivo"]')).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator("#hero-progress")).toContainText("36 XP");
  await page.locator("#talent-weapon").tap();
  await expect(page.locator("#hero-progress")).toContainText("24 XP");
  await page.locator("#talent-skill").tap();
  await expect(page.locator("#hero-progress")).toContainText("8 XP");
  await page.reload();
  await expect(page.locator("#campaign-progress")).toHaveText("Пройдено 1 из 3");
  await expect(page.locator("#talent-weapon")).toContainText("1/3");
  await expect(page.locator("#talent-skill")).toContainText("1/3");
  await expect(page.locator("#talent-skill")).toBeDisabled();
});

test("enemy bounty pays for a tower upgrade before the wave finishes", async ({ page }) => {
  await page.clock.install();
  await page.goto(site + "/play/moonward/");
  await page.getByRole("button", { name: "Начать кампанию" }).tap();
  await page.locator("#briefing-start").tap();

  await buildTower(page, 1, "arc");
  await buildTower(page, 3, "pulse");
  await page.locator('[data-slot="3"]').tap();
  const gold = page.locator("#gold");
  await expect(gold).toHaveText("55");
  await expect(page.locator("#wave-preview")).toContainText("Теневые волки ×6");
  await expect(page.locator("#wave-preview")).toContainText("До 72");
  await expect(page.locator("#build")).toBeDisabled();
  await page.locator("#close-tower").tap();
  await page.locator("#next-wave").tap();
  await expect(page.locator("#wave-preview")).toBeHidden();
  await page.locator('[data-slot="3"]').tap();

  for (let tick = 0; tick < 24 && await page.locator("#build").isDisabled(); tick++) {
    await page.clock.runFor(300);
  }
  const credited = Number(await gold.textContent());
  expect(credited).toBeGreaterThan(55);
  await expect(page.locator("#next-wave")).toHaveText("Отбиваем волну");
  await page.locator("#build").tap();
  expect(Number(await gold.textContent())).toBeLessThan(credited);
  await expect(page.locator('[data-slot="3"]')).toHaveAccessibleName(/уровень 2/);
});

async function touchInView(page, locator) {
  await expect(locator).toBeInViewport({ ratio: 1 });
  const box = await locator.boundingBox();
  await page.touchscreen.tap(box.x + box.width / 2, box.y + box.height / 2);
}

async function buildTower(page, pad, kind) {
  const tile = page.locator('[data-slot="' + pad + '"]');
  await touchInView(page, tile);
  await expect(tile).toHaveAttribute("aria-expanded", "true");
  const menu = page.locator("#tower-menu");
  await expect(menu).toBeInViewport({ ratio: 1 });
  await touchInView(page, menu.locator('[data-tower="' + kind + '"]'));
  await expect(tile).toHaveAttribute("data-level", "1");
  await expect(menu).toBeHidden();
}

for (const [width, height] of [[320, 640], [390, 844]]) {
  test(`the anchored tower menu builds and recycles upgrades on a ${width}px phone`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.clock.install();
    await page.goto(site + "/play/moonward/");
    await page.getByRole("button", { name: "Начать кампанию" }).tap();
    await page.locator("#briefing-start").tap();

    const build = page.locator("#build");
    const gold = page.locator("#gold");
    const archer = page.locator('[data-slot="3"]');
    const wave = page.locator("#next-wave");
    const menu = page.locator("#tower-menu");
    await expect(menu).toBeHidden();
    for (const target of ["#board", "#move-hero", "#ability", "#next-wave", "#pause"])
      await expect(page.locator(target)).toBeInViewport({ ratio: 1 });
    await buildTower(page, 1, "arc");
    await buildTower(page, 3, "pulse");
    await touchInView(page, page.locator("#move-hero"));
    await expect(page.locator("#move-hero")).toHaveAttribute("aria-pressed", "true");
    await touchInView(page, archer);
    await expect(archer).toHaveAttribute("aria-expanded", "true");
    await expect(page.locator("#move-hero")).toHaveAttribute("aria-pressed", "false");
    await expect(build).toBeInViewport({ ratio: 1 });
    await expect(build).toHaveText("Усилить до 2 · 64 ◈");
    await expect(build).toBeDisabled();
    await expect(page.locator("#tower-gold-status")).toHaveText("Не хватает 9 ◈. Золото дают враги.");
    const tileBox = await archer.boundingBox();
    const menuBox = await menu.boundingBox();
    expect(Math.min(Math.abs(menuBox.y - tileBox.y - tileBox.height),
      Math.abs(tileBox.y - menuBox.y - menuBox.height))).toBeLessThan(10);
    expect(menuBox.x).toBeLessThan(tileBox.x + tileBox.width);
    expect(menuBox.x + menuBox.width).toBeGreaterThan(tileBox.x);
    await touchInView(page, page.locator("#close-tower"));

    await touchInView(page, wave);
    await touchInView(page, page.locator("#ability"));
    await expect(page.locator("#ability")).toHaveAttribute("aria-pressed", "true");
    await touchInView(page, archer);
    await expect(page.locator("#ability")).toHaveAttribute("aria-pressed", "false");
    await earnGold();
    await expect(archer).toHaveClass(/upgrade-ready/);
    const before = Number(await gold.textContent());
    await touchInView(page, build);
    await expect(archer).toHaveAttribute("data-level", "2");
    expect(Number(await gold.textContent())).toBeLessThan(before);

    await page.clock.runFor(18_000);
    await expect(wave).toHaveText("Начать волну 2");
    await touchInView(page, page.locator("#close-tower"));
    await touchInView(page, wave);
    await touchInView(page, archer);
    await earnGold();
    await touchInView(page, build);
    await expect(archer).toHaveAttribute("data-level", "3");
    await expect(build).toBeDisabled();

    const downgrade = page.locator("#downgrade");
    const refund = Number((await downgrade.textContent()).match(/\+(\d+)/)[1]);
    const priorGold = Number(await gold.textContent());
    await touchInView(page, downgrade);
    await expect(archer).toHaveAttribute("data-level", "2");
    await expect(gold).toHaveText(String(priorGold + refund));
    await touchInView(page, page.locator("#sell"));
    await expect(archer).toHaveAttribute("data-level", "");
    await expect(menu).toBeHidden();
    await touchInView(page, archer);
    await expect(menu.locator("[data-tower]")).toHaveCount(4);
    await touchInView(page, page.locator("#mission-title"));
    await expect(menu).toBeHidden();

    async function earnGold() {
      for (let step = 0; step < 30 && await build.isDisabled(); step++) await page.clock.runFor(250);
      await expect(wave).toHaveText("Отбиваем волну");
      await expect(build).toBeEnabled();
    }
  });
}

test("desktop keyboard opens and dismisses the pad menu, and touch can reach edge pads", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(site + "/play/moonward/");
  await page.getByRole("button", { name: "Начать кампанию" }).click();
  await page.locator("#briefing-start").click();
  const pad = page.locator('[data-slot="0"]');
  const menu = page.locator("#tower-menu");
  await pad.press("Enter");
  await expect(menu).toBeFocused();
  await expect(menu).toBeInViewport({ ratio: 1 });
  await page.keyboard.press("Escape");
  await expect(menu).toBeHidden();
  await expect(pad).toBeFocused();

  await page.setViewportSize({ width: 320, height: 640 });
  for (const tile of await page.locator("[data-slot]").all()) {
    await touchInView(page, tile);
    await expect(menu).toBeInViewport({ ratio: 1 });
    await expect(tile).toHaveAttribute("aria-expanded", "true");
    await touchInView(page, page.locator("#close-tower"));
  }
});

test("phone landscape keeps the field and combat controls in the same viewport", async ({ page }) => {
  await page.setViewportSize({ width: 844, height: 390 });
  await page.goto(site + "/play/moonward/");
  await page.getByRole("button", { name: "Начать кампанию" }).tap();
  await page.locator("#briefing-start").tap();
  for (const target of ["#board", "#gold", "#move-hero", "#ability", "#next-wave", "#pause"])
    await expect(page.locator(target)).toBeInViewport({ ratio: 1 });
  await buildTower(page, 1, "arc");
  await touchInView(page, page.locator("#next-wave"));
  await expect(page.locator("#next-wave")).toHaveText("Отбиваем волну");
});
