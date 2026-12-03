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

/// The last ten seconds of sound. A fixed piece of memory that is written round and round, so
/// a whole day of waiting costs no copying.
struct LastSeconds {
    private let limit: Int
    private var bytes: [UInt8]
    /// How many bytes there have ever been.
    private(set) var total = 0

    init(limit: Int) {
        self.limit = limit
        bytes = [UInt8](repeating: 0, count: limit)
    }

    mutating func append(_ data: Data) {
        let news = data.suffix(limit)
        total += data.count - news.count
        let place = total % limit
        let first = min(news.count, limit - place)
        bytes.replaceSubrange(place..<place + first, with: news.prefix(first))
        bytes.replaceSubrange(0..<news.count - first, with: news.dropFirst(first))
        total += news.count
    }

    /// Everything that is still here from a position on, counted from the beginning of time.
    func from(_ position: Int) -> Data {
        let start = min(max(position, total - limit, 0), total)
        let place = start % limit
        let count = total - start
        let first = min(count, limit - place)
        return Data(bytes[place..<place + first]) + Data(bytes[0..<count - first])
    }

    /// Forgets the sound too, not only that it is there.
    mutating func clear() {
        bytes.withUnsafeMutableBytes { _ = memset_s($0.baseAddress!, $0.count, 0, $0.count) }
        total = 0
    }
}

final class Ears: @unchecked Sendable {
    private let queue = DispatchQueue(label: "voi.ears")
    private let send: ([String: Any]) -> Void
    private let sendAudio: (Data) -> Void
    private let onLevel: (Float) -> Void
    private let onAnswer: (Spoken, Double, Double) -> Void
    private let onApproving: (Bool) -> Void
    private let makeSource: (String) -> SoundSource

