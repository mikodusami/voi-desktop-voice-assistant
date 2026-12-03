// The little pill that shows what Voi is doing.
//
// It floats above everything, ignores clicks and never takes your keyboard. It shows what
// Python reported and nothing it made up. The bars are your real microphone level.

import AppKit
import SwiftUI

enum PillState: String, CaseIterable {
    case connecting, listening, thinking, speaking, muted, error

    var label: String {
        switch self {
        case .connecting: "Connecting"
        case .listening: "Listening"
        case .thinking: "Thinking"
        case .speaking: "Speaking"
        case .muted: "Muted"
        case .error: "Problem"
        }
    }

    var symbol: String {
        switch self {
        case .connecting: "dot.radiowaves.left.and.right"
        case .listening: "waveform"
        case .thinking: "ellipsis"
        case .speaking: "speaker.wave.2.fill"
        case .muted: "mic.slash.fill"
        case .error: "exclamationmark.triangle.fill"
        }
    }

    func color(in ink: Ink) -> Color {
        switch self {
        case .connecting, .thinking: ink.amber
        case .listening: ink.mint
        case .speaking: ink.accent
        case .muted: ink.secondary
        case .error: ink.crimson
        }
    }

    var color: Color { color(in: Ink.of(.dark)) }
}

@MainActor
final class PillModel: ObservableObject {
    @Published var state = PillState.connecting
    @Published var level: CGFloat = 0
}

struct PillView: View {
    @ObservedObject var model: PillModel
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let ink = Ink.of(scheme)
        let color = model.state.color(in: ink)
        HStack(spacing: 10) {
            ZStack {
                Circle().fill(color.opacity(0.18)).frame(width: 26, height: 26)
                Circle().strokeBorder(color.opacity(0.45), lineWidth: 1).frame(width: 26, height: 26)
                Image(systemName: model.state.symbol)
                    .font(.system(size: 11.5, weight: .bold))
                    .foregroundStyle(color)
            }
            VStack(alignment: .leading, spacing: 0) {
                Text("VOI")
                    .font(.system(size: 8.5, weight: .heavy, design: .monospaced))
                    .tracking(1.4)
                    .foregroundStyle(ink.secondary)
                Text(model.state.label)
                    .font(.system(size: 13, weight: .semibold))
                    .foregroundStyle(ink.primary)
            }
            if model.state == .listening {
                HStack(spacing: 2.5) {
                    let shapes: [CGFloat] = [0.38, 0.68, 0.92, 1.0, 0.92, 0.68, 0.38]
                    ForEach(0..<shapes.count, id: \.self) { bar in
                        let height = 4 + 16 * min(model.level * 3, 1) * shapes[bar]
                        Capsule()
                            .fill(LinearGradient(colors: [Ink.hex(0x2EE59D), Ink.hex(0xFF6E3A)], startPoint: .bottom, endPoint: .top))
                            .frame(width: 2.8, height: height)
                    }
                }
                .frame(height: 20)
                .padding(.leading, 2)
                .animation(.easeOut(duration: 0.1), value: model.level)
            }
        }
        .padding(.leading, 9).padding(.trailing, 16)
        .frame(height: 44)
        .background(
            ZStack(alignment: .leading) {
                Capsule().fill(ink.isDark ? Ink.hex(0x11141B) : Ink.hex(0xFFFFFF))
                Capsule().fill(LinearGradient(colors: [color.opacity(ink.isDark ? 0.16 : 0.10), .clear], startPoint: .leading, endPoint: .trailing))
            })
        .overlay(
            Capsule().strokeBorder(
                LinearGradient(colors: [ink.rim, ink.line], startPoint: .top, endPoint: .bottom),
                lineWidth: 1))
        .clipShape(Capsule())
        .fixedSize()
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Voi: \(model.state.label)")
    }
}

/// A window that floats, lets clicks through and can never take the keyboard.
final class FloatingPanel: NSPanel {
    init(content: NSView) {
        super.init(contentRect: .zero, styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: true)
        contentView = content
        isOpaque = false
        backgroundColor = .clear
        hasShadow = true
        level = .statusBar
        ignoresMouseEvents = true
        hidesOnDeactivate = false
        collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary]
    }

    override var canBecomeKey: Bool { false }
    override var canBecomeMain: Bool { false }
}

@MainActor
final class Pill {
    let model = PillModel()
    private let panel: NSPanel
    private let host: NSHostingView<PillView>

    init() {
        host = NSHostingView(rootView: PillView(model: model))
        panel = FloatingPanel(content: host)
    }

    /// Nil follows the Mac.
    func setAppearance(_ name: NSAppearance.Name?) {
        panel.appearance = name.flatMap(NSAppearance.init(named:))
    }

    /// Nil hides it.
    func show(_ state: PillState?) {
        guard let state else {
            panel.orderOut(nil)
            return
        }
        model.state = state
        let size = host.fittingSize
        if let screen = NSScreen.main?.visibleFrame {
            panel.setFrame(
                NSRect(x: screen.midX - size.width / 2, y: screen.maxY - size.height - 10, width: size.width, height: size.height),
                display: true)
        }
        panel.orderFrontRegardless()  // Shows it without activating the app.
    }

    /// Moves the bars, if anybody can see them and if they would really move.
    func setLevel(_ level: CGFloat) {
        guard panel.isVisible, model.state == .listening, abs(level - model.level) > 0.01 else { return }
        model.level = level
    }

    var isVisible: Bool { panel.isVisible }
    /// The real window, for photographs.
    var shown: NSWindow { panel }
    var hasKeyboard: Bool { panel.isKeyWindow || NSApp.isActive }
}
