// The review window: what Claude wants to change, and your buttons.
//
// It shows exactly what Python sent and offers its buttons only once everything has
// arrived. A click, or a phrase that this Mac understood by itself, goes back to Python with
// the fingerprint of what was shown. Python decides. Like every window of Voi, it never
// takes your keyboard.

import AppKit
import SwiftUI

struct ReviewFile: Equatable {
    let path, kind: String
    let added, removed: Int
}

struct Review: Equatable {
    var id = ""
    var digest = ""
    var title = ""
    var folder = ""
    var state = ""
    var verdict = ""
    var passed = false
    var warnings: [String] = []
    var files: [ReviewFile] = []
    var total = 0
    var always = false
    var canHear = false
    var note = ""

    init() {}

    init(_ message: [String: Any]) {
        func text(_ key: String) -> String { message[key] as? String ?? "" }
        id = text("id")
        digest = text("digest")
        title = text("title")
        folder = text("folder")
        state = text("state")
        verdict = text("verdict")
        note = text("note")
        passed = message["passed"] as? Bool ?? false
        warnings = message["warnings"] as? [String] ?? []
        total = message["total"] as? Int ?? 0
        always = message["always"] as? Bool ?? false
        canHear = message["can_hear"] as? Bool ?? false
        files = (message["files"] as? [[String: Any]] ?? []).map {
            ReviewFile(
                path: $0["path"] as? String ?? "", kind: $0["kind"] as? String ?? "",
                added: $0["added"] as? Int ?? 0, removed: $0["removed"] as? Int ?? 0)
        }
    }
}

/// What you can say while the window is open. Only these phrases, and only on their own.
enum Spoken: String {
    case apply, discard, undo

    static let phrases: [(words: [String], answer: Spoken)] = [
        (["apply", "it"], .apply), (["apply", "them"], .apply), (["apply", "the", "changes"], .apply),
        (["discard", "it"], .discard), (["discard", "them"], .discard), (["discard", "the", "changes"], .discard),
        (["undo", "it"], .undo), (["undo", "that"], .undo), (["undo", "the", "changes"], .undo),
    ]

    /// How long it must have been quiet before the phrase. So "don't apply it", or "should I
    /// apply it", is never mistaken for a yes.
    static let pause = 0.8

    /// Nobody takes longer to say "apply". Apple counts the silence before a word as part of
    /// it, so a word's beginning is worked out from its end.
    static let longestWord = 0.7

    /// Whether an answer makes sense for changes in this state.
    func fits(_ state: String) -> Bool {
        self == .undo ? state == "applied" || state == "applying" : state == "waiting"
    }

    /// Finds a phrase at the very end of finished speech. `last` is when the speech before
    /// it ended. Words without times count as no.
    static func find(in heard: [HeardWord], after last: Double?) -> (answer: Spoken, start: Double, end: Double)? {
        let words = heard.filter { !WakeMatcher.clean($0.text).isEmpty }
        for (phrase, answer) in phrases where words.count >= phrase.count {
            let tail = words.suffix(phrase.count)
            guard tail.map({ WakeMatcher.clean($0.text) }) == phrase, let said = tail.first?.start, let end = tail.last?.end,
                said.isFinite, end.isFinite, said <= end
            else { continue }
            // Without an end for its first word, the earliest possible moment counts. That is
            // the careful choice: more of Voi's own speech can overlap with it.
            let start = tail.first?.end.map { $0.isFinite ? max(said, $0 - longestWord) : said } ?? said
            let before = words.dropLast(phrase.count)
            if !before.isEmpty && before.last?.end == nil { return nil }
            // "At least", not "less than", so that a broken number counts as no.
            if let silence = before.last?.end ?? last, !(start - silence >= pause) { return nil }
            return (answer, start, end)
        }
        return nil
    }
}

@MainActor
final class ReviewModel: ObservableObject {
    @Published var review = Review()
    @Published var lines: [String] = []
    /// Everything has arrived, and no answer is on its way.
    @Published var ready = false
    @Published var hears = false
}

