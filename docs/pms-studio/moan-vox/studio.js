import { ensemble } from "./ensemble.js";
import * as legato from "./legato.js";
import { mountHead } from "./head.js";
const $ = (id) => document.getElementById(id);
document
  .querySelectorAll("svg:not([viewBox])")
  .forEach((s) => s.setAttribute("viewBox", "0 0 24 24"));
let draw = () => {},
  profile = null;
mountHead($("head"))
  .then((fn) => (draw = fn))
  .catch((err) => {
    $("hint").textContent = "3D view unavailable · Check WebGL 2 support";
    console.error(err);
  });
$("expand").onclick = () => $("head").parentNode.classList.toggle("full");
window.addEventListener("keydown", (e) => {
  if (e.key === "Escape") $("head").parentNode.classList.remove("full");
});
const voices = [
  "Soprano Pop",
  "Alto Soul",
  "Tenor Rock",
  "Baritone Crooner",
  "Bass Choir",
  "Anime Soprano",
  "Opera Diva",
  "Whisper ASMR",
  "Choir Ensemble",
  "Rap / Chant",
  "Falsetto Ethereal",
  "Chimera Hybrid",
];
const modes = [
  "Natural",
  "Power",
  "Soft",
  "Bright",
  "Airy",
  "Dark",
  "Opera",
  "Growl",
];
let tuned = false,
  poses = {},
  take = null,
  player = null,
  audioStart = 0,
  revision = 0;
const singer = () => +$("voice").value;
const bankModes = new Map([
  ["contour", [12, "Contour"]],
  ["follow", [11, "Follow take"]],
  ["phrase", [3, "Phrase Legato"]],
  ["legato", [8, "Tuned Legato"]],
]);
const useBanks = () => bankModes.has($("style").value);
const legatoName = () => bankModes.get($("style").value)[1];
const renderMode = () => bankModes.get($("style").value)[0];
const voice = () => (useBanks() ? legato.physicalVoices[singer()] : singer());
const mode = () => (useBanks() ? 0 : +$("style").value);
function fillVoices() {
  const previous = $("voice").value;
  const sameList = useBanks() === ($("voice").dataset.banks === "true");
  $("voice").dataset.banks = String(useBanks());
  $("voice").replaceChildren();
  function group(label, names, value) {
    const group = document.createElement("optgroup");
    group.label = label;
    names.forEach((name, i) => group.append(new Option(name, value(i))));
    $("voice").append(group);
  }
  if (useBanks()) group("Connected singers", legato.names, (i) => i);
  else group("Physical presets", voices, (i) => i);
  if (!useBanks() || legato.names.length <= 8)
    group(
      "Physical singers",
      ensemble.map((c) => c.name),
      (i) => voices.length + i,
    );
  if (!useBanks() && legato.catalog)
    group("Connected singers", legato.names, (i) => "bank-" + i);
  if (sameList && previous !== "") $("voice").value = previous;
}
if (legato.catalog) {
  for (const [key, [, name]] of bankModes)
    $("style").add(
      new Option(key === "follow" ? name + " · presets" : name, key),
    );
  for (const p of Object.values(legato.catalog.phrases))
    $("example").add(new Option(p.text, p.text));
} else $("example").parentElement.hidden = true;
modes.forEach((v, i) => $("style").add(new Option(v, i)));
fillVoices();
$("example").onchange = () => {
  if (!$("example").value) return;
  $("words").value = $("example").value;
  $("example").value = "";
  if (!useBanks() && singer() < voices.length) {
    $("style").value = "contour";
    fillVoices();
  }
  const preset = Object.values(legato.catalog.phrases).find(
    (p) => p.text === $("words").value,
  );
  setDial[0]((preset.vibrato * 100) / 0.6);
  setDial[3]((preset.tension + 0.5) * 100);
  releaseAll();
  phrase();
  configure();
};
$("pose").onchange = () => {
  releaseAll();
  stop();
};
let ctx, node, ready, analyser, gain, destination, recorder;
let muted = false,
  playing = false,
  loop = false,
  position = 0,
  selected = 0,
  octave = 3,
  notes = [],
  timer,
  started;
