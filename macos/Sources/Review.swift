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
        let stateColor = model.review.state == "applied" ? ink.mint : model.review.state == "waiting" ? ink.accent : ink.secondary
        WindowShell(width: 800, ink: ink, glow: stateColor) {
            VStack(alignment: .leading, spacing: 0) {
                header(ink, stateColor: stateColor)
                Rectangle().fill(ink.line).frame(height: 1)
                summary(ink).padding(18)
                Rectangle().fill(ink.line).frame(height: 1)
                Group {
                    if forPicture {
                        diff(Array(model.lines.prefix(16)), ink)
                    } else {
                        ScrollView([.vertical]) { diff(model.lines, ink) }.frame(height: 340)
                    }
                }
                .background(ink.well)
                Rectangle().fill(ink.line).frame(height: 1)
                footer(ink).padding(.horizontal, 18).padding(.vertical, 14)
            }
        }
    }

    private func header(_ ink: Ink, stateColor: Color) -> some View {
        HStack(spacing: 10) {
            VoiMark(size: 26, tint: stateColor)
            VStack(alignment: .leading, spacing: 1) {
                Eyebrow(text: "Change Review", ink: ink)
                Text("Proposed Patch").font(.system(size: 14, weight: .bold)).foregroundStyle(ink.primary)
            }
            StatusPill(label: model.review.state.capitalized, color: stateColor)
                .padding(.leading, 4)
            Spacer()
            if !model.review.folder.isEmpty {
                HStack(spacing: 5) {
                    Image(systemName: "folder.fill").font(.system(size: 10)).foregroundStyle(ink.secondary)
                    Text(model.review.folder).font(.system(size: 11, design: .monospaced)).foregroundStyle(ink.secondary)
                        .lineLimit(1).truncationMode(.head)
                }
                .padding(.horizontal, 10).padding(.vertical, 4)
                .background(Capsule().fill(ink.card))
                .overlay(Capsule().strokeBorder(ink.line, lineWidth: 0.75))
            }
            Button { answer("close") } label: {
                Image(systemName: "xmark").font(.system(size: 10.5, weight: .bold)).foregroundStyle(ink.secondary)
                    .frame(width: 28, height: 28)
                    .background(Circle().fill(ink.card))
                    .overlay(Circle().strokeBorder(ink.line, lineWidth: 1))
                    .contentShape(Circle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("Close")
        }
        .padding(.horizontal, 18)
        .frame(height: 58)
    }

    private func summary(_ ink: Ink) -> some View {
        let review = model.review
        let verdictColor = review.passed ? ink.mint : ink.amber
        return VStack(alignment: .leading, spacing: 10) {
            Text(review.title).font(.system(size: 20, weight: .bold)).foregroundStyle(ink.primary).lineLimit(2)
            HStack(spacing: 8) {
                HStack(spacing: 6) {
                    Image(systemName: review.passed ? "checkmark.shield.fill" : "exclamationmark.triangle.fill")
                        .foregroundStyle(verdictColor)
                    Text(review.verdict).font(.system(size: 12.5, weight: .semibold)).foregroundStyle(ink.primary)
                }
                .padding(.horizontal, 10).padding(.vertical, 6)
                .background(RoundedRectangle(cornerRadius: 8, style: .continuous).fill(verdictColor.opacity(ink.isDark ? 0.14 : 0.10)))
                .overlay(RoundedRectangle(cornerRadius: 8, style: .continuous).strokeBorder(verdictColor.opacity(0.32), lineWidth: 0.75))
                ForEach(review.warnings, id: \.self) { warning in
                    HStack(spacing: 6) {
                        Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(ink.amber)
                        Text(warning).font(.system(size: 12, weight: .medium)).foregroundStyle(ink.primary).lineLimit(1)
                    }
                    .padding(.horizontal, 10).padding(.vertical, 6)
                    .background(RoundedRectangle(cornerRadius: 8, style: .continuous).fill(ink.amber.opacity(ink.isDark ? 0.14 : 0.11)))
                    .overlay(RoundedRectangle(cornerRadius: 8, style: .continuous).strokeBorder(ink.amber.opacity(0.35), lineWidth: 0.75))
                }
            }
            VStack(spacing: 5) {
                ForEach(Array(review.files.prefix(6).enumerated()), id: \.offset) { _, file in
                    let tag = file.kind == "added" ? "ADD" : file.kind == "deleted" ? "DEL" : "MOD"
                    let tagColor = file.kind == "added" ? ink.mint : file.kind == "deleted" ? ink.crimson : ink.steel
                    HStack(spacing: 8) {
                        Text(tag)
                            .font(.system(size: 9.5, weight: .bold, design: .monospaced))
                            .foregroundStyle(tagColor)
                            .padding(.horizontal, 6).padding(.vertical, 2)
                            .background(RoundedRectangle(cornerRadius: 4, style: .continuous).fill(tagColor.opacity(0.15)))
                        Text(file.path)
                            .font(.system(size: 12, weight: .medium, design: .monospaced))
                            .lineLimit(1).truncationMode(.middle).foregroundStyle(ink.primary)
                        Spacer()
                        HStack(spacing: 6) {
                            if file.added > 0 {
                                Text("+\(file.added)").foregroundStyle(ink.mint)
                            }
                            if file.removed > 0 {
                                Text("\u{2212}\(file.removed)").foregroundStyle(ink.crimson)
                            }
                        }
                        .font(.system(size: 11.5, weight: .semibold, design: .monospaced)).monospacedDigit()
                    }
                    .padding(.horizontal, 10).padding(.vertical, 6)
                    .background(RoundedRectangle(cornerRadius: 8, style: .continuous).fill(ink.card))
                    .overlay(RoundedRectangle(cornerRadius: 8, style: .continuous).strokeBorder(ink.line, lineWidth: 0.75))
                }
                if review.total > 6 {
                    Text("+\(review.total - 6) MORE FILES IN DIFF BELOW")
                        .font(.system(size: 10, weight: .semibold, design: .monospaced)).tracking(0.8)
                        .foregroundStyle(ink.secondary)
                        .frame(maxWidth: .infinity, alignment: .leading).padding(.top, 2)
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func diff(_ lines: [String], _ ink: Ink) -> some View {
        LazyVStack(alignment: .leading, spacing: 0) {
            ForEach(lines.indices, id: \.self) { index in
                let line = lines[index]
                let (color, back, stripe) = Self.look(of: line, ink)
                HStack(spacing: 0) {
                    Rectangle().fill(stripe).frame(width: 3)
                    Text(line.isEmpty ? " " : line)
                        .font(.system(size: 11.5, weight: line.hasPrefix("=== ") ? .semibold : .regular, design: .monospaced))
                        .foregroundStyle(color)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(.horizontal, 14).padding(.vertical, line.hasPrefix("=== ") ? 5 : 1.5)
                }
                .background(back)
            }
        }
        .padding(.vertical, 8)
    }

    /// The + and - stay visible, so nothing depends on seeing colours.
    static func look(of line: String, _ ink: Ink) -> (Color, Color, Color) {
        if line.hasPrefix("=== ") { return (ink.accent, ink.accentSoft, ink.accent) }
        if line.hasPrefix("@@ ") { return (ink.steel, ink.steel.opacity(0.08), .clear) }
        if line.hasPrefix("+") { return (ink.primary, ink.mint.opacity(ink.isDark ? 0.15 : 0.14), ink.mint) }
        if line.hasPrefix("-") { return (ink.primary, ink.crimson.opacity(ink.isDark ? 0.15 : 0.12), ink.crimson) }
        return (ink.secondary, .clear, .clear)
    }

    private func footer(_ ink: Ink) -> some View {
        let review = model.review
        let waiting = review.state == "waiting"
        let undoable = review.state == "applied" || review.state == "applying"
        return VStack(alignment: .leading, spacing: 10) {
            if !review.note.isEmpty {
                Text(review.note).font(.system(size: 12.5, weight: .medium)).foregroundStyle(ink.primary)
            }
            HStack(spacing: 10) {
                if waiting {
                    button("Apply changes", strong: true, ink) { answer("apply") }
                    button("Discard", strong: false, ink) { answer("discard") }
                }
                if undoable { button("Undo changes", strong: false, ink) { answer("undo") } }
                let spokenHint = hint(waiting: waiting, undoable: undoable)
                if !spokenHint.isEmpty {
                    HStack(spacing: 5) {
                        Image(systemName: "waveform").font(.system(size: 10)).foregroundStyle(ink.mint)
                        Text(spokenHint).font(.system(size: 11.5)).foregroundStyle(ink.secondary)
                    }
                    .padding(.horizontal, 9).padding(.vertical, 5)
                    .background(Capsule().fill(ink.card))
                    .overlay(Capsule().strokeBorder(ink.line, lineWidth: 0.75))
                }
                Spacer()
                Button { answer(review.always ? "ask" : "always") } label: {
                    HStack(spacing: 6) {
                        Image(systemName: review.always ? "checkmark.square.fill" : "square")
                            .foregroundStyle(review.always ? ink.accent : ink.secondary)
                        Text("Auto-apply if tests pass").foregroundStyle(ink.primary)
                    }
                    .font(.system(size: 12, weight: .medium)).contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityValue(review.always ? "on" : "off")
            }
            .disabled(!model.ready)
            .opacity(model.ready ? 1 : 0.45)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func hint(waiting: Bool, undoable: Bool) -> String {
        guard model.hears, model.review.canHear, waiting || undoable else { return "" }
        return waiting ? "say \u{201C}apply it\u{201D} or \u{201C}discard it\u{201D}" : "say \u{201C}undo that\u{201D}"
    }

    private func button(_ title: String, strong: Bool, _ ink: Ink, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(title).font(.system(size: 12.5, weight: .semibold))
                .foregroundStyle(strong ? Color.white : ink.primary)
                .padding(.horizontal, 16).frame(height: 34)
                .background(
                    RoundedRectangle(cornerRadius: 9, style: .continuous)
                        .fill(
                            strong
                                ? AnyShapeStyle(LinearGradient(colors: [Ink.hex(0xFF7D45), Ink.hex(0xD93B14)], startPoint: .top, endPoint: .bottom))
                                : AnyShapeStyle(ink.card)))
                .overlay(
                    RoundedRectangle(cornerRadius: 9, style: .continuous)
                        .strokeBorder(strong ? Color.white.opacity(0.24) : ink.line, lineWidth: 1))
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
