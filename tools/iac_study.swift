// Sends a comprehensive MIDI acoustic test over IAC Driver Bus 1 (dest 0).
// Modes:
//   note <midi> <hold_s> <cc11>
//   expr_sweep <midi> <dur_s>
//   vib_sweep <midi> <dur_s>
//   pitch_bend <midi> <dur_s>
//   detache <midi>

import CoreMIDI
import Foundation

guard CommandLine.arguments.count >= 3 else {
    fputs("Usage: swift tools/iac_study.swift <mode> <midi> [arg...]\n", stderr)
    exit(1)
}
guard MIDIGetNumberOfDestinations() > 0 else {
    fputs("No CoreMIDI destination found\n", stderr)
    exit(1)
}

let mode = CommandLine.arguments[1]
let note = UInt8(max(0, min(127, Int(CommandLine.arguments[2]) ?? 60)))
let dest = MIDIGetDestination(0)

var client = MIDIClientRef()
var outPort = MIDIPortRef()
MIDIClientCreateWithBlock("PMS-Edu Study" as CFString, &client, nil)
MIDIOutputPortCreate(client, "Out" as CFString, &outPort)

func send(_ bytes: [UInt8]) {
    var packet = MIDIPacket()
    packet.timeStamp = 0
    packet.length = UInt16(bytes.count)
    withUnsafeMutableBytes(of: &packet.data) { raw in
        raw.copyBytes(from: bytes)
    }
    var list = MIDIPacketList(numPackets: 1, packet: packet)
    MIDISend(outPort, dest, &list)
}

func resetCh() {
    send([0xB0, 123, 0]) // All Notes Off
    send([0xB0, 7, 100]) // Volume
    send([0xB0, 11, 96]) // Expression
    send([0xB0, 1, 0])   // Mod/Vibrato 0
    send([0xE0, 0x00, 0x40]) // Pitch bend center (8192)
}

Thread.sleep(forTimeInterval: 0.25)
resetCh()

switch mode {
case "note":
    let hold = Double(CommandLine.arguments.count > 3 ? CommandLine.arguments[3] : "1.6") ?? 1.6
    let expr = UInt8(max(0, min(127, Int(CommandLine.arguments.count > 4 ? CommandLine.arguments[4] : "96") ?? 96)))
    send([0xB0, 11, expr])
    send([0x90, note, 100])
    Thread.sleep(forTimeInterval: hold)
    send([0x80, note, 0])
    Thread.sleep(forTimeInterval: 0.45)

case "expr_sweep":
    let dur = Double(CommandLine.arguments.count > 3 ? CommandLine.arguments[3] : "3.6") ?? 3.6
    send([0xB0, 11, 15])
    send([0x90, note, 90])
    let steps = 90
    for i in 0...steps {
        let t = Double(i) / Double(steps)
        // Smooth swell 15 -> 122 -> 15
        let v = 15.0 + 107.0 * sin(Double.pi * t)
        send([0xB0, 11, UInt8(max(1, min(127, Int(v))))])
        Thread.sleep(forTimeInterval: dur / Double(steps))
    }
    send([0x80, note, 0])
    Thread.sleep(forTimeInterval: 0.45)

case "vib_sweep":
    let dur = Double(CommandLine.arguments.count > 3 ? CommandLine.arguments[3] : "3.2") ?? 3.2
    send([0xB0, 11, 96])
    send([0xB0, 1, 0])
    send([0x90, note, 100])
    let steps = 80
    for i in 0...steps {
        let t = Double(i) / Double(steps)
        let v = UInt8(max(0, min(127, Int(115.0 * t))))
        send([0xB0, 1, v])
        Thread.sleep(forTimeInterval: dur / Double(steps))
    }
    send([0x80, note, 0])
    send([0xB0, 1, 0])
    Thread.sleep(forTimeInterval: 0.45)

case "pitch_bend":
    let dur = Double(CommandLine.arguments.count > 3 ? CommandLine.arguments[3] : "3.0") ?? 3.0
    send([0xB0, 11, 96])
    send([0x90, note, 100])
    let steps = 90
    for i in 0...steps {
        let t = Double(i) / Double(steps)
        // Smooth sine bend +/- 100%
        let val = Int(8192.0 + 7800.0 * sin(2.0 * Double.pi * t))
        let clamped = max(0, min(16383, val))
        let lsb = UInt8(clamped & 0x7F)
        let msb = UInt8((clamped >> 7) & 0x7F)
        send([0xE0, lsb, msb])
        Thread.sleep(forTimeInterval: dur / Double(steps))
    }
    send([0xE0, 0x00, 0x40])
    send([0x80, note, 0])
    Thread.sleep(forTimeInterval: 0.45)

case "detache":
    send([0xB0, 11, 105])
    for _ in 0..<4 {
        send([0x90, note, 112])
        Thread.sleep(forTimeInterval: 0.22)
        send([0x80, note, 0])
        Thread.sleep(forTimeInterval: 0.28)
    }
    Thread.sleep(forTimeInterval: 0.35)

default:
    fputs("Unknown mode: \(mode)\n", stderr)
}

resetCh()
MIDIPortDispose(outPort)
MIDIClientDispose(client)
