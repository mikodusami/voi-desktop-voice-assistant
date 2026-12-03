// The microphone, or an audio file pretending to be one.
//
// Either way, out come small pieces of 16 kHz, 16-bit, mono audio. Nothing is recorded to
// disk. The file version exists so that tests never need your real microphone.

import AVFoundation
import CoreAudio
import Foundation

let voiceFormat = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16_000, channels: 1, interleaved: true)!

struct Problem: Error {
    let text: String
}

protocol SoundSource: AnyObject {
    /// Called once if the sound stops by itself, from any thread.
    var onBroken: (() -> Void)? { get set }
    func start(_ receive: @escaping (AVAudioPCMBuffer) -> Void) throws
    func stop()
}

/// Converts whatever the hardware delivers into `voiceFormat`.
final class Converter {
    private let converter: AVAudioConverter
    private let ratio: Double

    init(from source: AVAudioFormat) throws {
        guard source.sampleRate > 0, let made = AVAudioConverter(from: source, to: voiceFormat) else {
            throw Problem(text: "The microphone's sound format is unusable.")
        }
        converter = made
        ratio = voiceFormat.sampleRate / source.sampleRate
    }

    func convert(_ buffer: AVAudioPCMBuffer) -> AVAudioPCMBuffer? {
        let capacity = AVAudioFrameCount(Double(buffer.frameLength) * ratio) + 32
        guard let output = AVAudioPCMBuffer(pcmFormat: voiceFormat, frameCapacity: capacity) else { return nil }
        var used = false
        var error: NSError?
        converter.convert(to: output, error: &error) { _, status in
            status.pointee = used ? .noDataNow : .haveData
            defer { used = true }
            return used ? nil : buffer
        }
        return error == nil && output.frameLength > 0 ? output : nil
    }
}

final class Microphone: SoundSource {
    private let name: String
    private var engine: AVAudioEngine?
    private var watcher: NSObjectProtocol?
    var onBroken: (() -> Void)?

    /// `name` is a device name, or "default" for the Mac's own choice.
    init(name: String) {
        self.name = name
    }

    func start(_ receive: @escaping (AVAudioPCMBuffer) -> Void) throws {
        stop()
        let engine = AVAudioEngine()
        if name != "default" {
            guard var device = Self.device(named: name), let unit = engine.inputNode.audioUnit,
                AudioUnitSetProperty(
                    unit, kAudioOutputUnitProperty_CurrentDevice, kAudioUnitScope_Global, 0,
                    &device, UInt32(MemoryLayout<AudioDeviceID>.size)) == noErr
            else { throw Problem(text: "The chosen microphone is not available.") }
        }
        let format = engine.inputNode.outputFormat(forBus: 0)
        let converter = try Converter(from: format)
        engine.inputNode.installTap(onBus: 0, bufferSize: 2048, format: format) { buffer, _ in
            if let ready = converter.convert(buffer) { receive(ready) }
        }
        engine.prepare()
        do { try engine.start() } catch {
            engine.inputNode.removeTap(onBus: 0)
            throw Problem(text: "The microphone could not be opened.")
        }
        self.engine = engine
        // Other headphones, or a Bluetooth headset that starts a call: macOS stops the
        // engine and says nothing but this.
        watcher = NotificationCenter.default.addObserver(
            forName: .AVAudioEngineConfigurationChange, object: engine, queue: nil
        ) { [weak self, weak engine] _ in
            if engine?.isRunning != true { self?.onBroken?() }
        }
    }

    func stop() {
        if let watcher { NotificationCenter.default.removeObserver(watcher) }
        watcher = nil
        engine?.inputNode.removeTap(onBus: 0)
        engine?.stop()
        engine = nil
    }

    private static func device(named name: String) -> AudioDeviceID? {
        var address = AudioObjectPropertyAddress(
            mSelector: kAudioHardwarePropertyDevices, mScope: kAudioObjectPropertyScopeGlobal,
            mElement: kAudioObjectPropertyElementMain)
        let system = AudioObjectID(kAudioObjectSystemObject)
        var size = UInt32(0)
        guard AudioObjectGetPropertyDataSize(system, &address, 0, nil, &size) == noErr else { return nil }
        var devices = [AudioDeviceID](repeating: 0, count: Int(size) / MemoryLayout<AudioDeviceID>.size)
        guard AudioObjectGetPropertyData(system, &address, 0, nil, &size, &devices) == noErr else { return nil }
        return devices.first { Self.name(of: $0) == name && Self.hasInput($0) }
    }

    /// The name of the Mac's own choice, if there is one.
    static var usualName: String {
        var address = AudioObjectPropertyAddress(
            mSelector: kAudioHardwarePropertyDefaultInputDevice, mScope: kAudioObjectPropertyScopeGlobal,
            mElement: kAudioObjectPropertyElementMain)
        var device = AudioDeviceID(0)
        var size = UInt32(MemoryLayout<AudioDeviceID>.size)
        guard AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &address, 0, nil, &size, &device) == noErr, device != 0
        else { return "No microphone" }
        return name(of: device) ?? "Unknown"
    }

    private static func name(of device: AudioDeviceID) -> String? {
        var address = AudioObjectPropertyAddress(
            mSelector: kAudioObjectPropertyName, mScope: kAudioObjectPropertyScopeGlobal,
            mElement: kAudioObjectPropertyElementMain)
        var name: Unmanaged<CFString>?
        var size = UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
        guard AudioObjectGetPropertyData(device, &address, 0, nil, &size, &name) == noErr else { return nil }
        return name?.takeRetainedValue() as String?
    }

    private static func hasInput(_ device: AudioDeviceID) -> Bool {
        var address = AudioObjectPropertyAddress(
            mSelector: kAudioDevicePropertyStreams, mScope: kAudioObjectPropertyScopeInput,
            mElement: kAudioObjectPropertyElementMain)
        var size = UInt32(0)
        return AudioObjectGetPropertyDataSize(device, &address, 0, nil, &size) == noErr && size > 0
    }
}

/// Plays a file into the app at normal speed, followed by silence, like a real room.
final class FileSource: SoundSource {
    private let path: String
    private let queue = DispatchQueue(label: "voi.file")
    private var timer: DispatchSourceTimer?
    var onBroken: (() -> Void)?

    init(path: String) {
        self.path = path
    }

    func start(_ receive: @escaping (AVAudioPCMBuffer) -> Void) throws {
        stop()
        let file = try AVAudioFile(forReading: URL(fileURLWithPath: path))
        let converter = try Converter(from: file.processingFormat)
        let step = AVAudioFrameCount(file.processingFormat.sampleRate / 10)
        let timer = DispatchSource.makeTimerSource(queue: queue)
        timer.schedule(deadline: .now(), repeating: .milliseconds(100))
        timer.setEventHandler {
            guard let piece = AVAudioPCMBuffer(pcmFormat: file.processingFormat, frameCapacity: step) else { return }
            try? file.read(into: piece, frameCount: step)
            if piece.frameLength == 0 {
                let silence = AVAudioPCMBuffer(pcmFormat: voiceFormat, frameCapacity: 1600)!
                silence.frameLength = 1600
                memset(silence.int16ChannelData![0], 0, 3200)
                receive(silence)
            } else if let ready = converter.convert(piece) {
                receive(ready)
            }
        }
        timer.resume()
        self.timer = timer
    }

    func stop() {
        timer?.cancel()
        timer = nil
    }
}
