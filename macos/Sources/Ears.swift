// Decides when to listen, what to keep and what to pass on.
//
// Standby:      audio goes to Apple's recogniser on this Mac, and nowhere else.
// Just woken:   what you say after "Hey Voi" is kept until Python is ready.
// Conversation: audio goes to Python.
//
// Whatever was said before the wake phrase is thrown away. Always.

import AVFoundation
import Foundation
import Speech

final class Ears: @unchecked Sendable {
    private let queue = DispatchQueue(label: "voi.ears")
    private let send: ([String: Any]) -> Void
    private let sendAudio: (Data) -> Void
    private let onLevel: (Float) -> Void
    private let onAnswer: (Spoken, Double, Double) -> Void
    private let onApproving: (Bool) -> Void
    private let makeSource: (String) -> SoundSource

    private var device = "default"
    private var matcher: WakeMatcher?
    private var standby = false
    /// While the screen is locked, whoever is talking may not be the owner of this Mac.
    private var locked = false
    private var capturing = false
    /// Speech since the wake phrase, while Python gets ready. Nil when not just woken.
    private var backlog: Data?
    private var source: SoundSource?
    private var round = 0
    private var recogniser: Recogniser?
    /// Listens for "apply it" while the review window is open. It never opens the microphone
    /// by itself: no conversation and no wake listening means buttons only.
    private var approver: Recogniser?
    private var reviewing = false
    private var approverHeard = 0.0
    private var lastSpeech: Double?
    /// Recent standby audio, so that words after the phrase are not lost.
    private var recent = Data()
    private var recentStart = 0

    private static let recentLimit = 10 * 32_000
    private static let backlogLimit = 10 * 32_000

    init(
        send: @escaping ([String: Any]) -> Void, sendAudio: @escaping (Data) -> Void,
        onLevel: @escaping (Float) -> Void, onAnswer: @escaping (Spoken, Double, Double) -> Void = { _, _, _ in },
        onApproving: @escaping (Bool) -> Void = { _ in }, makeSource: @escaping (String) -> SoundSource
    ) {
        self.send = send
        self.sendAudio = sendAudio
        self.onLevel = onLevel
        self.onAnswer = onAnswer
        self.onApproving = onApproving
        self.makeSource = makeSource
    }

    /// `words` nil means: stop waiting for the phrase.
    func setStandby(words: [[String]]?, device: String) {
        queue.async { [self] in
            if device != self.device {
                self.device = device
                closeSource()
            }
            matcher = words.flatMap(WakeMatcher.init)
            standby = matcher != nil
            if !standby { backlog = nil }
            update()
        }
    }

    /// The review window opened or closed.
    func setReviewing(_ on: Bool) {
        queue.async { [self] in
            reviewing = on
            update()
        }
    }

    /// A locked Mac does not listen for the wake phrase, and its microphone closes.
    func setLocked(_ on: Bool) {
        queue.async { [self] in
            locked = on
            if on { backlog = nil }
            update()
        }
    }

    /// `id` goes back to Python before the first audio, so that old audio still in the
    /// pipe can never be mistaken for new.
    func setCapture(_ on: Bool, id: Int) {
        queue.async { [self] in
            capturing = on
            if on { send(["type": "capturing", "id": id]) }
            if on, let waiting = backlog { sendAudio(waiting) }
            backlog = nil
            update()
        }
    }

    /// Makes reality match the wishes: microphone open only if needed, recogniser only in
    /// standby.
    private func update() {
        let waiting = standby && !locked
        let recognising = waiting && !capturing && backlog == nil
        if !recognising { stopRecognising() }
        if waiting || capturing {
            if source == nil && !openSource() {
                stopApproving()
                return
            }
        } else {
            closeSource()
        }
        if reviewing && !locked && source != nil {
            if approver == nil { startApproving() }
        } else {
            stopApproving()
        }
        if recognising && recogniser == nil { startRecognising() }
    }

    private func openSource() -> Bool {
        round += 1
        let mine = round
        let made = makeSource(device)
        do {
            try made.start { [weak self] buffer in
                self?.queue.async { self?.received(buffer, round: mine) }
            }
        } catch {
            standby = false
            capturing = false
            stopRecognising()
            report((error as? Problem)?.text ?? "The microphone could not be opened.")
            return false
        }
        source = made
        send(["type": "microphone", "open": true])
        return true
    }

    private func closeSource() {
        guard let open = source else { return }
        round += 1  // Pieces still on their way are ignored.
        open.stop()
        source = nil
        recent = Data()
        send(["type": "microphone", "open": false])
    }

    private func received(_ buffer: AVAudioPCMBuffer, round: Int) {
        guard round == self.round, let samples = buffer.int16ChannelData else { return }
        let data = Data(bytes: samples[0], count: Int(buffer.frameLength) * 2)
        if let approver {
            approverHeard += Double(buffer.frameLength) / 16_000
            approver.feed(buffer)
            if approver.isOld {
                stopApproving()
                startApproving()
            }
        }
        if capturing {
            sendAudio(data)
            let loudest = (0..<Int(buffer.frameLength)).reduce(0) { max($0, abs(Int(samples[0][$1]))) }
            onLevel(Float(loudest) / 32_768)
        } else if backlog != nil {
            backlog?.append(data)
            if backlog!.count > Self.backlogLimit {
                // Python never answered. Forget what was said and go back to sleep.
                backlog = nil
                update()
            }
        } else if let recogniser {
            recent.append(data)
            if recent.count > Self.recentLimit {
                let extra = recent.count - Self.recentLimit
                recent = Data(recent.dropFirst(extra))
                recentStart += extra
            }
            recogniser.feed(buffer)
            if recogniser.isOld {
                stopRecognising()
                startRecognising()
            }
        }
    }

