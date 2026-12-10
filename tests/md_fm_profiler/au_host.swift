import Foundation
import AVFoundation
import AudioToolbox

func fourCC(_ s: String) -> OSType {
    precondition(s.utf8.count == 4)
    var result: OSType = 0
    for b in s.utf8 {
        result = (result << 8) | OSType(b)
    }
    return result
}

struct ParamSetting: Codable {
    let address: UInt64?
    let identifier: String?
    let displayName: String?
    let value: Float
}

struct MidiEventSpec: Codable {
    let timeSec: Double
    let bytes: [UInt8]
    let cable: UInt8?
}

struct Scenario: Codable {
    let sampleRate: Double?
    let durationSec: Double
    let blockSize: Int?
    let offline: Bool?
    let presetNumber: Int?
    let params: [ParamSetting]?
    let events: [MidiEventSpec]
    let outWav: String?
}

struct BatchSpec: Codable {
    let sampleRate: Double?
    let blockSize: Int?
    let offline: Bool?
    let resetBetween: Bool?
    let scenarios: [Scenario]
}

struct ParamInfo: Codable {
    let address: UInt64
    let identifier: String
    let displayName: String
    let keyPath: String
    let minValue: Float
    let maxValue: Float
    let value: Float
    let unit: UInt32
    let unitName: String?
    let valueStrings: [String]?
    let defaultString: String
    let sampleStrings: [String]
}

struct PresetInfo: Codable {
    let number: Int
    let name: String
}

struct DumpOutput: Codable {
    let componentName: String
    let manufacturer: String
    let parameterCount: Int
    let factoryPresets: [PresetInfo]
    let parameters: [ParamInfo]
}

func collectParams(node: AUParameterNode, prefix: String, out: inout [ParamInfo]) {
    if let group = node as? AUParameterGroup {
        let nextPrefix = prefix.isEmpty ? group.identifier : "\(prefix)/\(group.identifier)"
        for child in group.children {
            collectParams(node: child, prefix: nextPrefix, out: &out)
        }
    } else if let p = node as? AUParameter {
        let kp = prefix.isEmpty ? p.identifier : "\(prefix)/\(p.identifier)"
        var defVal = p.value
        let defStr = p.string(fromValue: &defVal)
        var samples: [String] = []
        for frac: Float in [0.0, 0.25, 0.5, 0.75, 1.0] {
            var v = p.minValue + frac * (p.maxValue - p.minValue)
            samples.append(p.string(fromValue: &v))
        }
        out.append(ParamInfo(
            address: p.address,
            identifier: p.identifier,
            displayName: p.displayName,
            keyPath: kp,
            minValue: p.minValue,
            maxValue: p.maxValue,
            value: p.value,
            unit: p.unit.rawValue,
            unitName: p.unitName,
            valueStrings: p.valueStrings,
            defaultString: defStr,
            sampleStrings: samples
        ))
    }
}

func instantiateChipsynthMD(outOfProcess: Bool = false) throws -> AUAudioUnit {
    let desc = AudioComponentDescription(
        componentType: fourCC("aumu"),
        componentSubType: fourCC("PCS4"),
        componentManufacturer: fourCC("PLOG"),
        componentFlags: 0,
        componentFlagsMask: 0
    )
    let sema = DispatchSemaphore(value: 0)
    var loadedUnit: AUAudioUnit?
    var loadError: Error?
    let opts: AudioComponentInstantiationOptions = outOfProcess ? [.loadOutOfProcess] : []
    AUAudioUnit.instantiate(with: desc, options: opts) { unit, err in
        loadedUnit = unit
        loadError = err
        sema.signal()
    }
    let waitResult = sema.wait(timeout: .now() + 30.0)
    if waitResult == .timedOut {
        throw NSError(domain: "MdFmHost", code: 1, userInfo: [NSLocalizedDescriptionKey: "Timed out instantiating chipsynth MD AU"])
    }
    if let err = loadError {
        throw err
    }
    guard let au = loadedUnit else {
        throw NSError(domain: "MdFmHost", code: 2, userInfo: [NSLocalizedDescriptionKey: "AUAudioUnit was nil"])
    }
    RunLoop.main.run(until: Date().addingTimeInterval(1.0))
    return au
}

