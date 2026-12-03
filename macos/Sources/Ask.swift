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
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let ink = Ink.of(scheme)
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 8) {
                Image(systemName: "hand.raised.fill").foregroundStyle(Ink.hex(0xFBB315))
                Text("Voi asks you").font(.system(size: 13, weight: .semibold)).foregroundStyle(ink.secondary)
            }
            Text(verbatim: model.title).font(.system(size: 17, weight: .semibold)).foregroundStyle(ink.primary).lineLimit(3)
                .fixedSize(horizontal: false, vertical: true)
            ScrollView {
                Text(verbatim: model.detail).font(.system(size: 13)).foregroundStyle(ink.primary)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .fixedSize(horizontal: false, vertical: true)
            }
            .frame(maxHeight: 280)
            .padding(12)
            .background(RoundedRectangle(cornerRadius: 10).fill(ink.track.opacity(0.5)))
            HStack(spacing: 10) {
                button("Allow once", strong: true, ink) { answer(true) }
                button("Don't allow", strong: false, ink) { answer(false) }
                Spacer()
                Text("No answer within a minute means no").font(.system(size: 11)).foregroundStyle(ink.secondary)
            }
        }
        .padding(20).frame(width: 520)
        .background(RoundedRectangle(cornerRadius: 16, style: .continuous).fill(ink.surface))
        .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous).strokeBorder(ink.line))
        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
    }

    private func button(_ title: String, strong: Bool, _ ink: Ink, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(title).font(.system(size: 13, weight: .semibold)).foregroundStyle(strong ? Color.white : ink.primary)
                .padding(.horizontal, 18).frame(height: 32)
                .background(RoundedRectangle(cornerRadius: 8).fill(strong ? Ink.hex(0x0052FF) : ink.line)).contentShape(Rectangle())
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
