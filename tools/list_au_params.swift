import AVFoundation
import CoreAudio
import CoreMIDI
import Foundation

// 1. List available CoreMIDI destinations
let nDest = MIDIGetNumberOfDestinations()
print("=== CoreMIDI Destinations (\(nDest)) ===")
for i in 0..<nDest {
    let ep = MIDIGetDestination(i)
    var name: Unmanaged<CFString>?
    MIDIObjectGetStringProperty(ep, kMIDIPropertyName, &name)
    print("  [\(i)] \(name?.takeRetainedValue() ?? "unknown" as CFString)")
}

// 2. Query public AU parameter tree for SWAM Violin Section (VnSc / AuMo)
func fourCC(_ s: String) -> UInt32 {
    var r: UInt32 = 0
    for c in s.utf8 { r = (r << 8) | UInt32(c) }
    return r
}

let desc = AudioComponentDescription(
    componentType: kAudioUnitType_MusicDevice,
    componentSubType: fourCC("VnSc"),
    componentManufacturer: fourCC("AuMo"),
    componentFlags: 0,
    componentFlagsMask: 0
)

let sem = DispatchSemaphore(value: 0)
AUAudioUnit.instantiate(with: desc, options: .loadOutOfProcess) { au, err in
    defer { sem.signal() }
    if let err = err {
        print("AU instantiate error: \(err)")
        return
    }
    guard let au = au, let tree = au.parameterTree else {
        print("No parameter tree")
        return
    }
    let params = tree.allParameters
    print("\n=== Public AU Parameters (\(params.count)) ===")
    for p in params {
        print("  [\(p.address)] \(p.displayName)  range=\(p.minValue)..\(p.maxValue)  val=\(p.value)  unit=\(p.unitName ?? "")")
    }
}
sem.wait()