const held = new Map();
const post = (msg) => node?.port.postMessage(msg);
function volume() {
  $("volume").style.setProperty(
    "--level",
    (muted ? 0 : $("volume").value) + "%",
  );
  if (gain)
    gain.gain.setTargetAtTime(
      muted ? 0 : $("volume").value / 100,
      ctx.currentTime,
      0.012,
    );
  $("mute").setAttribute("aria-pressed", muted);
}
$("mute").onclick = () => {
  muted = !muted;
  volume();
};
$("volume").oninput = () => {
  muted = false;
  volume();
};
function setup() {
  if (ready) {
    ctx.resume();
    return ready;
  }
  ctx = new AudioContext();
  gain = ctx.createGain();
  analyser = ctx.createAnalyser();
  destination = ctx.createMediaStreamDestination();
  analyser.connect(gain);
  gain.connect(ctx.destination);
  gain.connect(destination);
  volume();
  ready = (async () => {
    await ctx.audioWorklet.addModule("vox-worklet.js");
    node = new AudioWorkletNode(ctx, "vox-rt-processor", {
      numberOfInputs: 0,
      outputChannelCount: [2],
    });
    node.connect(analyser);
    const wasmBytes = await (await fetch("moan_vox.wasm")).arrayBuffer();
    await new Promise((resolve, reject) => {
      node.port.onmessage = ({ data }) => {
        if (data.type === "ready") resolve();
        if (data.type === "error") reject(Error(data.message));
        if (data.type === "tract" && !tuned && (playing || held.size))
          profile = data.profile;
      };
      post({ type: "init", voiceIdx: voice(), wasmBytes });
    });
    configure();
  })().catch((error) => {
    $("hint").textContent = "Audio unavailable · Reload to retry";
    stop();
    throw error;
  });
  return ready;
}
function configure() {
  post({ type: "loadVoice", voiceIdx: voice() });
  post({ type: "setMode", modeIdx: mode() });
  for (const [cc, val] of controls()) post({ type: "cc", cc, val });
}
const dials = [
  ["Vibrato", "#88e794", 1, 0, 100, 45, "%"],
  ["Rate", "#ffa156", 76, 35, 85, 56, " Hz"],
  ["Breath", "#ff72c1", 15, 0, 100, 16, "%"],
  ["Tension", "#acd0ff", 14, 0, 100, 61, "%"],
];
const values = dials.map((d) => d[5]);
const setDial = [];
const controls = () =>
  dials.map(([, , cc, min, max], i) => [
    cc,
    Math.round((127 * (values[i] - min)) / (max - min)),
  ]);
const preview = new Worker("preview.js");
let pending,
  wave = [],
  spectrum = [],
  dirty = true;
