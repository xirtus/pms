// Creates a virtual CoreMIDI source ("PMS-Edu MIDI") and plays a clean
// calibration grid across all 4 violin strings: G3(55), C4(60), G4(67), D5(74), A5(81).
// Usage: swift tools/midi_grid.swift [initial_wait_s]

import CoreMIDI
import Foundation

let initialWait = Double(CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "3.0") ?? 3.0

var client = MIDIClientRef()
let cs = MIDIClientCreateWithBlock("PMS-Edu MIDI" as CFString, &client, nil)
guard cs == noErr else { fputs("MIDIClientCreate failed: \(cs)\n", stderr); exit(1) }

var source = MIDIEndpointRef()
let ss = MIDISourceCreate(client, "PMS-Edu MIDI" as CFString, &source)
guard ss == noErr else { fputs("MIDISourceCreate failed: \(ss)\n", stderr); exit(1) }

func send(_ bytes: [UInt8]) {
    var packet = MIDIPacket()
    packet.timeStamp = 0
    packet.length = UInt16(bytes.count)
    withUnsafeMutableBytes(of: &packet.data) { raw in
        raw.copyBytes(from: bytes)
    }
    var list = MIDIPacketList(numPackets: 1, packet: packet)
    _ = MIDIReceived(source, &list)
}

print("Virtual source 'PMS-Edu MIDI' active. Waiting \(initialWait)s...")
fflush(stdout)
Thread.sleep(forTimeInterval: initialWait)

// Reset controllers, set steady expression & volume
send([0xB0, 123, 0]) // All Notes Off
send([0xB0, 121, 0]) // Reset All Controllers
send([0xB0, 7, 100]) // Volume
send([0xB0, 11, 96]) // Expression (steady mf/f)

let grid: [(String, UInt8, Double)] = [
    ("G3", 55, 2.2),
    ("C4", 60, 2.2),
    ("G4", 67, 2.2),
    ("D5", 74, 2.2),
    ("A5", 81, 2.2),
]

for (name, note, hold) in grid {
    print("Playing \(name) (MIDI \(note)) for \(hold)s")
    fflush(stdout)
    send([0xB0, 11, 96])
    send([0x90, note, 100])
    Thread.sleep(forTimeInterval: hold)
    send([0x80, note, 0])
    Thread.sleep(forTimeInterval: 0.7)
}

send([0xB0, 123, 0])
MIDIEndpointDispose(source)
MIDIClientDispose(client)
print("Done.")
