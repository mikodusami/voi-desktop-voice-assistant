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

    var color: Color {
        switch self {
        case .connecting, .thinking: .orange
        case .listening: .green
        case .speaking: Ink.hex(0x338CED)
        case .muted: .gray
        case .error: .red
        }
    }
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
        HStack(spacing: 10) {
            Image(systemName: model.state.symbol)
                .foregroundStyle(model.state.color)
                .frame(width: 20)
            Text(model.state.label).font(.system(size: 13, weight: .semibold)).foregroundStyle(ink.primary)
            if model.state == .listening {
                HStack(spacing: 3) {
                    ForEach(0..<5, id: \.self) { bar in
                        let shape: CGFloat = [0.5, 0.8, 1, 0.8, 0.5][bar]
                        Capsule().fill(model.state.color)
                            .frame(width: 3, height: 4 + 14 * min(model.level * 3, 1) * shape)
                    }
                }
                .frame(height: 18)
                .animation(.easeOut(duration: 0.1), value: model.level)
            }
        }
        .padding(.horizontal, 16)
        .frame(height: 42)
        .background(RoundedRectangle(cornerRadius: 12, style: .continuous).fill(ink.surface))
        .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous).strokeBorder(ink.line))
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
