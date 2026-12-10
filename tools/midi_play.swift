// Plays a timed MIDI script from stdin to the first CoreMIDI destination (IAC Bus 1),
// using CoreMIDI timestamps so timing does not depend on thread scheduling.
// Each line: <seconds> <byte> <byte> [<byte>]   (decimal, time-ordered)
// Usage: midi_play [destination index]

import CoreMIDI
import Foundation

let di = CommandLine.arguments.count > 1 ? Int(CommandLine.arguments[1]) ?? 0 : 0
guard MIDIGetNumberOfDestinations() > di else {
    fputs("No CoreMIDI destination \(di)\n", stderr)
    exit(1)
}
let dest = MIDIGetDestination(di)
var client = MIDIClientRef()
var port = MIDIPortRef()
MIDIClientCreateWithBlock("PMS-Play" as CFString, &client, nil)
MIDIOutputPortCreate(client, "Out" as CFString, &port)

var tb = mach_timebase_info_data_t()
mach_timebase_info(&tb)
let start = mach_absolute_time()
func host(_ s: Double) -> UInt64 {
    start + UInt64(s * 1e9 * Double(tb.denom) / Double(tb.numer))
}

var last = 0.0
while let line = readLine() {
    let f = line.split(separator: " ")
    guard f.count >= 2, let t = Double(f[0]) else { continue }
    let bytes = f.dropFirst().compactMap { UInt8($0) }
    // Stay at most 200 ms ahead so Ctrl-C does not leave a long queue behind.
    let ahead = Double(mach_absolute_time() - start) * Double(tb.numer) / Double(tb.denom) / 1e9
    if t - ahead > 0.2 { Thread.sleep(forTimeInterval: t - ahead - 0.2) }
    var packet = MIDIPacket()
    packet.timeStamp = host(t)
    packet.length = UInt16(bytes.count)
    withUnsafeMutableBytes(of: &packet.data) { $0.copyBytes(from: bytes) }
    var list = MIDIPacketList(numPackets: 1, packet: packet)
    MIDISend(port, dest, &list)
    last = t
}
let now = Double(mach_absolute_time() - start) * Double(tb.numer) / Double(tb.denom) / 1e9
Thread.sleep(forTimeInterval: max(0.05, last - now + 0.05))
MIDIPortDispose(port)
MIDIClientDispose(client)
