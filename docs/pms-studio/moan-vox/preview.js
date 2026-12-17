// Render the same melody as the live worklet, without starting an AudioContext.
const modulePromise = fetch("moan_vox.wasm")
  .then((r) => r.arrayBuffer())
  .then(WebAssembly.compile);
onmessage = async ({ data: { notes, voice, mode, controls, revision } }) => {
  const e = new WebAssembly.Instance(await modulePromise).exports;
  e.vox_init(24000, voice);
  e.vox_set_mode(mode);
  for (const [cc, value] of controls) e.vox_cc(cc, value);
  const samples = [],
    frame = new Float32Array(2048);
  for (const { word, note, duration } of notes) {
    e.vox_note_on(note, 110);
    const raw = new TextEncoder().encode(word).slice(0, 512);
    const ptr = e.vox_text_buf_ptr();
    new Uint8Array(e.memory.buffer, ptr, raw.length).set(raw);
    e.vox_sing_word(ptr, raw.length, duration);
    for (let j = 0; j < Math.round((duration * 24) / 128); j++) {
      e.vox_render(128);
      const block = new Float32Array(e.memory.buffer, e.vox_out_l_ptr(), 128);
      samples.push(block[32]);
      if (samples.length <= 16) frame.set(block, (samples.length - 1) * 128);
    }
    e.vox_note_off(note);
  }
  postMessage({ samples, frame, revision });
};

// Capture steady articulations from the same physical model for inspection
// and for score-driven rendering when the phrase engine returns PCM only.
modulePromise.then((module) => {
  const e = new WebAssembly.Instance(module).exports;
  e.vox_init(48000, 0);
  e.vox_note_on(60, 110);
  const poses = {};
  "aa ae ah ao eh er ey ih iy ow uh uw m n ng l r w y s sh f dh hh z v p t k b d g breath"
    .split(" ")
    .forEach((key, i) => {
      e.vox_set_phoneme(i);
      for (let j = 0; j < 40; j++) e.vox_render(128);
      poses[key] = Array.from(
        new Float32Array(e.memory.buffer, e.vox_tract_profile_ptr(), 16),
      );
    });
  postMessage({ poses });
});
