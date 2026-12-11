#!/usr/bin/env python3
"""PMS Studio Live Rust Audio Bridge Server (zero external dependencies).

Serves docs/pms-studio/ and renders real 48 kHz physical-modeling audio on demand
via target/release/pms_bench (~10-40 ms latency on Apple Silicon).

Usage:
  python3 tools/pms_studio_server.py [--port 8765]
  Then open http://127.0.0.1:8765/
"""
import argparse
import array
import http.server
import json
import os
import struct
import subprocess
import tempfile
import urllib.parse
import queue
import socket
import threading
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
STUDIO_DIR = os.path.join(ROOT, "docs", "pms-studio")
PMS_BENCH = os.path.join(ROOT, "target", "release", "pms_bench")

# ---- OSC in: UDP datagrams are parsed here and pushed to every open studio page (Server-Sent Events, /api/osc)
OSC_SUBS = []
OSC_LOCK = threading.Lock()


def _osc_str(b, i):
    j = b.index(b"\0", i)
    return b[i:j].decode("utf-8", "replace"), (j + 4) & ~3


def osc_parse(b):
    """One OSC packet -> list of (address, args). Handles bundles and the i, f, d, s, T, F, N types."""
    if b.startswith(b"#bundle\0"):
        out, i = [], 16
        while i + 4 <= len(b):
            n = struct.unpack(">i", b[i:i + 4])[0]
            out += osc_parse(b[i + 4:i + 4 + n])
            i += 4 + n
        return out
    addr, i = _osc_str(b, 0)
    tags, i = _osc_str(b, i) if i < len(b) else (",", i)
    args = []
    for t in tags[1:]:
        if t == "i": args.append(struct.unpack(">i", b[i:i + 4])[0]); i += 4
        elif t == "f": args.append(struct.unpack(">f", b[i:i + 4])[0]); i += 4
        elif t == "d": args.append(struct.unpack(">d", b[i:i + 8])[0]); i += 8
        elif t == "h": args.append(struct.unpack(">q", b[i:i + 8])[0]); i += 8
        elif t == "s": v, i = _osc_str(b, i); args.append(v)
        elif t in "TF": args.append(t == "T")
        elif t == "N": args.append(None)
    return [(addr, args)]


def osc_listen(host, port):
    sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sk.bind((host, port))
    print(f"OSC in on udp://{host}:{port} (addresses under /pms/, see docs/DIDGERIDOO_PERFORMANCE.md)", flush=True)
    while True:
        data, _ = sk.recvfrom(65536)
        try:
            msgs = osc_parse(data)
        except Exception:
            continue
        with OSC_LOCK:
            for a, v in msgs:
                for q in OSC_SUBS:
                    q.put(json.dumps({"a": a, "v": v}))


def float32_wav_to_pcm16(raw_wav):
    """Convert IEEE 32-bit float WAV (format 3) into universal 16-bit PCM WAV (format 1)
    so Safari, Chrome, and Firefox decodeAudioData() always succeed."""
    if len(raw_wav) < 44 or raw_wav[:4] != b"RIFF":
        return raw_wav
    # Find fmt and data chunks
    pos = 12
    fmt_tag, channels, sr, bps = 1, 2, 48000, 16
    data_bytes = b""
    while pos + 8 <= len(raw_wav):
        cid = raw_wav[pos : pos + 4]
        csz = struct.unpack_from("<I", raw_wav, pos + 4)[0]
        body = raw_wav[pos + 8 : pos + 8 + csz]
        if cid == b"fmt " and len(body) >= 16:
            fmt_tag, channels, sr, _, _, bps = struct.unpack_from("<HHIIHH", body, 0)
        elif cid == b"data":
            data_bytes = body
            break
        pos += 8 + csz + (csz & 1)
    if fmt_tag != 3 or bps != 32 or not data_bytes:
        return raw_wav
    floats = array.array("f")
    floats.frombytes(data_bytes)
    pcm = array.array("h", (max(-32767, min(32767, int(x * 32767.0))) for x in floats))
    pcm_bytes = pcm.tobytes()
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + len(pcm_bytes),
        b"WAVE",
        b"fmt ",
        16,
        1,  # PCM
        channels,
        sr,
        sr * channels * 2,
        channels * 2,
        16,
        b"data",
        len(pcm_bytes),
    )
    return header + pcm_bytes


