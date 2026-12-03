// One question about one exact step, such as "Press 'Send it'".
//
// Only your click counts here. No speech, no shortcut and no "always". The words come from
// Python, which got them from a web page and from Claude, so they are shown as plain text.
// The answer goes back with the question's number. Python accepts it once.

import AppKit
import SwiftUI

@MainActor
final class AskModel: ObservableObject {
    @Published var title = ""
    @Published var detail = ""
}

struct AskView: View {
    @ObservedObject var model: AskModel
    var answer: (Bool) -> Void = { _ in }
    /// Pictures cannot draw a scrolling area, so they show the text directly.
    var forPicture = false
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let ink = Ink.of(scheme)
        WindowShell(width: 540, ink: ink, glow: ink.amber) {
            VStack(alignment: .leading, spacing: 0) {
                LinearGradient(colors: [ink.amber, ink.accent], startPoint: .leading, endPoint: .trailing)
                    .frame(height: 3)
                VStack(alignment: .leading, spacing: 14) {
                    HStack(spacing: 10) {
                        ZStack {
                            RoundedRectangle(cornerRadius: 9, style: .continuous)
                                .fill(ink.amber.opacity(0.16))
                                .overlay(RoundedRectangle(cornerRadius: 9, style: .continuous).strokeBorder(ink.amber.opacity(0.4), lineWidth: 0.75))
                                .frame(width: 30, height: 30)
                            Image(systemName: "hand.raised.fill")
                                .font(.system(size: 13, weight: .bold))
                                .foregroundStyle(ink.amber)
                        }
                        VStack(alignment: .leading, spacing: 1) {
                            Eyebrow(text: "Permission Check · Click Only", ink: ink)
                            Text("Voi asks before acting").font(.system(size: 13, weight: .semibold)).foregroundStyle(ink.primary)
                        }
                        Spacer()
                        StatusPill(label: "Once", color: ink.amber, dot: false)
                    }
                    Text(verbatim: model.title)
                        .font(.system(size: 17, weight: .bold))
                        .foregroundStyle(ink.primary)
                        .lineLimit(3)
                        .fixedSize(horizontal: false, vertical: true)
                    Group {
                        if forPicture {
                            detailText(ink)
                        } else {
                            ScrollView { detailText(ink) }.frame(maxHeight: 280)
                        }
                    }
                    .padding(13)
                    .background(RoundedRectangle(cornerRadius: 11, style: .continuous).fill(ink.well))
                    .overlay(RoundedRectangle(cornerRadius: 11, style: .continuous).strokeBorder(ink.line, lineWidth: 1))
                    HStack(spacing: 10) {
                        button("Allow once", strong: true, ink) { answer(true) }
                        button("Don't allow", strong: false, ink) { answer(false) }
                        Spacer()
                        Text("AUTO-DENIES IN 60S")
                            .font(.system(size: 9.5, weight: .semibold, design: .monospaced))
                            .tracking(0.8)
                            .foregroundStyle(ink.secondary)
                    }
                }
                .padding(18)
            }
        }
    }

    private func detailText(_ ink: Ink) -> some View {
        Text(verbatim: model.detail)
            .font(.system(size: 12.5, design: .monospaced))
            .lineSpacing(3)
            .foregroundStyle(ink.primary)
            .frame(maxWidth: .infinity, alignment: .leading)
            .fixedSize(horizontal: false, vertical: true)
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
final class AskWindow {
    let model = AskModel()
    private let send: ([String: Any]) -> Void
    private var panel: FloatingPanel!
    private var host: ClickableHost<AskView>!
    private var number = ""
    private var since = ContinuousClock.now

    /// A click this soon was meant for whatever was there before the window popped up.
    static let tooSoon = 0.7

    init(send: @escaping ([String: Any]) -> Void) {
        self.send = send
        host = ClickableHost(rootView: AskView(model: model) { [weak self] in self?.click($0) })
        panel = FloatingPanel(content: host)
        panel.ignoresMouseEvents = false
        panel.isMovableByWindowBackground = true
    }

    var isVisible: Bool { panel.isVisible }
    var hasKeyboard: Bool { panel.isKeyWindow }
    /// The real window, for photographs.
    var shown: NSWindow { panel }

    /// Nil follows the Mac.
    func setAppearance(_ name: NSAppearance.Name?) {
        panel.appearance = name.flatMap(NSAppearance.init(named:))
    }

    func ask(_ number: String, title: String, detail: String) {
        guard !number.isEmpty else { return }
        self.number = number
        model.title = title
        model.detail = detail
        since = .now
        let size = host.fittingSize
        if let screen = (NSScreen.main ?? NSScreen.screens.first)?.visibleFrame {
            let place = NSPoint(x: screen.midX - size.width / 2, y: max(screen.minY, screen.maxY - size.height - 70))
            panel.setFrame(NSRect(origin: place, size: size), display: true)
        }
        panel.orderFrontRegardless()
    }

    func end(_ number: String) {
        guard number == self.number else { return }
        self.number = ""
        panel.orderOut(nil)
    }

    func click(_ yes: Bool) {
        guard !number.isEmpty, !yes || since.duration(to: .now) >= .seconds(Self.tooSoon) else { return }
        send(["type": "asked", "id": number, "yes": yes])
        end(number)
    }
}
