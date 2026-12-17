// Serve docs/pms-studio/moan-vox over HTTP, then run with Playwright installed.
// Pass the studio URL as the first argument and optionally set CHROMIUM_PATH.
const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH,
    args: ["--enable-unsafe-swiftshader"],
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 1380, height: 840 },
    });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => {
      if (m.type() === "error") errors.push(m.text());
    });
    await page.goto(process.argv[2] || "http://127.0.0.1:8742/");
    await page.waitForTimeout(950);

    const assert = require("node:assert/strict");
    const shot = () => page.locator("#head").screenshot();
    const original = await shot();
    await page.mouse.move(300, 300);
    await page.mouse.down();
    await page.mouse.move(600, 350, { steps: 6 });
    await page.mouse.up();
    const rotated = await shot();
    assert(!rotated.equals(original));
    await page.keyboard.down("Shift");
    await page.mouse.down();
    await page.mouse.move(540, 300);
    await page.mouse.up();
    await page.keyboard.up("Shift");
    assert(!(await shot()).equals(rotated));
    await page.click("#plus");
    assert(!(await shot()).equals(rotated));
    await page.click("#reset");
    await page.click("#layers");
    await page.click("#plus");
    await page.click("#plus");
    await page.click("#plus");
    assert(!(await shot()).equals(original));
    await page.click("#layers");
    await page.click("#reset");
    await page.click("#record");
    await page.waitForSelector("#record.active", { timeout: 5000 });
    await page.click("#sing");
    await page.waitForTimeout(750);
    assert.equal(await page.innerText("#sing"), "Stop");
    assert(!(await shot()).equals(original));
    console.log(await page.innerText("#clock"), await page.innerText("#next"));
    await page.click("#sing");
    const download = page.waitForEvent("download", { timeout: 5000 });
    await page.click("#record");
    const file = await download;
    const bytes = require("fs").statSync(await file.path()).size;
    assert(bytes > 1000);
    console.log("Recorded bytes", bytes);
    await page.fill("#words", "Ah oh ee");
    assert.equal(await page.locator("#tokens button").count(), 3);
    await page.selectOption("#voice", "2");
    await page.selectOption("#style", "1");
    await page.locator("#keyboard button").first().hover();
    await page.mouse.down();
    await page.waitForSelector("#keyboard .active", { timeout: 2000 });
    await page.mouse.up();
    await page.waitForSelector("#keyboard .active", {
      state: "detached",
      timeout: 2000,
    });
    const before = parseInt(
      await page.locator(".dial strong").first().innerText(),
    );
    await page.locator(".dial svg").first().press("ArrowUp");
    assert.equal(
      await page.locator(".dial strong").first().innerText(),
      before + 1 + "%",
    );
    await page.setViewportSize({ width: 390, height: 844 });
    await page.waitForTimeout(400);

    assert.equal(await page.evaluate(() => document.body.scrollWidth), 390);
    assert.deepEqual(errors, []);
    console.log(
      "PASS orbit, zoom, singing, recording, lyrics, keyboard, knobs and mobile width",
    );
  } finally {
    await browser.close();
  }
})();