    private func startRecognising() {
        recent = Data()
        recentStart = 0
        recogniser = Recogniser(
            heard: { [weak self] who, words, _ in self?.queue.async { self?.heard(words, from: who) } },
            failed: { [weak self] who, text in
                self?.queue.async {
                    guard let self, self.recogniser === who else { return }
                    self.standby = false
                    self.update()
                    self.report(text)
                }
            })
    }

    private func startApproving() {
        approverHeard = 0
        lastSpeech = nil
        approver = Recogniser(
            heard: { [weak self] who, words, isFinal in
                guard isFinal else { return }
                self?.queue.async { self?.answered(words, from: who) }
            },
            failed: { [weak self] who, text in
                self?.queue.async {
                    guard let self, self.approver === who else { return }
                    // The buttons still work. Trying again and again would not help.
                    self.reviewing = false
                    self.stopApproving()
                    self.report(text)
                }
            })
        onApproving(true)
    }

    private func stopApproving() {
        guard let running = approver else { return }
        running.stop()
        approver = nil
        onApproving(false)
    }

    private func answered(_ words: [HeardWord], from who: Recogniser) {
        guard approver === who else { return }
        let found = Spoken.find(in: words, after: lastSpeech)
        lastSpeech = words.last(where: { $0.end != nil })?.end ?? lastSpeech
        if let found {
            onAnswer(found.answer, max(0, approverHeard - found.start), max(0, approverHeard - found.end))
        }
    }

    private func stopRecognising() {
        recogniser?.stop()
        recogniser = nil
        recent = Data()
    }

    private func heard(_ words: [HeardWord], from who: Recogniser) {
        guard recogniser === who, let last = matcher?.find(in: words) else { return }
        // No time given? Then keep only what comes from now on, never what came before.
        let position = last.end.map { Int($0 * 16_000) * 2 } ?? recentStart + recent.count
        let skip = min(max(position - recentStart, 0), recent.count)
        backlog = Data(recent.dropFirst(skip))
        update()
        send(["type": "wake"])
    }

    private func report(_ text: String) {
        send(["type": "problem", "text": text])
    }
}

/// One session with Apple's on-device speech recogniser.
final class Recogniser: @unchecked Sendable {
    private let started = ContinuousClock.now
    private let input: AsyncStream<AnalyzerInput>.Continuation
    private var work: Task<Void, Never>?

    /// Replaced now and then, so that a whole day of standby does not pile up in memory.
    var isOld: Bool { started.duration(to: .now) > .seconds(600) }

    init(heard: @escaping (Recogniser, [HeardWord], Bool) -> Void, failed: @escaping (Recogniser, String) -> Void) {
        // If recognition falls behind, the oldest audio is dropped.
        let (stream, input) = AsyncStream.makeStream(of: AnalyzerInput.self, bufferingPolicy: .bufferingNewest(100))
        self.input = input
        work = Task { [self] in
            do {
                try await run(stream) { heard(self, $0, $1) }
            } catch is CancellationError {
            } catch {
                failed(self, (error as? Problem)?.text ?? "Speech recognition stopped working.")
            }
        }
    }

    func feed(_ buffer: AVAudioPCMBuffer) {
        input.yield(AnalyzerInput(buffer: buffer))
    }

    func stop() {
        input.finish()
        work?.cancel()
    }

    private func run(_ stream: AsyncStream<AnalyzerInput>, heard: @escaping ([HeardWord], Bool) -> Void) async throws {
        let locale = Locale(identifier: "en_US")
        guard SpeechTranscriber.isAvailable,
            await SpeechTranscriber.installedLocales.contains(where: { $0.identifier == locale.identifier })
        else { throw Problem(text: "The on-device English (US) speech model is not installed.") }
        let transcriber = SpeechTranscriber(
            locale: locale, transcriptionOptions: [], reportingOptions: [.volatileResults, .fastResults],
            attributeOptions: [.audioTimeRange])
        guard await SpeechAnalyzer.bestAvailableAudioFormat(compatibleWith: [transcriber]) == voiceFormat else {
            throw Problem(text: "This macOS wants a sound format Voi does not know.")
        }
        let analyzer = SpeechAnalyzer(modules: [transcriber])
        do {
            try await analyzer.start(inputSequence: stream)
            for try await result in transcriber.results {
                let text = result.text
                heard(
                    text.runs.flatMap { run in
                        String(text[run.range].characters).split(separator: " ").map {
                            HeardWord(
                                text: String($0), end: run.audioTimeRange?.end.seconds, start: run.audioTimeRange?.start.seconds)
                        }
                    }, result.isFinal)
            }
        } catch {
            await analyzer.cancelAndFinishNow()
            throw error
        }
        await analyzer.cancelAndFinishNow()
    }
}
