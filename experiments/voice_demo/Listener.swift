// Transcribes speech on this Mac and prints one JSON object per utterance.
//
//   Listener             listen to the microphone
//   Listener FILE...     transcribe audio files instead (for testing)
//
// Audio is neither stored nor sent anywhere. Only an already installed language
// model is used, so nothing is downloaded. The program exits when its standard
// input closes, so the microphone cannot stay open after the demo has ended.

import AVFoundation
import Foundation
import Speech

func fail(_ message: String) -> Never {
    FileHandle.standardError.write(Data((message + "\n").utf8))
    exit(1)
}

func emit(_ text: String) {
    let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
    guard !trimmed.isEmpty,
        let data = try? JSONSerialization.data(withJSONObject: ["text": trimmed])
    else { return }
    FileHandle.standardOutput.write(data + Data("\n".utf8))
}

/// Remembers when unfinished speech last changed, to detect a pause.
actor Pause {
    private var changed: ContinuousClock.Instant?
    func speechChanged() { changed = .now }
    func finished() { changed = nil }
    func hasPaused() -> Bool {
        guard let last = changed, last.duration(to: .now) > .milliseconds(900) else { return false }
        changed = nil
        return true
    }
}

func makeTranscriber() async -> SpeechTranscriber {
    let locale = Locale(identifier: "en_US")
    guard SpeechTranscriber.isAvailable,
        await SpeechTranscriber.installedLocales.contains(where: { $0.identifier == locale.identifier })
    else { fail("The on-device English (US) speech model is not installed.") }
    return SpeechTranscriber(
        locale: locale, transcriptionOptions: [],
        reportingOptions: [.volatileResults, .fastResults], attributeOptions: [])
}

func transcribe(file path: String) async throws {
    let transcriber = await makeTranscriber()
    let analyzer = SpeechAnalyzer(modules: [transcriber])
    let results = Task {
        var text = ""
        for try await result in transcriber.results where result.isFinal {
            text += String(result.text.characters)
        }
        return text
    }
    let file = try AVAudioFile(forReading: URL(fileURLWithPath: path))
    if let end = try await analyzer.analyzeSequence(from: file) {
        try await analyzer.finalizeAndFinish(through: end)
    } else {
        await analyzer.cancelAndFinishNow()
    }
    emit(try await results.value)
}

func listen() async throws {
    guard await AVCaptureDevice.requestAccess(for: .audio) else {
        fail("Microphone access was denied. Allow it in System Settings > Privacy & Security > Microphone.")
    }
    let transcriber = await makeTranscriber()
    let analyzer = SpeechAnalyzer(modules: [transcriber])
    guard let target = await SpeechAnalyzer.bestAvailableAudioFormat(compatibleWith: [transcriber])
    else { fail("No compatible audio format.") }

    let engine = AVAudioEngine()
    let source = engine.inputNode.outputFormat(forBus: 0)
    guard source.sampleRate > 0, let converter = AVAudioConverter(from: source, to: target)
    else { fail("No usable microphone.") }
    // Bounded: if recognition falls behind, the oldest audio is dropped.
    let (stream, input) = AsyncStream.makeStream(
        of: AnalyzerInput.self, bufferingPolicy: .bufferingNewest(100))

    engine.inputNode.installTap(onBus: 0, bufferSize: 4096, format: source) { buffer, _ in
        let ratio = target.sampleRate / source.sampleRate
        let capacity = AVAudioFrameCount(Double(buffer.frameLength) * ratio) + 32
        guard let output = AVAudioPCMBuffer(pcmFormat: target, frameCapacity: capacity) else { return }
        var used = false
        var error: NSError?
        converter.convert(to: output, error: &error) { _, status in
            if used {
                status.pointee = .noDataNow
                return nil
            }
            used = true
            status.pointee = .haveData
            return buffer
        }
        if error == nil, output.frameLength > 0 { input.yield(AnalyzerInput(buffer: output)) }
    }

    let pause = Pause()
    let results = Task {
        var utterance = ""
        for try await result in transcriber.results {
            if result.isFinal {
                utterance += String(result.text.characters)
                await pause.finished()
                emit(utterance)
                utterance = ""
            } else {
                await pause.speechChanged()
            }
        }
    }
    try await analyzer.start(inputSequence: stream)
    engine.prepare()
    try engine.start()
    FileHandle.standardError.write(Data("Listening.\n".utf8))
    Task {
        while true {
            try await Task.sleep(for: .milliseconds(150))
            if await pause.hasPaused() { try await analyzer.finalize(through: nil) }
        }
    }
    try await results.value
}

let files = CommandLine.arguments.dropFirst()
do {
    if files.isEmpty {
        Thread.detachNewThread {
            while !FileHandle.standardInput.availableData.isEmpty {}
            exit(0)
        }
        try await listen()
    } else {
        for file in files { try await transcribe(file: file) }
    }
} catch {
    fail("Speech recognition failed: \(error)")
}
