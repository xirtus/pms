import Foundation
import CoreAudio
import AudioToolbox

guard CommandLine.arguments.count >= 3 else { exit(1) }
let durSec = Double(CommandLine.arguments[1]) ?? 3.0
let outPath = CommandLine.arguments[2]

var propSize: UInt32 = 0
var addr = AudioObjectPropertyAddress(
    mSelector: kAudioHardwarePropertyDevices,
    mScope: kAudioObjectPropertyScopeGlobal,
    mElement: kAudioObjectPropertyElementMain
)
AudioObjectGetPropertyDataSize(AudioObjectID(kAudioObjectSystemObject), &addr, 0, nil, &propSize)
let count = Int(propSize) / MemoryLayout<AudioDeviceID>.size
var devIDs = [AudioDeviceID](repeating: 0, count: count)
AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &addr, 0, nil, &propSize, &devIDs)

var bhID: AudioDeviceID = 0
for id in devIDs {
    var nameAddr = AudioObjectPropertyAddress(
        mSelector: kAudioDevicePropertyDeviceNameCFString,
        mScope: kAudioObjectPropertyScopeGlobal,
        mElement: kAudioObjectPropertyElementMain
    )
    var cfName: Unmanaged<CFString>?
    var sz = UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
    if AudioObjectGetPropertyData(id, &nameAddr, 0, nil, &sz, &cfName) == noErr,
       let name = cfName?.takeRetainedValue() as String?, name.contains("BlackHole 2ch") {
        bhID = id
        break
    }
}
guard bhID != 0 else { fputs("BlackHole 2ch not found\n", stderr); exit(1) }

var asbd = AudioStreamBasicDescription(
    mSampleRate: 48000.0,
    mFormatID: kAudioFormatLinearPCM,
    mFormatFlags: kLinearPCMFormatFlagIsSignedInteger | kLinearPCMFormatFlagIsPacked,
    mBytesPerPacket: 4, mFramesPerPacket: 1, mBytesPerFrame: 4,
    mChannelsPerFrame: 2, mBitsPerChannel: 16, mReserved: 0
)

let targetFrames = Int(durSec * 48000.0)
var pcm = [Int16]()
pcm.reserveCapacity(targetFrames * 2 + 8192)
let lock = NSLock()
var done = false

var procID: AudioDeviceIOProcID?
let st = AudioDeviceCreateIOProcIDWithBlock(&procID, bhID, nil) { _, inInputData, _, _, _ in
    lock.lock()
    defer { lock.unlock() }
    if done { return }
    let abl = UnsafeMutableAudioBufferListPointer(UnsafeMutablePointer(mutating: inInputData))
    guard abl.count > 0, let mData = abl[0].mData else { return }
    let nCh = Int(abl[0].mNumberChannels)
    let nFrames = Int(abl[0].mDataByteSize) / (MemoryLayout<Float>.size * max(1, nCh))
    let fptr = mData.assumingMemoryBound(to: Float.self)
    for i in 0..<nFrames {
        let l = max(-1.0, min(1.0, fptr[i * nCh]))
        let r = nCh > 1 ? max(-1.0, min(1.0, fptr[i * nCh + 1])) : l
        pcm.append(Int16(l * 32767.0))
        pcm.append(Int16(r * 32767.0))
    }
    if pcm.count >= targetFrames * 2 { done = true }
}
guard st == noErr, let pid = procID else { fputs("CreateIOProc failed: \(st)\n", stderr); exit(1) }
AudioDeviceStart(bhID, pid)
while true {
    lock.lock(); let d = done; lock.unlock()
    if d { break }
    Thread.sleep(forTimeInterval: 0.015)
}
AudioDeviceStop(bhID, pid)
AudioDeviceDestroyIOProcID(bhID, pid)

let frames = min(targetFrames, pcm.count / 2)
var extFile: ExtAudioFileRef?
let url = URL(fileURLWithPath: outPath) as CFURL
ExtAudioFileCreateWithURL(url, kAudioFileWAVEType, &asbd, nil, AudioFileFlags.eraseFile.rawValue, &extFile)
pcm.withUnsafeMutableBytes { rawBuf in
    var abl = AudioBufferList(
        mNumberBuffers: 1,
        mBuffers: AudioBuffer(mNumberChannels: 2, mDataByteSize: UInt32(frames * 4), mData: rawBuf.baseAddress)
    )
    ExtAudioFileWrite(extFile!, UInt32(frames), &abl)
}
ExtAudioFileDispose(extFile!)