    private var device = "default"
    /// For the wake phrase only. "Apply it" is always listened for in English.
    private var language = "en_US"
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
    private var recent = LastSeconds(limit: 10 * 32_000)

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
    func setStandby(words: [[String]]?, device: String, language: String = "en_US") {
        queue.async { [self] in
            if language != self.language {
                self.language = language
                stopRecognising()
            }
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

    /// A locked Mac listens to nothing at all, not even to a conversation that is going on.
    func setLocked(_ on: Bool) {
        queue.async { [self] in
            locked = on
            if on {
                backlog = nil
                capturing = false
            }
            update()
        }
    }

    /// The Mac woke up, or the headphones changed. Sound may have stopped without a word, so
    /// the microphone is opened again if it is wanted.
    func refresh() {
        queue.async { [self] in
            guard source != nil else { return }
            closeSource()
            stopRecognising()
            stopApproving()
            // macOS needs a moment to sort out the new hardware.
            queue.asyncAfter(deadline: .now() + 0.5) { self.update(tries: 5) }
        }
    }

    /// `id` goes back to Python before the first audio, so that old audio still in the
    /// pipe can never be mistaken for new.
    func setCapture(_ on: Bool, id: Int) {
        queue.async { [self] in
            let waiting = backlog
            capturing = on && !locked
            backlog = nil
            update()
            guard on else { return }
            // Only a microphone that is really open may be called "capturing".
            guard capturing, source != nil else {
                hangUp()
                return
            }
            send(["type": "capturing", "id": id])
            if let waiting { sendAudio(waiting) }
        }
    }

    /// Asks Python to end the conversation, because nobody can be heard.
    private func hangUp() {
        send(["type": "menu", "action": "talk", "on": false])
    }

    /// Makes reality match the wishes: microphone open only if needed, recogniser only in
    /// standby. `tries` is how often a microphone that does not open may be tried again.
    private func update(tries: Int = 0) {
        let waiting = standby && !locked
        let recognising = waiting && !capturing && backlog == nil
        if !recognising { stopRecognising() }
        if waiting || capturing {
            if source == nil && !openSource(tries: tries) {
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

    private func openSource(tries: Int) -> Bool {
        round += 1
        let mine = round
        let made = makeSource(device)
        made.onBroken = { [weak self] in self?.refresh() }
        do {
            try made.start { [weak self] buffer in
                self?.queue.async { self?.received(buffer, round: mine) }
            }
        } catch {
            made.stop()
            stopRecognising()
            if tries > 0 {
                queue.asyncAfter(deadline: .now() + 1) { [weak self] in
                    guard let self, self.source == nil else { return }
                    self.update(tries: tries - 1)
                }
                return false
            }
            let talking = capturing
            standby = false
            capturing = false
            if talking { hangUp() }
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
        recent.clear()
        send(["type": "microphone", "open": false])
    }

    private func received(_ buffer: AVAudioPCMBuffer, round: Int) {
        guard round == self.round, let samples = buffer.int16ChannelData else { return }
        let data = Data(bytes: samples[0], count: Int(buffer.frameLength) * 2)
        if let approver {
            approverHeard += Double(buffer.frameLength) / 16_000
            if !approver.feed(buffer) || approver.isOld {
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
            if !recogniser.feed(buffer) || recogniser.isOld {
                stopRecognising()
                startRecognising()
            }
        }
    }

    private func startRecognising() {
        recent.clear()
        recogniser = Recogniser(
            language: language,
            heard: { [weak self] who, words, _ in self?.queue.async { self?.heard(words, from: who) } },
            failed: { [weak self] who, text in
                self?.queue.async {
                    guard let self, self.recogniser === who else { return }
                    self.standby = false
                    self.update()
                    self.send(["type": "menu", "action": "wake", "on": false])
                    self.report(text)
                }
            })
    }

    private func startApproving() {
        approverHeard = 0
        // What was said before this moment is unknown, so it counts as talking until now. The
        // pause before an answer must lie within what this recogniser has heard.
        lastSpeech = 0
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
        if !words.isEmpty {
            lastSpeech = words.last(where: { $0.end != nil })?.end ?? approverHeard
        }
        if let found {
            onAnswer(found.answer, max(0, approverHeard - found.start), max(0, approverHeard - found.end))
        }
    }

    private func stopRecognising() {
        recogniser?.stop()
        recogniser = nil
        recent.clear()
    }

    private func heard(_ words: [HeardWord], from who: Recogniser) {
        guard recogniser === who, let last = matcher?.find(in: words) else { return }
        // No time given? Then keep only what comes from now on, never what came before.
        let position = last.end.map { whole($0 * 16_000) * 2 } ?? recent.total
        backlog = recent.from(position)
        update()
        send(["type": "wake"])
    }

    private func report(_ text: String) {
        send(["type": "problem", "text": text])
    }
}

/// A time in seconds, or nil if it is none. Apple's times can be "invalid" or "endless", and
/// those turn into numbers that are neither small nor big.
func seconds(_ time: CMTime?) -> Double? {
    guard let time, time.isNumeric, time.seconds.isFinite, time.seconds >= 0 else { return nil }
    return time.seconds
}

/// Splits a piece of text into words. Its times belong to the piece: only the first word is
/// known to begin then, and only the last one to end then.
func words(in text: String, from start: Double?, to end: Double?) -> [HeardWord] {
    let found = text.split(separator: " ")
    return found.enumerated().map { index, word in
        HeardWord(text: String(word), end: index == found.count - 1 ? end : nil, start: index == 0 ? start : nil)
    }
}

/// One session with Apple's on-device speech recogniser.
final class Recogniser: @unchecked Sendable {
    private let started = ContinuousClock.now
    private let input: AsyncStream<AnalyzerInput>.Continuation
    private var work: Task<Void, Never>?

    /// Replaced now and then, so that a whole day of standby does not pile up in memory.
    var isOld: Bool { started.duration(to: .now) > .seconds(600) }

    init(
        language: String = "en_US", heard: @escaping (Recogniser, [HeardWord], Bool) -> Void, failed: @escaping (Recogniser, String) -> Void) {
        // If recognition falls behind, audio is lost, and then its clock is wrong. `feed`
        // notices, and the recogniser is replaced by a fresh one.
        let (stream, input) = AsyncStream.makeStream(of: AnalyzerInput.self, bufferingPolicy: .bufferingOldest(400))
        self.input = input
        work = Task { [self] in
            do {
                try await run(stream, language) { heard(self, $0, $1) }
            } catch is CancellationError {
            } catch {
                failed(self, (error as? Problem)?.text ?? "Speech recognition stopped working.")
            }
        }
    }

    /// Returns false if the sound could not be taken, so that later times would be wrong.
    func feed(_ buffer: AVAudioPCMBuffer) -> Bool {
        if case .dropped = input.yield(AnalyzerInput(buffer: buffer)) { return false }
        return true
    }

    func stop() {
        input.finish()
        work?.cancel()
    }

    private func run(_ stream: AsyncStream<AnalyzerInput>, _ language: String, heard: @escaping ([HeardWord], Bool) -> Void) async throws {
        let wanted = Locale(identifier: language)
        guard SpeechTranscriber.isAvailable else {
            throw Problem(text: "The on-device speech model for \(language) is not installed.")
        }
        let supported = await SpeechTranscriber.supportedLocale(equivalentTo: wanted)
        let installed = await SpeechTranscriber.installedLocales
        let locale = supported.flatMap { match in
            installed.first(where: { $0.identifier(.bcp47) == match.identifier(.bcp47) })
        } ?? installed.first(where: { $0.identifier(.bcp47) == wanted.identifier(.bcp47) })
        guard let locale else {
            throw Problem(text: "The on-device speech model for \(language) is not installed.")
        }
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
                        words(
                            in: String(text[run.range].characters), from: seconds(run.audioTimeRange?.start),
                            to: seconds(run.audioTimeRange?.end))
                    }, result.isFinal)
            }
        } catch {
            await analyzer.cancelAndFinishNow()
            throw error
        }
        await analyzer.cancelAndFinishNow()
    }
}