function prepareTake() {
  if (take) return take;
  const id = revision,
    session = generation;
  $("engine").textContent = "Rendering…";
  take = legato
    .render(
      notes,
      singer(),
      values[3] / 100 - 0.5,
      values[0] * 0.006,
      () => id === revision || (generation === session && playing),
      renderMode(),
    )
    .then((y) => {
      if (id === revision && y) {
        const samples = [];
        for (let i = 0; i < y.length; i += 128) samples.push(y[i]);
        const center = Math.floor(y.length * 0.19);
        paintPreview({
          samples,
          frame: Float32Array.from(
            { length: 2048 },
            (_, i) => y[center + i * 2],
          ),
        });
        $("engine").textContent = legatoName();
      }
      return y;
    })
    .catch((err) => {
      if (id === revision) {
        take = null;
        $("engine").textContent = "Singer unavailable · retry";
        $("engine").title = String(err);
        console.warn(err);
      }
      return null;
    });
  return take;
}
function refresh() {
  revision++;
  take = null;
  clearTimeout(pending);
  pending = setTimeout(
    () => {
      if (tuned && !notes.length) {
        wave = [];
        spectrum = [];
        dirty = true;
        return;
      }
      if (tuned) prepareTake();
      else
        preview.postMessage({
          notes,
          voice: voice(),
          mode: mode(),
          controls: controls(),
          revision,
        });
    },
    tuned ? 360 : 120,
  );
}
preview.onmessage = ({ data }) => {
  if (data.poses) {
    poses = data.poses;
    const labels =
      "ɑ æ ʌ ɔ ɛ ɝ eɪ ɪ i oʊ ʊ u m n ŋ l ɹ w j s ʃ f θ h z v p t k b d ɡ".split(
        " ",
      );
    Object.keys(poses).forEach((p, i) =>
      $("pose").add(
        new Option(labels[i] ? "/" + labels[i] + "/" : "Breath", p),
      ),
    );
  } else if (!tuned && data.revision === revision) paintPreview(data);
};
function paintPreview(data) {
  wave = data.samples;
  // Windowed DFT for the initial, unplayed phrase.
  spectrum = Array.from({ length: 520 }, (_, k) => {
    let x = 0,
      y = 0;
    for (let j = 0; j < data.frame.length; j++) {
      const angle = (2 * Math.PI * j) / data.frame.length;
      const sample = data.frame[j] * (0.5 - 0.5 * Math.cos(angle));
      x += sample * Math.cos(angle * k);
      y += sample * Math.sin(angle * k);
    }
    return 20 * Math.log10(Math.hypot(x, y) / 512 + 1e-7);
  });
  dirty = true;
}
dials.forEach(([name, color, cc, min, max, initial, unit], i) => {
  const box = document.createElement("div");
  box.className = "dial";
  box.style.setProperty("--c", color);
  box.innerHTML =
    name +
    '<svg role="slider" tabindex="0" viewBox="0 0 80 80" aria-label="' +
    name +
    '" aria-valuemin="' +
    min +
    '" aria-valuemax="' +
    max +
    '"><circle cx="40" cy="40" r="35" pathLength="360" transform="rotate(135 40 40)" stroke="#393b40" stroke-width="3" stroke-dasharray="270 360"/><circle class="arc" cx="40" cy="40" r="35" pathLength="360" transform="rotate(135 40 40)" stroke="var(--c)" stroke-width="3"/><path d="M40 16v12" stroke="#fff7dd" stroke-width="2.6"/></svg><strong></strong>';
  $("knobs").append(box);
  const svg = box.querySelector("svg");
  function set(v) {
    values[i] = Math.min(max, Math.max(min, Math.round(v)));
    const t = (values[i] - min) / (max - min);
    svg.setAttribute("aria-valuenow", values[i]);
    svg
      .querySelector(".arc")
      .setAttribute("stroke-dasharray", 270 * t + " 360");
    svg.lastElementChild.setAttribute(
      "transform",
      "rotate(" + (-135 + t * 270) + " 40 40)",
    );
    box.querySelector("strong").textContent =
      (cc === 76 ? (values[i] / 10).toFixed(1) : values[i]) + unit;
    post({ type: "cc", cc, val: controls()[i][1] });
    if (!tuned || i === 0 || i === 3) refresh();
  }
  setDial.push(set);
  set(initial);
  svg.onpointerdown = (e) => {
    svg.setPointerCapture(e.pointerId);
    const y = e.clientY,
      start = values[i];
    svg.onpointermove = (ev) =>
      set(start + ((y - ev.clientY) * (max - min)) / 135);
  };
  svg.onlostpointercapture = () => (svg.onpointermove = null);
  svg.onkeydown = (e) => {
    if (e.key.startsWith("Arrow")) {
      e.preventDefault();
      set(values[i] + (["ArrowUp", "ArrowRight"].includes(e.key) ? 1 : -1));
    }
  };
  svg.ondblclick = () => set(initial);
  $("defaults").addEventListener("click", () => set(initial));
});

