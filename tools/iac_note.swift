// Send a clean MIDI note to IAC Driver Bus 1 (destination 0).
// Usage: swift tools/iac_note.swift <channel 1..16> <midi_note> <hold_sec> [cc11_expr]

import CoreMIDI
import Foundation

let ch = max(1, min(16, Int(CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "1") ?? 1)) - 1
let note = UInt8(max(0, min(127, Int(CommandLine.arguments.count > 2 ? CommandLine.arguments[2] : "60") ?? 60)))
let hold = Double(CommandLine.arguments.count > 3 ? CommandLine.arguments[3] : "2.0") ?? 2.0
let expr = UInt8(max(0, min(127, Int(CommandLine.arguments.count > 4 ? CommandLine.arguments[4] : "98") ?? 98)))

guard MIDIGetNumberOfDestinations() > 0 else {
    fputs("No CoreMIDI destinations found!\n", stderr)
    exit(1)
}
let dest = MIDIGetDestination(0)

var client = MIDIClientRef()
var outPort = MIDIPortRef()
MIDIClientCreateWithBlock("PMS-Edu IAC" as CFString, &client, nil)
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

let ccStatus = UInt8(0xB0 | ch)
let onStatus = UInt8(0x90 | ch)
let offStatus = UInt8(0x80 | ch)

Thread.sleep(forTimeInterval: 0.35)
send([ccStatus, 123, 0])    // All notes off
send([ccStatus, 7, 100])    // Volume
send([ccStatus, 11, expr])  // Expression
send([ccStatus, 1, 0])      // Vibrato 0
send([onStatus, note, 100]) // Note On
Thread.sleep(forTimeInterval: hold)
send([offStatus, note, 0])  // Note Off
Thread.sleep(forTimeInterval: 0.4)
send([ccStatus, 123, 0])

MIDIPortDispose(outPort)
MIDIClientDispose(client)
