// Run against the studio HTTP server with its local Connected banks installed.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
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
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("console", (msg) => {
      if (/THREE\.|Shader Error/.test(msg.text())) errors.push(msg.text());
    });
    await page.goto(process.argv[2] || "http://127.0.0.1:8742/");
    await page.waitForSelector('#pose option[value="iy"]', {
      state: "attached",
    });
    assert.equal(await page.inputValue("#style"), "contour");
    await page.selectOption("#example", { label: "so we see you go" });
    await page.selectOption("#style", "follow");
    await page.waitForFunction(
      () => document.querySelector("#engine").textContent === "Follow take",
    );
    await page.fill("#words", "Sing the tune with me");
    assert.equal(await page.inputValue("#style"), "contour");
    assert(await page.isDisabled('#style option[value="follow"]'));
    const stats = await page.evaluate(async () => {
      const { catalog, scoreNotes, render, scoreFrame } =
        await import("./legato.js");
      const poses = new Proxy({}, { get: () => Array(16).fill(0.3) });
      const results = [];
      const phrases = Object.values(catalog.phrases);
      for (
        let i = 0;
        i < Math.max(phrases.length, catalog.voices.length);
        i++
      ) {
        const p = phrases[i % phrases.length];
        const notes = scoreNotes(p.text.split(" ").map((word) => ({ word })));
        const duration = notes.reduce((s, n) => s + n.duration, 160);
        for (let t = 0; t < duration; t += 5) {
          const [i, a] = scoreFrame(notes, t, poses);
          if (!notes[i] || !a.every(Number.isFinite))
            throw Error("Invalid animation frame");
        }
        const voice = results.length % catalog.voices.length;
        const y = await render(notes, voice, p.tension, p.vibrato);
        const rms = Math.sqrt(y.reduce((a, x) => a + x * x, 0) / y.length);
        const peak = y.reduce((a, x) => Math.max(a, Math.abs(x)), 0);
        results.push({ voice, duration, frames: y.length, rms, peak });
      }
      return results;
    });
    assert.equal(new Set(stats.map((s) => s.voice)).size, 25);
    for (const s of stats) {
      assert.equal(s.frames, s.duration * 48);
      assert(s.rms > 0.001 && s.peak <= 1, JSON.stringify(s));
    }
    await page.click("#layers");
    const shapes = new Set();
    for (const sound of ["aa", "iy", "uw", "m", "n", "k"]) {
      await page.selectOption("#pose", sound);
      await page.waitForTimeout(140);
      const image = await page.screenshot({
        clip: { x: 50, y: 200, width: 590, height: 490 },
      });
      shapes.add(
        require("node:crypto").createHash("sha256").update(image).digest("hex"),
      );
    }
    assert.equal(shapes.size, 6);
    const custom = await page.evaluate(async () => {
      const { scoreNotes, render, scoreFrame } = await import("./legato.js");
      const text =
        "Strange skies above me tonight I'm breathing through the storm with you again and again Xyloquill 2026";
      const words = text.split(" ").map((word) => ({ word }));
      const notes = scoreNotes(words);
      const frames = 48 * notes.reduce((sum, n) => sum + n.duration, 160);
      const poses = new Proxy({}, { get: () => Array(16).fill(0.25) });
      const visited = new Set();
      for (let i = 0; i < frames / 48; i += 10) {
        const [idx, shape] = scoreFrame(notes, i, poses);
        visited.add(idx);
        if (!shape.every(Number.isFinite)) throw Error("Non-finite pose");
      }
      const pcm = await render(notes, 1, 0, 0.29);
      if (!pcm.every(Number.isFinite) || pcm.length !== frames)
        throw Error("Incomplete custom render");
      const phrase = scoreNotes([{ word: "Hello" }, { word: "there" }]);
      const variants = [];
      for (const [voice, mode] of [
        [0, 8],
        [3, 8],
        [3, 3],
      ]) {
        const y = await render(phrase, voice, 0.11, 0.27, () => true, mode);
        if (!y.every(Number.isFinite) || !y.some((x) => Math.abs(x) > 0.01))
          throw Error("Silent singer");
        variants.push(y.reduce((total, x) => total + x * x, 0));
      }
      return { frames, words: words.length, visited: visited.size, variants };
    });
    assert.equal(custom.words, custom.visited);
    assert.equal(new Set(custom.variants).size, 3);
    await page.click("#layers");
    await page.selectOption("#pose", "");
    const heads = new Set();
    for (const mode of ["legato", "0"]) {
      await page.selectOption("#style", mode);
      const count = mode === "legato" ? 25 : 29;
      for (let i = 0; i < count; i++) {
        await page.selectOption("#voice", String(i));
        await page.waitForTimeout(100);
        const image = await page.screenshot({
          clip: { x: 38, y: 127, width: 577, height: 532 },
        });
        heads.add(
          require("node:crypto")
            .createHash("sha256")
            .update(image)
            .digest("hex"),
        );
      }
    }
    assert.equal(heads.size, 37);
    assert.equal(
      await page.locator("#voice option:checked").innerText(),
      "Aurelia",
    );
    await page.selectOption("#voice", "bank-2");
    assert.equal(await page.inputValue("#style"), "contour");
    await page.selectOption("#style", "0");
    await page.selectOption("#voice", "12");
    assert.equal(await page.inputValue("#style"), "0");
    assert.equal(
      await page.locator("#voice option:checked").innerText(),
      "Kaelia",
    );
    await page.selectOption("#style", "1");
    assert.equal(await page.inputValue("#voice"), "12");
    await page.click("#layers");
    await page.selectOption("#voice", "23");
    await page.click("#layers");
    await page.click("#sing");
    await page.waitForFunction(() =>
      document.querySelector("#next").textContent.includes("Singing"),
    );
    await page.click("#sing");
    const signatures = await page.evaluate(async () => {
      const module = await WebAssembly.compile(
        await (await fetch("moan_vox.wasm")).arrayBuffer(),
      );
      const result = [];
      for (let i = 12; i <= 28; i++) {
        const e = new WebAssembly.Instance(module).exports;
        e.vox_init(48000, 0);
        e.vox_load_voice(i);
        e.vox_note_on(60, 110);
        e.vox_set_phoneme(0);
        let power = 0;
        for (let j = 0; j < 100; j++) {
          e.vox_render(128);
          for (const x of new Float32Array(
            e.memory.buffer,
            e.vox_out_l_ptr(),
            128,
          ))
            power += x * x;
        }
        if (!Number.isFinite(power) || power < 0.001)
          throw Error("Invalid voice " + i);
        result.push(power);
      }
      return result;
    });
    assert.equal(new Set(signatures).size, 17);

    await page.selectOption("#style", "legato");
    await page.selectOption("#voice", "2");
    await page.fill("#words", "Hello there, I am a voice made of air");
    await page.click("#sing");
    await page.waitForFunction(() =>
      document.querySelector("#next").textContent.includes("Singing"),
    );
    assert.equal(await page.innerText("#engine"), "Tuned Legato");
    await page.click("#sing");
    await page.locator("#keyboard button").nth(12).hover();
    await page.mouse.down();
    await page.waitForSelector("#keyboard .active");
    await page.waitForTimeout(200);
    await page.mouse.up();
    assert.equal(await page.innerText("#engine"), "Tuned Legato");
    await page.selectOption("#style", "phrase");
    assert.equal(await page.inputValue("#voice"), "2");
    await page.selectOption("#example", { label: "we know the way" });
    assert.match(await page.innerText("#engine"), /Legato|Rendering/);
    await page.waitForFunction(
      () => document.querySelector("#engine").textContent === "Phrase Legato",
    );
    await page.route("**/banks/*.bank", (route) => route.abort());
    // A missing bank must stop playback, never trigger another instrument.
    await page.selectOption("#voice", "5");
    await page.fill("#words", "Don't change the singer");
    await page.click("#sing");
    await page.waitForFunction(() =>
      document.querySelector("#engine").textContent.includes("unavailable"),
    );
    assert.equal(await page.innerText("#sing"), "Sing");
    assert.equal(await page.inputValue("#voice"), "5");
    assert.deepEqual(errors, []);
    console.log(
      "PASS",
      stats.length,
      "renders, 25 banks, exact PCM lengths, finite levels, 6 poses, 37 heads, 17 distinct new audio outputs, custom lyrics, and singer retention",
    );
  } finally {
    await browser.close();
  }
})();
