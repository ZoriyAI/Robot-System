import { expect, test } from "@playwright/test";
import { site } from "./playwright.config.js";

// Verify the controls on CI's software renderer without treating its frame time as a performance result.
test.use({
    viewport: { width: 640, height: 360 },
    launchOptions: { args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] },
});

async function finishCountdown(page) {
    await expect(page.locator("#racer")).toHaveAttribute("data-stage", "countdown");
    // The race deliberately discards long frame gaps during the countdown.
    for (let step = 0; step < 16; step++) await page.clock.fastForward(250);
    await expect(page.locator("#racer")).toHaveAttribute("data-stage", "race");
}

test("Dock-17 ships an English race with keyboard controls and a Russian edition", async ({ page }) => {
    test.setTimeout(50000);
    await page.clock.install();
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    const response = await page.goto(site + "/play/dock17/?qa");
    expect(response.status()).toBe(200);
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
    await expect(page.getByRole("heading", { name: "Dock‑17" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Русский" })).toHaveAttribute("href", "ru/");
    await expect(page.getByRole("button", { name: "Race rivals" })).toBeEnabled({ timeout: 12000 });
    await page.getByRole("button", { name: "Controls and sound" }).focus();
    await page.keyboard.press("Space");
    const sound = page.getByRole("checkbox", { name: "Engine and start sounds" });
    await expect(sound).toBeChecked();
    await sound.focus();
    await page.keyboard.press("Space");
    await expect(sound).not.toBeChecked();
    const reduced = page.getByRole("checkbox", { name: "Reduce camera motion" });
    await reduced.focus();
    await page.keyboard.press("Space");
    await expect(reduced).toBeChecked();
    await page.locator("#quality").selectOption("low");
    await page.getByRole("button", { name: "Done" }).focus();
    await page.keyboard.press("Space");
    await page.getByRole("button", { name: "Race rivals" }).focus();
    await page.keyboard.press("Space");
    await expect(page.locator("#starting-grid")).toBeVisible();
    await page.locator("#rivals").selectOption("5");
    await page.locator("#start-rival-race").focus();
    await page.keyboard.press("Space");
    await finishCountdown(page);
    await expect(page.locator("#position")).toHaveText(/^[1-6] \/ 6$/);
    await expect(page.locator("#race-target")).toHaveText(/^(Leader · .+|You are leading)$/);
    await page.keyboard.down("ArrowUp");
    await page.clock.runFor(200);
    await expect.poll(async () => Number(await page.locator("#speed").textContent()), { timeout: 10000 }).toBeGreaterThan(5);
    await page.keyboard.up("ArrowUp");
    await page.keyboard.press("Escape");
    await expect(page.getByRole("button", { name: "Resume" })).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.locator("#racer")).toHaveAttribute("data-stage", "race");
    await page.keyboard.press("Escape");
    await page.locator("#exit-race").click();
    await page.locator("#open-campaign").click();
    const campaign = page.locator("#campaign-panel");
    await expect(campaign.locator("video track")).toHaveAttribute("srclang", "en");
    await campaign.getByRole("button", { name: "Chapters" }).click();
    await expect(campaign.locator('[data-chapter="signal"]')).toBeEnabled();
    await expect(campaign.locator('[data-chapter="relay"]')).toBeDisabled();
    expect(await page.evaluate(() => window.dock17QA)).toBeUndefined();
    expect(errors).toEqual([]);
});

test("Dock-17 calibrates one injected reading and drives with the circular stick", async ({ browser }) => {
    test.setTimeout(50000);
    const context = await browser.newContext({ viewport: { width: 844, height: 390 }, isMobile: true, hasTouch: true });
    try {
        const page = await context.newPage();
        await page.clock.install();
        const errors = [];
        page.on("pageerror", (error) => errors.push(error.message));
        await page.addInitScript(() => {
            Object.defineProperty(screen.orientation, "angle", { value: 90 });
            Object.defineProperty(DeviceOrientationEvent, "requestPermission", {
                value: () => Promise.resolve(navigator.userActivation.isActive ? "granted" : "denied"),
            });
            window.addEventListener("deviceorientation", (event) => {
                if (event.isTrusted) event.stopImmediatePropagation();
            }, true);
        });
        await page.goto(site + "/play/dock17/ru/");
        await expect(page.locator("html")).toHaveAttribute("lang", "ru");
        await expect(page.getByRole("link", { name: "English" })).toHaveAttribute("href", "../");
        await page.locator("#open-settings").tap();
        await page.locator("#touch-layout").selectOption("stick");
        await page.locator("#quality").selectOption("low");
        await page.getByRole("button", { name: "Включить наклон" }).tap();
        await expect(page.locator("#input-message")).toContainText("Калибровка завершится автоматически.");
        await page.evaluate(() => window.dispatchEvent(new DeviceOrientationEvent("deviceorientation",
            { beta: 0, gamma: -45, alpha: 0 })));
        await page.clock.fastForward(700);
        await expect(page.locator("#input-message")).toContainText("Наклон готов.", { timeout: 10000 });
        await page.getByRole("button", { name: "Готово" }).tap();
        await page.getByRole("button", { name: "Заезд на время" }).tap();
        await finishCountdown(page);
        const stick = page.locator("[data-virtual-stick]");
        await expect(stick).toBeVisible({ timeout: 18000 });
        const bounds = await stick.boundingBox();
        expect(bounds.width).toBeGreaterThanOrEqual(112);
        for (const name of ["Тормоз", "Форсаж"]) {
            const button = await page.getByRole("button", { name }).boundingBox();
            expect(button.width).toBeGreaterThanOrEqual(68);
            expect(button.height).toBeGreaterThanOrEqual(66);
        }
        const cdp = await context.newCDPSession(page);
        const x = bounds.x + bounds.width * .5;
        await cdp.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{
            x, y: bounds.y + bounds.height * .5,
        }] });
        await expect(stick).toHaveClass(/is-held/);
        await cdp.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: [{
            x, y: bounds.y + bounds.height * .12,
        }] });
        await page.clock.runFor(200);
        await expect.poll(async () => Number(await page.locator("#speed").textContent()), { timeout: 10000 }).toBeGreaterThan(5);
        await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
        await expect(stick).not.toHaveClass(/is-held/);
        expect(errors).toEqual([]);
    } finally {
        await context.close();
    }
});