def render_rust_wav(inst_id, notes, dur=2.2, hold=1.25, vel=104, controls=None, wear=0.0):
    """Invoke target/release/pms_bench to synthesize real 48 kHz Rust PMS audio."""
    if not os.path.exists(PMS_BENCH):
        raise RuntimeError("target/release/pms_bench not built; run `cargo build --release`")
    fd, wav_path = tempfile.mkstemp(prefix="pms_live_", suffix=".wav", dir="/tmp")
    os.close(fd)
    try:
        lines = [f"clip {inst_id} {dur:.3f} {wav_path} 2026"]
        if wear and float(wear) > 0.0:
            lines.append(f"0.0 cc 102 {int(min(127, max(0, round(float(wear) * 127))))}")
        if controls:
            for k, v in controls.items():
                try:
                    fv = float(v)
                    lines.append(f"0.0 set {k} {fv:.4f}")
                except (TypeError, ValueError):
                    pass
        # Stagger chord notes by 12 ms for realistic acoustic strum/ensemble bloom
        for idx, n in enumerate(notes):
            t_on = idx * 0.014
            t_off = min(dur - 0.35, t_on + hold)
            lines.append(f"{t_on:.4f} on {int(n)} {int(vel)}")
            if t_off > t_on + 0.05:
                lines.append(f"{t_off:.4f} off {int(n)}")
        res = subprocess.run(
            [PMS_BENCH],
            input="\n".join(lines) + "\n",
            text=True,
            capture_output=True,
            timeout=10,
        )
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or f"pms_bench exited {res.returncode}")
        with open(wav_path, "rb") as f:
            return float32_wav_to_pcm16(f.read())
    finally:
        if os.path.exists(wav_path):
            os.unlink(wav_path)


class PmsStudioHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STUDIO_DIR, **kwargs)

    def log_message(self, fmt, *args):
        pass  # Keep server output quiet

    def do_GET(self):
        if self.path == "/api/osc":
            q = queue.Queue(maxsize=512)
            with OSC_LOCK:
                OSC_SUBS.append(q)
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                while True:
                    try:
                        self.wfile.write(("data: " + q.get(timeout=15) + "\n\n").encode())
                    except queue.Empty:
                        self.wfile.write(b": keep-alive\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                with OSC_LOCK:
                    if q in OSC_SUBS:
                        OSC_SUBS.remove(q)
            return
        if self.path == "/api/health":
            self._send_json({"ok": True, "engine": "rust_pms_v2", "fs": 48000, "bench": os.path.exists(PMS_BENCH), "osc": OSC_PORT})
            return
        super().do_GET()

    def do_POST(self):
        if self.path == "/api/render":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            try:
                body = json.loads(raw.decode("utf-8"))
                inst = str(body.get("id", "classical_guitar"))
                notes = body.get("notes", [64])
                if not isinstance(notes, list) or not notes:
                    notes = [64]
                dur = min(6.0, max(0.6, float(body.get("dur", 2.1))))
                hold = min(dur - 0.3, max(0.15, float(body.get("hold", 1.1))))
                vel = min(127, max(1, int(body.get("vel", 104))))
                controls = body.get("controls") or {}
                wear = float(body.get("wear", 0.0))
                wav = render_rust_wav(inst, notes, dur=dur, hold=hold, vel=vel, controls=controls, wear=wear)
                self.send_response(200)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Content-Length", str(len(wav)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(wav)
            except Exception as e:
                self._send_json({"error": str(e)}, status=500)
            return
        self.send_error(404)

    def _send_json(self, obj, status=200):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


OSC_PORT = 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--osc-port", type=int, default=9000, help="UDP port for OSC in (0 turns it off)")
    ap.add_argument("--osc-host", default="127.0.0.1", help="interface for OSC in; 0.0.0.0 lets a phone or tablet on your network send")
    args = ap.parse_args()
    global OSC_PORT
    OSC_PORT = args.osc_port
    if args.osc_port:
        threading.Thread(target=osc_listen, args=(args.osc_host, args.osc_port), daemon=True).start()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), PmsStudioHandler)
    print(f"PMS Studio Live Rust Audio Bridge listening at http://127.0.0.1:{args.port}/", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