function updateSelection() {
  const tokens = $("tokens");
  tokens.querySelector(".current")?.classList.remove("current");
  const current = tokens.children[selected];
  if (current) {
    current.classList.add("current");
    if (
      current.offsetLeft + current.offsetWidth >
        tokens.scrollLeft + tokens.clientWidth ||
      current.offsetLeft < tokens.scrollLeft
    )
      tokens.scrollLeft = current.offsetLeft - 32;
  }
  $("next").textContent = notes.length
    ? (playing ? "Singing · " : "Next · ") + notes[selected].word
    : "";
  dirty = true;
}
function phrase() {
  stop();
  releaseAll();
  const tokens = $("tokens");
  tokens.replaceChildren();
  selected = 0;
  const words =
    $("words").value.match(/[\p{L}\p{N}]+(?:[’'][\p{L}\p{N}]+)*/gu) || [];
  const tune = [0, 4, 7, 5, 4, 9, 7, 4, 0];
  const base =
    ensemble[voice() - voices.length]?.pitch ??
    [60, 57, 48, 45, 40, 64, 60, 57, 55, 48, 62, 55][voice()];
  notes = words.map((word, i) => {
    const btn = document.createElement("button");
    btn.textContent = word;
    btn.onclick = () => {
      stop();
      selected = i;
      updateSelection();
      start(i, true);
    };
    tokens.append(btn);
    return {
      word,
      note: base + tune[i % tune.length],
      duration: 310 + Math.min(word.length, 8) * 58,
    };
  });
  const score = useBanks() && legato.scoreNotes(notes);
  const follow = $("style").querySelector('[value="follow"]');
  if (follow) {
    follow.disabled = !legato.preset(words);
    if (follow.disabled && follow.selected) $("style").value = "contour";
  }
  tuned = useBanks();
  if (score) notes = score;
  $("engine").textContent = tuned ? legatoName() : "Physical";
  $("engine").title =
    $("style").value === "follow"
      ? "Resynthesis driven by pitch, dynamics and tone from this example's original take."
      : tuned
        ? "48 kHz · English lyrics. Rate and breath apply in physical voice modes."
        : "Physical vocal synthesis";
  document
    .querySelectorAll(".dial")
    .forEach(
      (el, i) =>
        (el.title =
          tuned && (i === 1 || i === 2) ? "Physical voice modes only" : ""),
    );
  updateSelection();
  refresh();
}
$("words").oninput = phrase;
for (const [id, step] of [
  ["prevMode", -1],
  ["nextMode", 1],
]) {
  $(id).onclick = () => {
    const menu = $("style");
    const options = Array.from(menu.options).filter((o) => !o.disabled);
    const i = options.indexOf(menu.selectedOptions[0]);
    menu.value = options[(i + step + options.length) % options.length].value;
    menu.dispatchEvent(new Event("change", { bubbles: true }));
  };
}
$("style").onchange = () => {
  fillVoices();
  $("voice").onchange();
};
$("voice").onchange = () => {
  // The new singers have individual physical models. Enter Natural explicitly
  // on selection and keep that singer for all subsequent lyric edits.
  const value = $("voice").value;
  const bank = value.startsWith("bank-");
  if (bank || (useBanks() && Number(value) >= legato.names.length)) {
    $("style").value = bank ? "contour" : "0";
    fillVoices();
    $("voice").value = bank ? value.slice(5) : value;
  }
  releaseAll();
  phrase();
  configure();
};
$("clear").onclick = () => {
  $("words").value = "";
  phrase();
  $("words").focus();
};
$("loop").onclick = () => {
  loop = !loop;
  $("loop").setAttribute("aria-pressed", loop);
};
function singNote({ word, note, duration }) {
  post({ type: "noteOn", note, vel: 110 });
  if (word)
    post({
      type: "singWord",
      bytes: new TextEncoder().encode(word),
      durMs: duration,
    });
  else post({ type: "setPhoneme", idx: 0 });
}
let generation = 0;
function stop() {
  generation++;
  if (player) {
    player.onended = null;
    player.stop();
    player.disconnect();
    player = null;
  }
  clearTimeout(timer);
  if (playing) {
    post({ type: "panic" });
    playing = false;
    profile = null;
    highlight();
  }
  $("sing").classList.remove("playing");
  $("sing").lastElementChild.textContent = "Sing";
  $("sing").querySelector("path").setAttribute("d", "M6 4l13 8-13 8z");
  position = 0;
  selected = 0;
  updateSelection();
}
async function start(index = 0, solo = false) {
  if (!notes.length) {
    $("words").focus();
    return;
  }
  releaseAll();
  const session = ++generation;
  started = null;
  playing = true;
  $("pose").value = "";
  $("sing").classList.add("playing");
  $("sing").lastElementChild.textContent = "Stop";
  $("sing").querySelector("path").setAttribute("d", "M5 5h14v14H5z");
  await setup();
  if (generation !== session) return;
  if (tuned) {
    const y = await prepareTake();
    if (generation !== session) return;
    if (!y) {
      stop();
      return;
    }
    const buffer = ctx.createBuffer(1, y.length, 48000);
    buffer.copyToChannel(y, 0);
    player = ctx.createBufferSource();
    player.buffer = buffer;
    player.connect(analyser);
    const { offset, length } = solo
      ? wordRange(index)
      : { offset: 0, length: buffer.duration * 1000 };
    audioStart = ctx.currentTime - offset / 1000;
    player.onended = () => {
      if (generation !== session) return;
      player.disconnect();
      player = null;
      if (loop && !solo) start();
      else stop();
    };
    player.start(0, offset / 1000, length / 1000);
    return;
  }
  function step() {
    if (!playing || generation !== session) return;
    selected = index;
    const n = notes[index];
    started = performance.now();
    singNote(n);
    updateSelection();
    highlight();
    timer = setTimeout(() => {
      post({ type: "noteOff", note: n.note });
      if (solo || (++index === notes.length && !loop)) return stop();
      index %= notes.length;
      step();
    }, n.duration);
  }
  step();
}
$("sing").onclick = () => (playing ? stop() : start());
$("record").onclick = async () => {
  if (recorder?.state === "recording") {
    recorder.stop();
    return;
  }
  await setup();
  const chunks = [];
  recorder = new MediaRecorder(destination.stream);
  recorder.ondataavailable = (e) => chunks.push(e.data);
  recorder.onstop = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(chunks, { type: recorder.mimeType }));
    a.download =
      "Moan-Vox." + (recorder.mimeType.includes("mp4") ? "mp4" : "webm");
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
    $("record").classList.remove("active");
    $("record").lastElementChild.textContent = "Record";
  };
  recorder.start();
  $("record").classList.add("active");
  $("record").lastElementChild.textContent = "Save";
};
function highlight() {
  for (const key of $("keyboard").children) {
    const midi = +key.dataset.note;
    key.classList.toggle(
      "active",
      held.has(midi) || (playing && notes[selected]?.note === midi),
    );
  }
}
async function press(note) {
  if (playing) stop();
  $("pose").value = "";
  if (held.has(note)) return;
  const n = {
    ...notes[selected],
    original: notes[selected],
    index: selected,
    note,
  };
  held.set(note, n);
  highlight();
  if (notes.length) {
    selected = (selected + 1) % notes.length;
    updateSelection();
  }
  await setup();
  if (held.get(note) !== n) return;
  if (!tuned) {
    singNote(n);
    return;
  }
  // Audition the rendered word, or a sung vowel if the editor is empty.
  const y = n.original
    ? await prepareTake()
    : await legato
        .render(
          [{ c: "hh", v: "aa", note: 60, duration: 850 }],
          singer(),
          values[3] / 100 - 0.5,
          values[0] * 0.006,
          () => true,
          renderMode(),
        )
        .catch(() => {
          $("engine").textContent = "Singer unavailable · retry";
          return null;
        });
  if (!y || held.get(note) !== n) return;
  const { offset, length } = n.original
    ? wordRange(n.index)
    : { offset: 0, length: y.length / 48 };
  const from = Math.round(offset * 48),
    to = Math.round((offset + length) * 48);
  const clip = y.slice(from, to);
  const buffer = ctx.createBuffer(1, clip.length, 48000);
  buffer.copyToChannel(clip, 0);
  const source = ctx.createBufferSource(),
    env = ctx.createGain();
  const speed = 2 ** ((note - (n.original?.note ?? 60)) / 12);
  source.playbackRate.value = speed;
  source.buffer = buffer;
  source.connect(env).connect(analyser);
  const now = ctx.currentTime,
    end = now + buffer.duration / speed;
  env.gain.setValueAtTime(0, now);
  env.gain.linearRampToValueAtTime(1, now + 0.003);
  env.gain.setValueAtTime(1, Math.max(now + 0.003, end - 0.01));
  env.gain.linearRampToValueAtTime(0, end);
  n.slice = { source, env, now, offset, speed };
  source.onended = () => {
    source.disconnect();
    env.disconnect();
    n.slice = null;
  };
  source.start();
}
function wordRange(index) {
  const attack = (n) => n.parts?.[0].attack ?? 160;
  const from = notes.slice(0, index).reduce((t, n) => t + n.duration, 160);
  const offset = index === 0 ? 0 : from - attack(notes[index]);
  const end =
    from +
    notes[index].duration -
    (notes[index + 1] ? attack(notes[index + 1]) : 0);
  return { offset, length: end - offset };
}
function release(note) {
  const key = held.get(note);
  if (key?.slice) {
    key.slice.env.gain.cancelScheduledValues(ctx.currentTime);
    key.slice.env.gain.setTargetAtTime(0, ctx.currentTime, 0.004);
    key.slice.source.stop(ctx.currentTime + 0.024);
  }
  if (held.delete(note) && !tuned) post({ type: "noteOff", note });
  if (!held.size && !playing) profile = null;
  highlight();
  dirty = true;
}
function releaseAll() {
  for (const note of held.keys()) release(note);
}
window.addEventListener("blur", releaseAll);
function keyboard() {
  releaseAll();
  $("keyboard").replaceChildren();
  $("octave").textContent = "C" + octave;
  let count = 0;
  for (let k = 0; k < 36; k++) {
    const key = document.createElement("button"),
      note = 12 * (octave + 1) + k;
    key.dataset.note = note;
    const name =
      ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B"][
        k % 12
      ] +
      (octave + Math.floor(k / 12));
    key.setAttribute("aria-label", name);
    if (name.includes("♯")) {
      key.className = "black";
      key.style.width = "3%";
      key.style.left = (100 * count) / 21 - 1.5 + "%";
    } else {
      count++;
      if (k % 12 === 0) key.textContent = name;
    }
    key.onpointerdown = (e) => {
      key.setPointerCapture(e.pointerId);
      press(note);
    };
    key.onlostpointercapture = () => release(note);
    key.onkeydown = (e) => {
      if (e.key === " " || e.key === "Enter") {
        e.preventDefault();
        press(note);
      }
    };
    key.onkeyup = key.onblur = () => release(note);
    $("keyboard").append(key);
  }
  highlight();
}
$("down").onclick = () => {
  octave = Math.max(1, octave - 1);
  keyboard();
};
$("up").onclick = () => {
  octave = Math.min(6, octave + 1);
  keyboard();
};
phrase();
keyboard();

