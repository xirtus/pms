/**
 * PMS-Education Real-Time Rust/WASM AudioWorkletProcessor.
 *
 * Zero-dependency audio-thread bridge for `pms_rt.wasm`. Runs the real Rust
 * `Suite` DSP in 128-sample real-time stereo blocks with true physical
 * note_off (bow-lift, damper-drop, reed-collapse), legato, pitch bend, and
 * continuous CC modulation.
 *
 * Usage on main thread:
 *   await audioCtx.audioWorklet.addModule('pms-worklet.js');
 *   const wasmBytes = await fetch('pms_rt.wasm').then(r => r.arrayBuffer());
 *   const node = new AudioWorkletNode(audioCtx, 'pms-rt-processor', {
 *     numberOfInputs: 0,
 *     numberOfOutputs: 1,
 *     outputChannelCount: [2],
 *     processorOptions: { wasmBytes, program: 48 },
 *   });
 *   node.connect(audioCtx.destination);
 *
 * Message API (main thread -> worklet via `node.port.postMessage(msg)`):
 *   { type: 'init', wasmBytes?: ArrayBuffer, wasmModule?: WebAssembly.Module, program?: number }
 *   { type: 'program', index: number }                  // 0..60 CATALOG index
 *   { type: 'noteOn', note: number, velocity?: number } // velocity defaults to 100
 *   { type: 'noteOff', note: number, releaseVelocity?: number } // defaults to 64
 *   { type: 'cc', cc: number, value: number }           // 0..127
 *   { type: 'pitchBend', value: number }                // 14-bit 0..16383 (center 8192)
 *   { type: 'panic' }
 *
 * Events (worklet -> main thread via `node.port.onmessage`):
 *   { type: 'ready', sampleRate: number }
 *   { type: 'error', message: string }
 */

const MAX_BLOCK = 128;

class PmsRtProcessor extends AudioWorkletProcessor {
  constructor(options) {
    super();
    this._exports = null;
    this._ready = false;
    this._memBuf = null;
    this._ptrL = 0;
    this._ptrR = 0;
    this._outL = null;
    this._outR = null;
    this._pending = [];

    this.port.onmessage = (event) => {
      const msg = event.data;
      if (!msg || typeof msg !== 'object') return;
      if (msg.type === 'init') {
        this._initWasm(msg);
        return;
      }
      if (!this._ready) {
        this._pending.push(msg);
        return;
      }
      this._handleMessage(msg);
    };

    const opts = options && options.processorOptions;
    if (opts && (opts.wasmBytes || opts.wasmModule)) {
      this._initWasm(opts);
    }
  }

  async _initWasm(opts) {
    try {
      let instance;
      if (opts.wasmModule instanceof WebAssembly.Module) {
        instance = await WebAssembly.instantiate(opts.wasmModule, {});
      } else if (opts.wasmBytes) {
        const res = await WebAssembly.instantiate(opts.wasmBytes, {});
        instance = res.instance;
      } else {
        throw new Error('Missing wasmBytes or wasmModule');
      }

      const exp = instance.exports;
      this._exports = exp;
      exp.pms_init(sampleRate);
      this._ptrL = exp.pms_out_l_ptr();
      this._ptrR = exp.pms_out_r_ptr();
      this._refreshViews();

      if (typeof opts.program === 'number') {
        exp.pms_load_program(opts.program >>> 0);
      }

      this._ready = true;
      for (const msg of this._pending) {
        this._handleMessage(msg);
      }
      this._pending.length = 0;

      this.port.postMessage({ type: 'ready', sampleRate });
    } catch (err) {
      this.port.postMessage({
        type: 'error',
        message: err && err.message ? err.message : String(err),
      });
    }
  }

  _refreshViews() {
    const buf = this._exports.memory.buffer;
    if (this._memBuf !== buf) {
      this._memBuf = buf;
      this._outL = new Float32Array(buf, this._ptrL, MAX_BLOCK);
      this._outR = new Float32Array(buf, this._ptrR, MAX_BLOCK);
    }
  }

  _handleMessage(msg) {
    const exp = this._exports;
    if (!exp) return;

    switch (msg.type) {
      case 'program': {
        const idx = msg.index !== undefined ? msg.index : msg.program;
        if (typeof idx === 'number') {
          exp.pms_load_program(idx >>> 0);
        }
        break;
      }
      case 'noteOn': {
        const note = (msg.note | 0) & 127;
        const vel = (msg.velocity !== undefined ? msg.velocity : (msg.vel !== undefined ? msg.vel : 100)) & 127;
        exp.pms_note_on(note, vel);
        break;
      }
      case 'noteOff': {
        const note = (msg.note | 0) & 127;
        const rel = (
          msg.releaseVelocity !== undefined ? msg.releaseVelocity
            : (msg.relVel !== undefined ? msg.relVel
              : (msg.velocity !== undefined ? msg.velocity : 64))
        ) & 127;
        exp.pms_note_off(note, rel);
        break;
      }
      case 'cc': {
        const cc = (msg.cc | 0) & 127;
        const val = (msg.value !== undefined ? msg.value : (msg.val | 0)) & 127;
        exp.pms_cc(cc, val);
        break;
      }
      case 'pitchBend': {
        const v14 = msg.value !== undefined ? msg.value : (msg.val14 !== undefined ? msg.val14 : 8192);
        const clamped = Math.max(0, Math.min(16383, v14 | 0));
        exp.pms_pitch_bend(clamped);
        break;
      }
      case 'panic': {
        exp.pms_panic();
        break;
      }
      default:
        break;
    }
  }

  process(_inputs, outputs) {
    const output = outputs[0];
    if (!output || output.length === 0) return true;

    const chL = output[0];
    const chR = output[1];
    const total = chL.length;

    if (!this._ready) {
      chL.fill(0);
      if (chR) chR.fill(0);
      return true;
    }

    const exp = this._exports;
    let offset = 0;
    while (offset < total) {
      const n = Math.min(MAX_BLOCK, total - offset);
      exp.pms_render(n);
      this._refreshViews();

      if (chR) {
        chL.set(this._outL.subarray(0, n), offset);
        chR.set(this._outR.subarray(0, n), offset);
      } else {
        for (let i = 0; i < n; i++) {
          chL[offset + i] = 0.5 * (this._outL[i] + this._outR[i]);
        }
      }
      offset += n;
    }

    return true;
  }
}

registerProcessor('pms-rt-processor', PmsRtProcessor);
