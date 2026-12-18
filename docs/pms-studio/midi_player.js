/* PMS Studio Live MIDI File Player & Remote Automation Bridge (window.pmsRemote) */
(function () {
  "use strict";

  // Minimal zero-dependency SMF Type 0 / Type 1 MIDI parser
  function parseMidi(buffer) {
    const u8 = new Uint8Array(buffer);
    const dv = new DataView(buffer);
    let pos = 0;
    const readStr = (n) => {
      let s = "";
      for (let i = 0; i < n; i++) s += String.fromCharCode(u8[pos++]);
      return s;
    };
    const readU32 = () => { const v = dv.getUint32(pos); pos += 4; return v; };
    const readU16 = () => { const v = dv.getUint16(pos); pos += 2; return v; };
    const readVLQ = () => {
      let v = 0, b = 0;
      do { b = u8[pos++]; v = (v << 7) | (b & 0x7f); } while (b & 0x80);
      return v;
    };

    if (readStr(4) !== "MThd") throw new Error("Not a valid MIDI file");
    const hdrLen = readU32();
    const format = readU16();
    const nTracks = readU16();
    const division = readU16();
    pos += Math.max(0, hdrLen - 6);
    const tpqn = division & 0x7fff;

    const tempoChanges = [{ tick: 0, usPerQuarter: 500000 }];
    const tracks = [];

    for (let t = 0; t < nTracks; t++) {
      if (pos + 8 > u8.length) break;
      const id = readStr(4);
      const len = readU32();
      const end = pos + len;
      if (id !== "MTrk") { pos = end; continue; }

      let tick = 0;
      let runningStatus = 0;
      let trackName = `Track ${t + 1}`;
      const rawEvents = [];
      let noteCount = 0;

      while (pos < end) {
        tick += readVLQ();
        let status = u8[pos];
        if (status < 0x80) {
          status = runningStatus;
        } else {
          pos++;
          if (status < 0xf0) runningStatus = status;
        }
        if (status === 0xff) {
          const metaType = u8[pos++];
          const mLen = readVLQ();
          if (metaType === 0x51 && mLen === 3) {
            const us = (u8[pos] << 16) | (u8[pos + 1] << 8) | u8[pos + 2];
            tempoChanges.push({ tick, usPerQuarter: us });
          } else if (metaType === 0x03 && mLen > 0) {
            let nm = "";
            for (let i = 0; i < mLen; i++) nm += String.fromCharCode(u8[pos + i]);
            if (nm.trim()) trackName = nm.trim();
          }
          pos += mLen;
        } else if (status === 0xf0 || status === 0xf7) {
          const sLen = readVLQ();
          pos += sLen;
        } else {
          const cmd = status & 0xf0;
          const ch = status & 0x0f;
          const d1 = u8[pos++];
          const d2 = (cmd === 0xc0 || cmd === 0xd0) ? 0 : u8[pos++];
          if (cmd === 0x90 && d2 > 0) {
            rawEvents.push({ tick, type: "noteOn", ch, note: d1, vel: d2 / 127, track: t });
            noteCount++;
          } else if (cmd === 0x80 || (cmd === 0x90 && d2 === 0)) {
            rawEvents.push({ tick, type: "noteOff", ch, note: d1, vel: d2, track: t });
          } else if (cmd === 0xb0) {
            rawEvents.push({ tick, type: "cc", ch, cc: d1, val: d2 / 127, track: t });
          } else if (cmd === 0xe0) {
            const pb = ((d2 << 7) | d1) - 8192;
            rawEvents.push({ tick, type: "pb", ch, val: pb / 8192, track: t });
          }
        }
      }
      pos = end;
      tracks.push({ index: t, name: trackName, noteCount, events: rawEvents });
    }

    // Build tempo map (tick -> seconds)
    tempoChanges.sort((a, b) => a.tick - b.tick);
    const segments = [];
    let curTick = 0, curSec = 0, curUs = 500000;
    for (const tc of tempoChanges) {
      if (tc.tick > curTick) {
        curSec += ((tc.tick - curTick) / tpqn) * (curUs / 1e6);
        curTick = tc.tick;
      }
      curUs = tc.usPerQuarter;
      segments.push({ tick: curTick, sec: curSec, us: curUs });
    }
    const tickToSec = (tk) => {
      let seg = segments[0];
      for (let i = 1; i < segments.length; i++) {
        if (segments[i].tick <= tk) seg = segments[i];
        else break;
      }
      return seg.sec + ((tk - seg.tick) / tpqn) * (seg.us / 1e6);
    };

    const allEvents = [];
    let maxSec = 0;
    for (const tr of tracks) {
      for (const ev of tr.events) {
        ev.time = tickToSec(ev.tick);
        if (ev.time > maxSec) maxSec = ev.time;
        allEvents.push(ev);
      }
    }
    allEvents.sort((a, b) => a.time - b.time);
    return { format, tpqn, duration: maxSec, tracks, events: allEvents };
  }

  // Player state
  const mp = {
    midi: null,
    name: "No MIDI loaded",
    playing: false,
    playTime: 0,
    lastFrameMs: 0,
    cursor: 0,
    trackFilter: -1, // -1 = all tracks
    transpose: 0,    // live semitone offset (-24..+24)
    tempoScale: 1.0,
    heldNotes: new Map(), // rawNote -> soundedRawNote
    rafId: null,
  };

  function releaseAllMidiNotes() {
    for (const sounded of mp.heldNotes.values()) {
      try { if (typeof noteOff === "function") noteOff(sounded, 64); } catch (_) {}
    }
    mp.heldNotes.clear();
  }

  function dispatchEvent(ev) {
    if (mp.trackFilter >= 0 && ev.track !== mp.trackFilter) return;
    if (ev.type === "noteOn") {
      const shifted = Math.max(21, Math.min(108, ev.note + mp.transpose));
      if (mp.heldNotes.has(ev.note)) {
        try { noteOff(mp.heldNotes.get(ev.note), 64); } catch (_) {}
      }
      mp.heldNotes.set(ev.note, shifted);
      try { noteOn(shifted, Math.max(0.15, ev.vel)); } catch (_) {}
    } else if (ev.type === "noteOff") {
      const sounded = mp.heldNotes.get(ev.note);
      if (sounded !== undefined) {
        mp.heldNotes.delete(ev.note);
        try { noteOff(sounded, 64); } catch (_) {}
      }
    } else if (ev.type === "cc") {
      if (ev.cc === 11 && typeof sendWasmMsg === "function" && typeof wasmWorkletReady !== "undefined" && wasmWorkletReady) {
        sendWasmMsg({ type: "cc", cc: 11, value: Math.round(ev.val * 127) });
      } else if (ev.cc === 1 && typeof sendWasmMsg === "function" && typeof wasmWorkletReady !== "undefined" && wasmWorkletReady) {
        sendWasmMsg({ type: "cc", cc: 1, value: Math.round(ev.val * 127) });
      } else if (ev.cc === 64 && typeof sendWasmMsg === "function" && typeof wasmWorkletReady !== "undefined" && wasmWorkletReady) {
        sendWasmMsg({ type: "cc", cc: 64, value: Math.round(ev.val * 127) });
      }
    } else if (ev.type === "pb") {
      if (typeof sendWasmMsg === "function" && typeof wasmWorkletReady !== "undefined" && wasmWorkletReady) {
        sendWasmMsg({ type: "pitchBend", value: ev.val });
      }
    }
  }

  function tickLoop(nowMs) {
    if (!mp.playing || !mp.midi) return;
    const dt = Math.min(0.1, (nowMs - mp.lastFrameMs) / 1000) * mp.tempoScale;
    mp.lastFrameMs = nowMs;
    mp.playTime += dt;

    const evs = mp.midi.events;
    while (mp.cursor < evs.length && evs[mp.cursor].time <= mp.playTime) {
      dispatchEvent(evs[mp.cursor++]);
    }
    updateUI();

    if (mp.cursor >= evs.length || mp.playTime > mp.midi.duration + 0.5) {
      stopMidi();
      return;
    }
    mp.rafId = requestAnimationFrame(tickLoop);
  }

  function seekMidi(sec) {
    releaseAllMidiNotes();
    if (!mp.midi) return;
    mp.playTime = Math.max(0, Math.min(mp.midi.duration, sec));
    const evs = mp.midi.events;
    let lo = 0, hi = evs.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (evs[mid].time < mp.playTime) lo = mid + 1;
      else hi = mid;
    }
    mp.cursor = lo;
    updateUI();
  }

  function playMidi() {
    if (!mp.midi) return;
    if (typeof ensureAudio === "function") ensureAudio();
    if (mp.cursor >= mp.midi.events.length) seekMidi(0);
    mp.playing = true;
    mp.lastFrameMs = performance.now();
    if (mp.rafId) cancelAnimationFrame(mp.rafId);
    mp.rafId = requestAnimationFrame(tickLoop);
    updateUI();
  }

  function pauseMidi() {
    mp.playing = false;
    if (mp.rafId) { cancelAnimationFrame(mp.rafId); mp.rafId = null; }
    releaseAllMidiNotes();
    updateUI();
  }

  function stopMidi() {
    pauseMidi();
    seekMidi(0);
    if (typeof panicAll === "function") panicAll();
  }

  function setTranspose(semi) {
    const clamped = Math.max(-36, Math.min(36, Math.round(semi)));
    if (clamped !== mp.transpose) {
      releaseAllMidiNotes();
      mp.transpose = clamped;
    }
    updateUI();
  }

  function setTrack(idx) {
    releaseAllMidiNotes();
    mp.trackFilter = idx;
    updateUI();
  }

  async function loadMidiUrl(url, label) {
    stopMidi();
    const res = await fetch(url);
    if (!res.ok) throw new Error(`HTTP ${res.status} fetching ${url}`);
    const buf = await res.arrayBuffer();
    mp.midi = parseMidi(buf);
    mp.name = label || url.split("/").pop();
    // Auto-select first note-bearing track if > 1 track? Default to All Tracks (-1)
    mp.trackFilter = -1;
    seekMidi(0);
    rebuildTrackDropdown();
    updateUI();
    return {
      name: mp.name,
      duration: mp.midi.duration,
      tracks: mp.midi.tracks.filter(t => t.noteCount > 0).map(t => ({ index: t.index, name: t.name, notes: t.noteCount })),
    };
  }

  // Build sleek docked MIDI Player Bar
  function injectUI() {
    const bar = document.createElement("div");
    bar.id = "pmsMidiPlayerBar";
    bar.style.cssText = [
      "position:fixed", "bottom:8px", "right:12px", "z-index:99999",
      "display:flex", "flex-wrap:wrap", "align-items:center", "gap:6px",
      "padding:8px 12px", "border-radius:10px",
      "background:rgba(12,15,24,0.94)", "border:1px solid rgba(245,158,11,0.45)",
      "color:#f3f4f6", "font:12px/1.2 ui-sans-serif,system-ui,sans-serif",
      "box-shadow:0 8px 28px rgba(0,0,0,0.55)", "backdrop-filter:blur(10px)"
    ].join(";");

    const btnCss = "padding:4px 8px;border-radius:6px;border:1px solid rgba(255,255,255,0.18);background:#1f2937;color:#f9fafb;cursor:pointer;font-size:11px;font-weight:600;";
    bar.innerHTML = `
      <span style="color:#f59e0b;font-weight:700;letter-spacing:0.04em;">MIDI PLAYER</span>
      <button id="mpLoadB2tf" style="${btnCss}">B2TF Showcase</button>
      <button id="mpLoadRaw" style="${btnCss}">B2TF Raw</button>
      <label style="${btnCss}display:inline-block;">Load .mid<input id="mpFileIn" type="file" accept=".mid,.midi" style="display:none;"></label>
      <select id="mpTrackSel" style="background:#111827;color:#f9fafb;border:1px solid rgba(255,255,255,0.18);border-radius:6px;padding:3px 6px;font-size:11px;max-width:170px;">
        <option value="-1">All Tracks</option>
      </select>
      <button id="mpPlayBtn" style="${btnCss}background:#d97706;border-color:#f59e0b;">▶ Play</button>
      <button id="mpStopBtn" style="${btnCss}">■ Stop</button>
      <span style="color:#9ca3af;font-size:11px;">Oct:</span>
      <button id="mpOctM2" style="${btnCss}">-24</button>
      <button id="mpOctM1" style="${btnCss}">-12</button>
      <button id="mpOct0" style="${btnCss}">0</button>
      <button id="mpOctP1" style="${btnCss}">+12</button>
      <span id="mpTransBadge" style="color:#fbbf24;font-weight:700;min-width:34px;text-align:center;">0st</span>
      <input id="mpScrub" type="range" min="0" max="100" value="0" step="0.1" style="width:95px;accent-color:#f59e0b;">
      <span id="mpTimeLbl" style="font-variant-numeric:tabular-nums;color:#d1d5db;min-width:74px;">0:00 / 0:00</span>
    `;
    document.body.appendChild(bar);

    document.getElementById("mpLoadB2tf").onclick = () => loadMidiUrl("local_midi/b2tf-cinematic-showcase.mid", "B2TF Showcase");
    document.getElementById("mpLoadRaw").onclick = () => loadMidiUrl("local_midi/backtothefuture.mid", "B2TF Raw");
    document.getElementById("mpFileIn").onchange = async (e) => {
      const f = e.target.files && e.target.files[0];
      if (!f) return;
      stopMidi();
      mp.midi = parseMidi(await f.arrayBuffer());
      mp.name = f.name;
      mp.trackFilter = -1;
      seekMidi(0);
      rebuildTrackDropdown();
      updateUI();
    };
    document.getElementById("mpTrackSel").onchange = (e) => setTrack(parseInt(e.target.value, 10));
    document.getElementById("mpPlayBtn").onclick = () => (mp.playing ? pauseMidi() : playMidi());
    document.getElementById("mpStopBtn").onclick = () => stopMidi();
    document.getElementById("mpOctM2").onclick = () => setTranspose(-24);
    document.getElementById("mpOctM1").onclick = () => setTranspose(-12);
    document.getElementById("mpOct0").onclick = () => setTranspose(0);
    document.getElementById("mpOctP1").onclick = () => setTranspose(12);
    document.getElementById("mpScrub").oninput = (e) => seekMidi(parseFloat(e.target.value));
  }

  function rebuildTrackDropdown() {
    const sel = document.getElementById("mpTrackSel");
    if (!sel || !mp.midi) return;
    sel.innerHTML = `<option value="-1">All Tracks (${mp.midi.tracks.filter(t => t.noteCount > 0).length})</option>`;
    for (const t of mp.midi.tracks) {
      if (t.noteCount === 0) continue;
      const opt = document.createElement("option");
      opt.value = String(t.index);
      opt.textContent = `#${t.index}: ${t.name} (${t.noteCount}n)`;
      sel.appendChild(opt);
    }
    sel.value = String(mp.trackFilter);
  }

  function fmtTime(s) {
    const m = Math.floor(s / 60);
    const r = Math.floor(s % 60);
    return `${m}:${r < 10 ? "0" : ""}${r}`;
  }

  function updateUI() {
    const playBtn = document.getElementById("mpPlayBtn");
    const badge = document.getElementById("mpTransBadge");
    const scrub = document.getElementById("mpScrub");
    const lbl = document.getElementById("mpTimeLbl");
    if (playBtn) playBtn.textContent = mp.playing ? "❚❚ Pause" : "▶ Play";
    if (badge) badge.textContent = `${mp.transpose > 0 ? "+" : ""}${mp.transpose}st`;
    if (scrub && mp.midi) {
      scrub.max = String(Math.max(1, mp.midi.duration));
      scrub.value = String(mp.playTime);
    }
    if (lbl) {
      lbl.textContent = `${fmtTime(mp.playTime)} / ${fmtTime(mp.midi ? mp.midi.duration : 0)}`;
    }
  }

  // Expose MCP-style remote control API for live agent automation
  window.pmsRemote = {
    loadMidiUrl,
    play: playMidi,
    pause: pauseMidi,
    stop: stopMidi,
    seek: seekMidi,
    setTranspose,
    setTrack,
    setTempoScale: (s) => { mp.tempoScale = Math.max(0.25, Math.min(2.0, s)); },
    listTracks: () => mp.midi ? mp.midi.tracks.filter(t => t.noteCount > 0).map(t => ({ index: t.index, name: t.name, notes: t.noteCount })) : [],
    selectInstrument: (idOrName) => {
      if (typeof SCHEMA === "undefined" || typeof selectInstrument !== "function") return false;
      const q = String(idOrName).toLowerCase();
      const hit = SCHEMA.find(i => (i.id && i.id.toLowerCase() === q) || (i.name && i.name.toLowerCase().includes(q)));
      if (!hit) return false;
      selectInstrument(hit);
      return { id: hit.id, name: hit.name };
    },
    setParam: (id, val) => {
      if (typeof setParam !== "function") return false;
      setParam(id, val);
      return true;
    },
    status: () => ({
      midi: mp.name,
      playing: mp.playing,
      time: Number(mp.playTime.toFixed(2)),
      duration: mp.midi ? Number(mp.midi.duration.toFixed(2)) : 0,
      track: mp.trackFilter,
      transpose: mp.transpose,
      instrument: (typeof state !== "undefined" && state.inst) ? { id: state.inst.id, name: state.inst.name } : null,
      wasmReady: (typeof wasmWorkletReady !== "undefined") ? wasmWorkletReady : false,
    }),
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", injectUI);
  } else {
    injectUI();
  }
})();