func applyParams(_ settings: [ParamSetting], to au: AUAudioUnit) {
    guard let tree = au.parameterTree else { return }
    let all = tree.allParameters
    for s in settings {
        if let addr = s.address, let p = tree.parameter(withAddress: addr) {
            p.value = s.value
        } else if let ident = s.identifier, let p = all.first(where: { $0.identifier == ident }) {
            p.value = s.value
        } else if let name = s.displayName, let p = all.first(where: { $0.displayName == name }) {
            p.value = s.value
        } else {
            fputs("Warning: parameter not found: \(s)\n", stderr)
        }
    }
}

/// Write 24-bit signed PCM WAV (directly compatible with Python `wave` and `studio_eq.py`).
func writeWavPCM24(path: String, sampleRate: Double, left: [Float], right: [Float]) throws {
    let numFrames = min(left.count, right.count)
    let numChannels: UInt16 = 2
    let bitsPerSample: UInt16 = 24
    let blockAlign = numChannels * (bitsPerSample / 8)
    let byteRate = UInt32(sampleRate) * UInt32(blockAlign)
    let dataSize = UInt32(numFrames) * UInt32(blockAlign)
    let chunkSize = 36 + dataSize

    var data = Data(capacity: Int(44 + dataSize))
    func appendStr(_ s: String) { data.append(contentsOf: s.utf8) }
    func appendU32(_ v: UInt32) { var le = v.littleEndian; withUnsafeBytes(of: &le) { data.append(contentsOf: $0) } }
    func appendU16(_ v: UInt16) { var le = v.littleEndian; withUnsafeBytes(of: &le) { data.append(contentsOf: $0) } }

    appendStr("RIFF")
    appendU32(chunkSize)
    appendStr("WAVE")
    appendStr("fmt ")
    appendU32(16)
    appendU16(1) // PCM
    appendU16(numChannels)
    appendU32(UInt32(sampleRate))
    appendU32(byteRate)
    appendU16(blockAlign)
    appendU16(bitsPerSample)
    appendStr("data")
    appendU32(dataSize)

    var bytes = [UInt8](repeating: 0, count: numFrames * 6)
    for i in 0..<numFrames {
        let cl = max(-1.0, min(1.0, left[i]))
        let cr = max(-1.0, min(1.0, right[i]))
        let il = Int32(round(Double(cl) * 8388607.0))
        let ir = Int32(round(Double(cr) * 8388607.0))
        let base = i * 6
        bytes[base + 0] = UInt8(truncatingIfNeeded: il & 0xFF)
        bytes[base + 1] = UInt8(truncatingIfNeeded: (il >> 8) & 0xFF)
        bytes[base + 2] = UInt8(truncatingIfNeeded: (il >> 16) & 0xFF)
        bytes[base + 3] = UInt8(truncatingIfNeeded: ir & 0xFF)
        bytes[base + 4] = UInt8(truncatingIfNeeded: (ir >> 8) & 0xFF)
        bytes[base + 5] = UInt8(truncatingIfNeeded: (ir >> 16) & 0xFF)
    }
    data.append(contentsOf: bytes)
    try data.write(to: URL(fileURLWithPath: path))
}