struct ReviewView: View {
    @ObservedObject var model: ReviewModel
    var answer: (String) -> Void = { _ in }
    /// Pictures cannot draw a scrolling area, so they get the first lines only.
    var forPicture = false
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let ink = Ink.of(scheme)
        VStack(alignment: .leading, spacing: 0) {
            header(ink)
            Rectangle().fill(ink.line).frame(height: 1)
            summary(ink).padding(20)
            Rectangle().fill(ink.line).frame(height: 1)
            if forPicture {
                diff(Array(model.lines.prefix(16)), ink)
            } else {
                ScrollView([.vertical]) { diff(model.lines, ink) }.frame(height: 340)
            }
            Rectangle().fill(ink.line).frame(height: 1)
            footer(ink).padding(.horizontal, 20).padding(.vertical, 14)
        }
        .frame(width: 780)
        .background(RoundedRectangle(cornerRadius: 16, style: .continuous).fill(ink.surface))
        .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous).strokeBorder(ink.line))
        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
    }

    private func header(_ ink: Ink) -> some View {
        HStack(spacing: 8) {
            Text("Review").font(.system(size: 16, weight: .bold)).foregroundStyle(ink.primary)
            Text(model.review.state.capitalized).font(.system(size: 12, weight: .medium))
                .foregroundStyle(ink.accent).padding(.horizontal, 10).padding(.vertical, 4)
                .background(Capsule().fill(ink.track))
            Spacer()
            Button { answer("close") } label: {
                Image(systemName: "xmark").font(.system(size: 11, weight: .bold)).foregroundStyle(ink.secondary)
                    .frame(width: 26, height: 26).background(Circle().fill(ink.line)).contentShape(Circle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("Close")
        }
        .padding(.horizontal, 20)
        .frame(height: 52)
    }

    private func summary(_ ink: Ink) -> some View {
        let review = model.review
        return VStack(alignment: .leading, spacing: 8) {
            Text(review.title).font(.system(size: 22, weight: .semibold)).foregroundStyle(ink.primary).lineLimit(2)
            Text(review.folder).font(.system(size: 12)).foregroundStyle(ink.secondary).lineLimit(1).truncationMode(.middle)
            HStack(spacing: 6) {
                Image(systemName: review.passed ? "checkmark.circle.fill" : "exclamationmark.triangle.fill")
                    .foregroundStyle(review.passed ? Ink.hex(0x12805C) : Ink.hex(0xFBB315))
                Text(review.verdict).foregroundStyle(ink.primary)
            }
            .font(.system(size: 13, weight: .semibold))
            ForEach(review.warnings, id: \.self) { warning in
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(Ink.hex(0xFBB315))
                    Text(warning).foregroundStyle(ink.primary)
                }
                .font(.system(size: 13))
            }
            VStack(spacing: 4) {
                ForEach(Array(review.files.prefix(6).enumerated()), id: \.offset) { _, file in
                    HStack {
                        Text(file.path).lineLimit(1).truncationMode(.middle).foregroundStyle(ink.primary)
                        Spacer()
                        Text("\(file.kind), +\(file.added) \u{2212}\(file.removed)").monospacedDigit().foregroundStyle(ink.secondary)
                    }
                }
                if review.total > 6 {
                    Text("and \(review.total - 6) more, all listed below").foregroundStyle(ink.secondary)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
            }
            .font(.system(size: 12)).padding(.top, 4)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func diff(_ lines: [String], _ ink: Ink) -> some View {
        LazyVStack(alignment: .leading, spacing: 0) {
            ForEach(lines.indices, id: \.self) { index in
                let line = lines[index]
                let (color, back) = Self.look(of: line, ink)
                Text(line.isEmpty ? " " : line).font(.system(size: 11, design: .monospaced)).foregroundStyle(color)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.horizontal, 20).padding(.vertical, 1).background(back)
            }
        }
        .padding(.vertical, 8)
    }

    /// The + and - stay visible, so nothing depends on seeing colours.
    static func look(of line: String, _ ink: Ink) -> (Color, Color) {
        if line.hasPrefix("=== ") { return (ink.accent, ink.track) }
        if line.hasPrefix("+") { return (ink.primary, Ink.hex(0x12A06E).opacity(0.18)) }
        if line.hasPrefix("-") { return (ink.primary, Ink.hex(0xDC3C3D).opacity(0.16)) }
        return (ink.secondary, .clear)
    }

    private func footer(_ ink: Ink) -> some View {
        let review = model.review
        let waiting = review.state == "waiting"
        let undoable = review.state == "applied" || review.state == "applying"
        return VStack(alignment: .leading, spacing: 10) {
            if !review.note.isEmpty {
                Text(review.note).font(.system(size: 13, weight: .medium)).foregroundStyle(ink.primary)
            }
            HStack(spacing: 10) {
                if waiting {
                    button("Apply", strong: true, ink) { answer("apply") }
                    button("Discard", strong: false, ink) { answer("discard") }
                }
                if undoable { button("Undo", strong: false, ink) { answer("undo") } }
                Text(hint(waiting: waiting, undoable: undoable)).font(.system(size: 12)).foregroundStyle(ink.secondary)
                Spacer()
                Button { answer(review.always ? "ask" : "always") } label: {
                    HStack(spacing: 6) {
                        Image(systemName: review.always ? "checkmark.square.fill" : "square").foregroundStyle(ink.accent)
                        Text("Always apply here if tests pass").foregroundStyle(ink.primary)
                    }
                    .font(.system(size: 12)).contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityValue(review.always ? "on" : "off")
            }
            .disabled(!model.ready)
            .opacity(model.ready ? 1 : 0.5)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func hint(waiting: Bool, undoable: Bool) -> String {
        guard model.hears, model.review.canHear, waiting || undoable else { return "" }
        return waiting ? "or say \u{201C}apply it\u{201D} or \u{201C}discard it\u{201D}" : "or say \u{201C}undo that\u{201D}"
    }

    private func button(_ title: String, strong: Bool, _ ink: Ink, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(title).font(.system(size: 13, weight: .semibold))
                .foregroundStyle(strong ? Color.white : ink.primary)
                .padding(.horizontal, 18).frame(height: 32)
                .background(RoundedRectangle(cornerRadius: 8).fill(strong ? Ink.hex(0x0052FF) : ink.line))
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }
}

@MainActor
final class ReviewWindow {
    let model = ReviewModel()
    private let send: ([String: Any]) -> Void
    private let onVisible: (Bool) -> Void
    private var panel: FloatingPanel!
    private var host: ClickableHost<ReviewView>!
    private var text = ""

    init(send: @escaping ([String: Any]) -> Void, onVisible: @escaping (Bool) -> Void = { _ in }) {
        self.send = send
        self.onVisible = onVisible
        host = ClickableHost(rootView: ReviewView(model: model) { [weak self] in self?.click($0) })
        panel = FloatingPanel(content: host)
        panel.ignoresMouseEvents = false
        panel.isMovableByWindowBackground = true
    }

    var isVisible: Bool { panel.isVisible }
    /// The real window, for photographs.
    var shown: NSWindow { panel }
    var hasKeyboard: Bool { panel.isKeyWindow }

    /// Nil follows the Mac.
    func setAppearance(_ name: NSAppearance.Name?) {
        panel.appearance = name.flatMap(NSAppearance.init(named:))
    }

    /// Counts messages, so that an old "try again" cannot wake up a newer window.
    private var turn = 0
    /// Monotonic timestamp when the window became ready, to ignore accidental clicks.
    private var shownAt = ContinuousClock.now
    static let tooSoon = 0.7

    func begin(_ review: Review) {
        turn += 1
        model.ready = false
        text = ""
        model.lines = []
        model.review = review
    }

    func add(_ piece: String) { text += piece }

    /// Everything is here. Only now does the window appear and take answers.
    func finish(_ id: String) {
        guard id == model.review.id, !id.isEmpty else { return }
        model.lines = text.components(separatedBy: "\n")
        text = ""
        model.ready = true
        shownAt = .now
        let size = host.fittingSize
        if let screen = (NSScreen.main ?? NSScreen.screens.first)?.visibleFrame {
            let place = isVisible
                ? NSPoint(x: panel.frame.minX, y: max(screen.minY, panel.frame.maxY - size.height))
                : NSPoint(x: screen.midX - size.width / 2, y: max(screen.minY, screen.maxY - size.height - 70))
            panel.setFrame(NSRect(origin: place, size: size), display: true)
        }
        panel.orderFrontRegardless()
        onVisible(true)
    }

    func click(_ action: String) {
        if (action == "apply" || action == "always") && shownAt.duration(to: .now) < .seconds(Self.tooSoon) {
            return
        }
        if action == "close" {
            panel.orderOut(nil)
            text = ""
            model.lines = []
            onVisible(false)
        }
        reply(action, by: "button", began: 0, ended: 0)
    }

    /// `began` and `ended` say how many seconds ago the phrase was spoken, so that Python can
    /// check that Voi itself was silent then.
    func hear(_ answer: Spoken, began: Double, ended: Double) {
        guard isVisible, model.ready, model.review.canHear, answer.fits(model.review.state) else { return }
        reply(answer.rawValue, by: "voice", began: began, ended: ended)
    }

    private func reply(_ action: String, by: String, began: Double, ended: Double) {
        guard model.ready || action == "close" else { return }
        send([
            "type": "review", "action": action, "id": model.review.id, "digest": model.review.digest, "by": by,
            "began": began, "ended": ended,
        ])
        // One answer at a time. Python shows the result, and that brings the buttons back. If
        // nothing comes, they return by themselves, because a dead window helps nobody.
        model.ready = false
        let mine = turn
        DispatchQueue.main.asyncAfter(deadline: .now() + 20) { [weak self] in
            guard let self, self.turn == mine, self.isVisible else { return }
            self.model.ready = true
        }
    }
}
