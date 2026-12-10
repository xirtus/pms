#!/bin/bash
# Captures a clean 5-note calibration grid (G3, C4, G4, D5, A5) from SWAM Violin
# via BlackHole 2ch into ref/swam-grid.wav, then splits it into per-note WAVs.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p ref

SET_DEV="/Users/xmacbookm5/Projects/pms-physicalmodelingsynthesis/tools/set_audio_device.swift"
restore() {
  swift "$SET_DEV" set "MacBook Pro Speakers" >/dev/null 2>&1 || true
}
trap restore EXIT

echo "Routing default audio output to BlackHole 2ch..."
swift "$SET_DEV" set "BlackHole 2ch" >/dev/null

(swift tools/midi_grid.swift 2.5 > /tmp/pms-edu-midi.log 2>&1) &
MIDI_PID=$!

# Record 18.5 seconds at 48 kHz 32-bit float stereo (no glitchy resampling)
ffmpeg -hide_banner -loglevel error -y -f avfoundation -i ':0' -t 18.5 -ac 2 -ar 48000 -c:a pcm_f32le ref/swam-grid.wav
wait "$MIDI_PID" || true

restore
trap - EXIT
echo "Captured ref/swam-grid.wav"