func renderScenario(au: AUAudioUnit, scenario: Scenario, outPath: String, alreadyAllocated: Bool) throws {
    let sampleRate = scenario.sampleRate ?? 48000.0
    let blockSize = UInt32(scenario.blockSize ?? 512)
    let offline = scenario.offline ?? true

    if !alreadyAllocated {
        au.shouldBypassEffect = false
        au.isRenderingOffline = offline
        au.maximumFramesToRender = blockSize
        guard let format = AVAudioFormat(standardFormatWithSampleRate: sampleRate, channels: 2) else {
            throw NSError(domain: "MdFmHost", code: 3, userInfo: [NSLocalizedDescriptionKey: "Failed to create format"])
        }
        try au.outputBusses[0].setFormat(format)
        try au.allocateRenderResources()
        RunLoop.main.run(until: Date().addingTimeInterval(0.3))
    }

    if let presetNum = scenario.presetNumber, let presets = au.factoryPresets {
        if let match = presets.first(where: { $0.number == presetNum }) {
            au.currentPreset = match
            RunLoop.main.run(until: Date().addingTimeInterval(0.05))
        }
    }

    if let params = scenario.params {
        applyParams(params, to: au)
    }

    let totalFrames = Int(ceil(scenario.durationSec * sampleRate))
    var outL = [Float](repeating: 0, count: totalFrames)
    var outR = [Float](repeating: 0, count: totalFrames)

    let sortedEvents = scenario.events.sorted { $0.timeSec < $1.timeSec }
    var eventIdx = 0

    let midiBlock = au.scheduleMIDIEventBlock
    let renderBlock = au.renderBlock

    var bufL = [Float](repeating: 0, count: Int(blockSize))
    var bufR = [Float](repeating: 0, count: Int(blockSize))

    var currentFrame: Int = 0
    while currentFrame < totalFrames {
        let framesThisBlock = min(Int(blockSize), totalFrames - currentFrame)
        let blockEnd = currentFrame + framesThisBlock

        while eventIdx < sortedEvents.count {
            let ev = sortedEvents[eventIdx]
            let evSample = Int(round(ev.timeSec * sampleRate))
            if evSample >= blockEnd {
                break
            }
            if let mb = midiBlock, !ev.bytes.isEmpty {
                let sampleTime = AUEventSampleTime(max(evSample, currentFrame))
                let cable = ev.cable ?? 0
                ev.bytes.withUnsafeBufferPointer { ptr in
                    if let base = ptr.baseAddress {
                        mb(sampleTime, cable, ev.bytes.count, base)
                    }
                }
            }
            eventIdx += 1
        }

        for i in 0..<framesThisBlock {
            bufL[i] = 0
            bufR[i] = 0
        }

        var flags = AudioUnitRenderActionFlags()
        var ts = AudioTimeStamp()
        ts.mFlags = .sampleTimeValid
        ts.mSampleTime = Float64(currentFrame)

        let status: OSStatus = bufL.withUnsafeMutableBytes { rawL in
            bufR.withUnsafeMutableBytes { rawR in
                let ablSize = MemoryLayout<AudioBufferList>.size + MemoryLayout<AudioBuffer>.size
                let rawABL = UnsafeMutableRawPointer.allocate(byteCount: ablSize, alignment: MemoryLayout<AudioBufferList>.alignment)
                defer { rawABL.deallocate() }
                let abl = rawABL.bindMemory(to: AudioBufferList.self, capacity: 1)
                abl.pointee.mNumberBuffers = 2
                let bufs = UnsafeMutableAudioBufferListPointer(abl)
                bufs[0] = AudioBuffer(
                    mNumberChannels: 1,
                    mDataByteSize: UInt32(framesThisBlock * MemoryLayout<Float>.size),
                    mData: rawL.baseAddress
                )
                bufs[1] = AudioBuffer(
                    mNumberChannels: 1,
                    mDataByteSize: UInt32(framesThisBlock * MemoryLayout<Float>.size),
                    mData: rawR.baseAddress
                )
                return renderBlock(&flags, &ts, UInt32(framesThisBlock), 0, abl, nil)
            }
        }

        if status != noErr {
            throw NSError(domain: "MdFmHost", code: Int(status), userInfo: [NSLocalizedDescriptionKey: "renderBlock failed with OSStatus \(status)"])
        }

        for i in 0..<framesThisBlock {
            outL[currentFrame + i] = bufL[i]
            outR[currentFrame + i] = bufR[i]
        }
        currentFrame += framesThisBlock
    }

    try writeWavPCM24(path: outPath, sampleRate: sampleRate, left: outL, right: outR)
}