const orange = "#ffa05b",
  green = "#80e58f";
function chart(id) {
  const canvas = $(id),
    w = canvas.clientWidth,
    h = canvas.clientHeight,
    d = devicePixelRatio;
  if (
    canvas.width !== Math.floor(w * d) ||
    canvas.height !== Math.floor(h * d)
  ) {
    canvas.width = w * d;
    canvas.height = h * d;
  }
  const c = canvas.getContext("2d");
  c.globalAlpha = 1;
  c.shadowBlur = 0;
  c.setTransform(d, 0, 0, d, 0, 0);
  c.clearRect(0, 0, w, h);
  c.textAlign = "left";
  c.font = "11px Geist";
  c.fillStyle = "#8993a3";
  c.strokeStyle = "#29303a";
  c.setLineDash([3, 4]);
  return { c, w, h };
}
function plot() {
  const total = notes.reduce(
    (v, n) => v + n.duration,
    tuned && notes.length ? 160 : 0,
  );
  if (playing && notes[selected] && started) {
    position =
      notes.slice(0, selected).reduce((v, n) => v + n.duration, 0) +
      Math.min(notes[selected].duration, performance.now() - started || 0);
  }
  const time = (ms) => (ms / 1000).toFixed(2) + " s";
  $("clock").textContent = time(position) + "  /  " + time(total);
  const { c, w, h } = chart("wave");
  for (let j = 1; j < 6; j++) {
    c.beginPath();
    c.moveTo(0, (h * j) / 6);
    c.lineTo(w, (h * j) / 6);
    c.stroke();
  }
  c.setLineDash([]);
  const split = playing && total ? position / total : 0.46;
  const grad = c.createLinearGradient(0, 0, w, 0);
  grad.addColorStop(Math.min(1, split), orange);
  grad.addColorStop(Math.min(1, split + 0.012), green);
  c.strokeStyle = grad;
  c.shadowColor = "#f7c18559";
  c.shadowBlur = 4;
  c.lineWidth = 1.65;
  c.beginPath();
  const peak = wave.reduce((v, s) => Math.max(v, Math.abs(s)), 0.0001);
  for (let x = 0; x < w; x += 1.6) {
    const y = wave[Math.floor((x / w) * wave.length)] || 0;
    c.lineTo(x, h * (0.5 + (0.48 * y) / peak));
  }
  c.stroke();
  if (playing) {
    c.strokeStyle = "#fff";
    c.lineWidth = 1;
    c.setLineDash([4, 4]);
    c.beginPath();
    c.moveTo(w * split, 0);
    c.lineTo(w * split, h);
    c.stroke();
  }
}
const bins = new Float32Array(1024);
function frequencies() {
  const { c, w, h } = chart("spectrum"),
    bottom = h - 19;
  const live = analyser && (playing || held.size);
  if (live) analyser.getFloatFrequencyData(bins);
  const values = live ? bins : spectrum;
  const x = (f) => 29 + ((w - 40) * Math.log(f / 80)) / Math.log(6000 / 80);
  for (const db of [20, 40, 60]) {
    const y = (bottom * db) / 80;
    c.fillText("−" + db, 0, y + 3);
    c.beginPath();
    c.moveTo(26, y);
    c.lineTo(w, y);
    c.stroke();
  }
  c.textAlign = "center";
  for (const f of [100, 200, 500, 1000, 2000, 5000]) {
    c.fillText(f < 1000 ? f : f / 1000 + "k", x(f), h - 2);
    c.beginPath();
    c.moveTo(x(f), 0);
    c.lineTo(x(f), bottom);
    c.stroke();
  }
  c.setLineDash([]);
  const grad = c.createLinearGradient(25, 0, w, 0);
  grad.addColorStop(0.48, orange);
  grad.addColorStop(0.56, green);
  c.strokeStyle = c.fillStyle = grad;
  c.lineWidth = 1.6;
  c.beginPath();
  const binHz = (live ? ctx.sampleRate : 24000) / 2048;
  for (let i = Math.ceil(80 / binHz); i * binHz <= 6000; i++) {
    const db = values[i] ?? -100;
    c.lineTo(x(i * binHz), bottom * Math.min(1, Math.max(0, -db / 80)));
  }
  c.stroke();
  c.lineTo(w - 9, bottom);
  c.lineTo(25, bottom);
  c.globalAlpha = 0.29;
  c.fill();
}
new ResizeObserver(() => (dirty = true)).observe($("wave"));
function frame() {
  if (!playing && tuned && held.size && poses.aa) {
    const key = Array.from(held.values()).at(-1);
    const slice = key.slice;
    profile = slice
      ? notes.length
        ? legato.scoreFrame(
            notes,
            slice.offset + 1000 * (ctx.currentTime - slice.now) * slice.speed,
            poses,
          )[1]
        : poses.aa
      : null;
  }
  if (player) {
    position = Math.min(
      player.buffer.duration * 1000,
      Math.max(0, (ctx.currentTime - audioStart) * 1000),
    );
    if (poses.aa) {
      const [index, shape] = legato.scoreFrame(notes, position, poses);
      profile = shape;
      if (selected !== index) {
        selected = index;
        updateSelection();
      }
    }
    highlight();
  }
  draw(
    playing || held.size ? profile : poses[$("pose").value] || null,
    useBanks() ? (singer() < 8 ? singer() : 12 + singer()) : 8 + singer(),
  );
  if (dirty || playing || held.size) {
    plot();
    frequencies();
    dirty = false;
  }
  requestAnimationFrame(frame);
}
frame();