func main() throws {
    let args = CommandLine.arguments
    if args.count < 2 {
        fputs("Usage:\n  md_fm_host list-params <out.json>\n  md_fm_host render <scenario.json> <out.wav>\n  md_fm_host render-batch <batch.json>\n", stderr)
        exit(1)
    }

    let cmd = args[1]
    switch cmd {
    case "list-params":
        guard args.count >= 3 else { exit(1) }
        let outPath = args[2]
        let au = try instantiateChipsynthMD(outOfProcess: false)
        var params: [ParamInfo] = []
        if let tree = au.parameterTree {
            collectParams(node: tree, prefix: "", out: &params)
        }
        let presets = (au.factoryPresets ?? []).map { PresetInfo(number: $0.number, name: $0.name) }
        let dump = DumpOutput(
            componentName: au.audioUnitName ?? "chipsynth MD",
            manufacturer: au.manufacturerName ?? "Plogue",
            parameterCount: params.count,
            factoryPresets: presets,
            parameters: params
        )
        let enc = JSONEncoder()
        enc.outputFormatting = [.prettyPrinted, .sortedKeys]
        let data = try enc.encode(dump)
        try data.write(to: URL(fileURLWithPath: outPath))
        print("Wrote \(params.count) parameters and \(presets.count) presets to \(outPath)")

    case "render":
        guard args.count >= 4 else { exit(1) }
        let scenarioData = try Data(contentsOf: URL(fileURLWithPath: args[2]))
        let scenario = try JSONDecoder().decode(Scenario.self, from: scenarioData)
        let au = try instantiateChipsynthMD(outOfProcess: false)
        try renderScenario(au: au, scenario: scenario, outPath: args[3], alreadyAllocated: false)
        au.deallocateRenderResources()
        print("Rendered \(args[3])")

    case "render-batch":
        guard args.count >= 3 else { exit(1) }
        let batchData = try Data(contentsOf: URL(fileURLWithPath: args[2]))
        let batch = try JSONDecoder().decode(BatchSpec.self, from: batchData)
        let au = try instantiateChipsynthMD(outOfProcess: false)
        let sampleRate = batch.sampleRate ?? 48000.0
        let blockSize = UInt32(batch.blockSize ?? 512)
        let offline = batch.offline ?? true
        au.shouldBypassEffect = false
        au.isRenderingOffline = offline
        au.maximumFramesToRender = blockSize
        guard let format = AVAudioFormat(standardFormatWithSampleRate: sampleRate, channels: 2) else {
            throw NSError(domain: "MdFmHost", code: 3, userInfo: [NSLocalizedDescriptionKey: "Failed to create format"])
        }
        try au.outputBusses[0].setFormat(format)
        try au.allocateRenderResources()
        RunLoop.main.run(until: Date().addingTimeInterval(0.3))
        for (idx, sc) in batch.scenarios.enumerated() {
            guard let outWav = sc.outWav else {
                throw NSError(domain: "MdFmHost", code: 4, userInfo: [NSLocalizedDescriptionKey: "Batch scenario \(idx) missing outWav"])
            }
            if idx > 0 && (batch.resetBetween ?? true) {
                au.reset()
            }
            try renderScenario(au: au, scenario: sc, outPath: outWav, alreadyAllocated: true)
            print("[\(idx+1)/\(batch.scenarios.count)] Rendered \(outWav)")
        }
        au.deallocateRenderResources()

    default:
        fputs("Unknown command: \(cmd)\n", stderr)
        exit(1)
    }
}

do {
    try main()
} catch {
    fputs("Error: \(error)\n", stderr)
    exit(1)
}
