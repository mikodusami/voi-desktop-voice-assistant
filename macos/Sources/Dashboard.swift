// The big screen: what the computer and Voi are doing right now.
//
// A wide, calm card: one big number, one smooth line, simple rows. White or dark, like the
// Mac itself, or as chosen in the menu. You can drag it and close it, and it still never
// takes your keyboard.
//
// Blue means "how much". Yellow and red mean trouble, and always come with a word, because
// colour alone tells some people nothing.

import AppKit
import SwiftUI

struct Ink {
    let isDark: Bool
    let surface, card, well, primary, secondary, accent, accentSoft, mint, amber, crimson, steel, track, line, rim: Color

    // High-contrast "Obsidian Studio" (dark) and "Warm Atelier" (light) palettes.
    static func of(_ scheme: ColorScheme) -> Ink {
        scheme == .dark
            ? Ink(
                isDark: true,
                surface: hex(0x0C0E12), card: hex(0x13161E), well: hex(0x090B0F),
                primary: hex(0xF4F5F7), secondary: hex(0x8D95A5),
                accent: hex(0xFF6E3A), accentSoft: hex(0xFF6E3A).opacity(0.16),
                mint: hex(0x2EE59D), amber: hex(0xF7B955), crimson: hex(0xFF4557), steel: hex(0x6EA4FF),
                track: hex(0x1E2330), line: Color.white.opacity(0.085), rim: Color.white.opacity(0.15))
            : Ink(
                isDark: false,
                surface: hex(0xF4F1EA), card: hex(0xFFFFFF), well: hex(0xEAE5DA),
                primary: hex(0x14161B), secondary: hex(0x5B606B),
                accent: hex(0xDF4B1A), accentSoft: hex(0xDF4B1A).opacity(0.11),
                mint: hex(0x0B8A5C), amber: hex(0xB96D00), crimson: hex(0xD42A3B), steel: hex(0x295BE0),
                track: hex(0xE2DDD2), line: Color.black.opacity(0.09), rim: Color.white.opacity(0.95))
    }

    static func hex(_ value: Int) -> Color {
        Color(red: Double(value >> 16 & 255) / 255, green: Double(value >> 8 & 255) / 255, blue: Double(value & 255) / 255)
    }

    static func color(of alarm: Alarm, or calm: Color) -> Color {
        switch alarm {
        case .none: calm
        case .warning: hex(0xF7B955)
        case .critical: hex(0xFF4557)
        }
    }
}

/// Voi's signature acoustic aperture emblem: three resonant bars inside a machined squircle.
struct VoiMark: View {
    var size: CGFloat = 26
    var tint: Color? = nil

    var body: some View {
        let top = tint ?? Ink.hex(0xFF7D45)
        let bottom = tint?.opacity(0.75) ?? Ink.hex(0xD93B14)
        ZStack {
            RoundedRectangle(cornerRadius: size * 0.30, style: .continuous)
                .fill(LinearGradient(colors: [top, bottom], startPoint: .topLeading, endPoint: .bottomTrailing))
                .overlay(
                    RoundedRectangle(cornerRadius: size * 0.30, style: .continuous)
                        .strokeBorder(Color.white.opacity(0.28), lineWidth: 0.75))
            HStack(spacing: size * 0.09) {
                Capsule().fill(.white.opacity(0.92)).frame(width: size * 0.11, height: size * 0.28)
                Capsule().fill(.white).frame(width: size * 0.12, height: size * 0.54)
                Capsule().fill(.white.opacity(0.92)).frame(width: size * 0.11, height: size * 0.28)
            }
        }
        .frame(width: size, height: size)
    }
}

/// Crisp monospaced section eyebrow for instrument panels.
struct Eyebrow: View {
    let text: String
    let ink: Ink

    var body: some View {
        Text(text.uppercased())
            .font(.system(size: 10, weight: .semibold, design: .monospaced))
            .tracking(1.1)
            .foregroundStyle(ink.secondary)
    }
}

/// Semantic status capsule with a subtle luminous dot. Words stay primary for colour-blind clarity.
struct StatusPill: View {
    let label: String
    let color: Color
    var dot = true

    var body: some View {
        HStack(spacing: 6) {
            if dot {
                Circle().fill(color).frame(width: 6, height: 6)
                    .shadow(color: color.opacity(0.65), radius: 3)
            }
            Text(label).font(.system(size: 11.5, weight: .semibold))
        }
        .foregroundStyle(color)
        .padding(.horizontal, 10).padding(.vertical, 4)
        .background(Capsule().fill(color.opacity(0.14)))
        .overlay(Capsule().strokeBorder(color.opacity(0.28), lineWidth: 0.75))
    }
}

/// Shared precision-instrument shell for Voi's floating windows.
struct WindowShell<Content: View>: View {
    let width: CGFloat
    let ink: Ink
    var glow: Color? = nil
    @ViewBuilder let content: Content

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: 20, style: .continuous)
        let highlight = glow ?? ink.accent
        content
            .frame(width: width)
            .background(
                ZStack(alignment: .topLeading) {
                    LinearGradient(
                        colors: ink.isDark ? [Ink.hex(0x11141B), ink.surface] : [Ink.hex(0xFAF8F3), ink.surface],
                        startPoint: .top, endPoint: .bottom)
                    RadialGradient(
                        colors: [highlight.opacity(ink.isDark ? 0.12 : 0.08), .clear],
                        center: .topLeading, startRadius: 0, endRadius: 340)
                })
            .overlay(
                shape.strokeBorder(
                    LinearGradient(colors: [ink.rim, ink.line], startPoint: .top, endPoint: .bottom),
                    lineWidth: 1))
            .clipShape(shape)
    }
}

struct Job: Equatable {
    let title: String
    let status: String
    let since: Date
    /// What Voi reported about its model and cost, or empty.
    var cost = ""
}

/// The parts of the panel that can change its height. Everything else fits in fixed space.
struct DashboardLayoutShape: Equatable {
    let busiestRows: Int
    let jobRows: Int
    let hasBattery: Bool
}

/// What is known about hearing you. Nil means that nobody measured it.
struct Hearing: Equatable {
    var name = "Unknown"
    var level: Double?
    /// Seconds from your last understood words to the first sound of the answer.
    var delay: Double?
    var connected = false
    var talking = false

    var note: String {
        if !talking { return "No conversation" }
        return connected ? "Connected" : "Connecting"
    }
}

/// Live microphone level in its own observable box so audio ticks redraw only one bar.
@MainActor
final class LevelModel: ObservableObject {
    @Published var level: Double?
}

@MainActor
final class DashboardModel: ObservableObject {
    @Published var vitals = Vitals()
    @Published var cpuHistory: [Double] = []
    @Published var downHistory: [Double] = []
    @Published var upHistory: [Double] = []
    @Published var jobs: [Job] = []
    @Published var voice: PillState?
    @Published var stopping = Stopping()
    @Published var muted = false
    @Published var microphone = Hearing()
    @Published var now = Date()
    let meter = LevelModel()

    /// Whether the panel's row count or optional sections changed since last layout.
    var layoutShape: DashboardLayoutShape {
        DashboardLayoutShape(
            busiestRows: max(1, vitals.busiest.count),
            jobRows: max(1, min(jobs.count, 3)),
            hasBattery: vitals.battery != nil
        )
    }

    func take(_ new: Vitals, at time: Date = Date()) {
        vitals = new
        // The clock in the header shows minutes only. Updating `now` on every tick makes
        // SwiftUI re-format it for nothing unless a job needs its seconds counter updated.
        if !jobs.isEmpty || floor(time.timeIntervalSince1970 / 60) != floor(now.timeIntervalSince1970 / 60) {
            now = time
        }
        func add(_ value: Double?, to list: inout [Double]) {
            guard let value else { return }
            list = list.suffix(59) + [value]
        }
        add(new.cpu, to: &cpuHistory)
        add(new.download, to: &downHistory)
        add(new.upload, to: &upHistory)
    }
}

/// A whole number from any number. Swift crashes on "not a number" and on endless ones.
func whole(_ value: Double) -> Int {
    value.isFinite ? Int(min(max(value, -1e15), 1e15)) : 0
}

func percent(_ value: Double?) -> String {
    guard let value, value.isFinite else { return "n/a" }
    return "\(whole((value * 100).rounded()))%"
}

func size(_ bytes: Double?) -> String {
    guard let bytes, bytes.isFinite else { return "n/a" }
    let units = ["B", "KB", "MB", "GB", "TB"]
    var value = bytes
    var unit = 0
    while value >= 1000 && unit < units.count - 1 {
        value /= 1000
        unit += 1
    }
    return String(format: unit < 2 || value >= 100 ? "%.0f %@" : "%.1f %@", value, units[unit])
}

func duration(_ seconds: Double) -> String {
    let total = max(0, whole(seconds))
    let (days, hours, minutes) = (total / 86_400, total / 3600 % 24, total / 60 % 60)
    if days > 0 { return "\(days)d \(hours)h" }
    if hours > 0 { return "\(hours)h \(minutes)m" }
    return minutes > 0 ? "\(minutes)m \(total % 60)s" : "\(total)s"
}

enum Alarm { case none, warning, critical }

/// Whether a share of something is worth worrying about.
func alarm(_ share: Double?) -> Alarm {
    guard let share, share.isFinite, share >= 0.85 else { return .none }
    return share >= 0.95 ? .critical : .warning
}

func word(for alarm: Alarm) -> String {
    switch alarm {
    case .none: "Normal"
    case .warning: "High"
    case .critical: "Very high"
    }
}

func wifiQuality(_ signal: Int?) -> (level: Int, word: String) {
    switch signal {
    case nil: (0, "No Wi-Fi")
    case let dbm? where dbm >= -55: (4, "Excellent")
    case let dbm? where dbm >= -67: (3, "Good")
    case let dbm? where dbm >= -75: (2, "Fair")
    default: (1, "Weak")
    }
}

/// Apple reports how much the Mac suffers from heat in four steps, and no degrees. These are
/// those four steps. "Normal" is what Apple calls "nominal".
func heat(_ state: ProcessInfo.ThermalState) -> (word: String, alarm: Alarm) {
    switch state {
    case .nominal: ("Normal", .none)
    case .fair: ("Raised", .none)
    case .serious: ("High", .warning)
    case .critical: ("Critical", .critical)
    @unknown default: ("n/a", .none)
    }
}

/// An oscilloscope line of the last 60 readings, newest at the right edge.
struct Trend: View {
    let values: [Double]
    let color: Color
    /// Nil scales to the largest value.
    var ceiling: Double?
    var filled = false
    var grid = false

    var body: some View {
        Canvas { context, area in
            if grid {
                for fraction in [0.25, 0.5, 0.75] {
                    let y = area.height * fraction
                    var rule = Path()
                    rule.move(to: CGPoint(x: 0, y: y))
                    rule.addLine(to: CGPoint(x: area.width, y: y))
                    context.stroke(rule, with: .color(.secondary.opacity(0.14)), style: StrokeStyle(lineWidth: 0.75, dash: [3, 4]))
                }
            }
            guard values.count > 1 else { return }
            let top = max(ceiling ?? values.max() ?? 1, 0.000_001)
            let pad: CGFloat = filled ? 6 : 3
            let step = (area.width - pad * 2) / 59
            let start = area.width - pad - step * CGFloat(values.count - 1)
            let points = values.enumerated().map { index, value in
                CGPoint(
                    x: start + step * CGFloat(index),
                    y: area.height - pad - (area.height - pad * 2) * CGFloat(min(max(value, 0) / top, 1)))
            }
            var line = Path()
            line.move(to: points[0])
            for (a, b) in zip(points, points.dropFirst()) {
                line.addQuadCurve(to: CGPoint(x: (a.x + b.x) / 2, y: (a.y + b.y) / 2), control: a)
            }
            line.addLine(to: points.last!)
            if filled {
                var shape = line
                shape.addLine(to: CGPoint(x: points.last!.x, y: area.height))
                shape.addLine(to: CGPoint(x: points[0].x, y: area.height))
                shape.closeSubpath()
                context.fill(
                    shape,
                    with: .linearGradient(
                        Gradient(colors: [color.opacity(0.28), color.opacity(0.02)]),
                        startPoint: CGPoint(x: 0, y: 0), endPoint: CGPoint(x: 0, y: area.height)))
                context.stroke(line, with: .color(color.opacity(0.22)), style: StrokeStyle(lineWidth: 5, lineCap: .round, lineJoin: .round))
            }
            context.stroke(line, with: .color(color), style: StrokeStyle(lineWidth: filled ? 2.2 : 1.8, lineCap: .round, lineJoin: .round))
            if filled, let tip = points.last {
                context.fill(Path(ellipseIn: CGRect(x: tip.x - 5.5, y: tip.y - 5.5, width: 11, height: 11)), with: .color(color.opacity(0.26)))
                context.fill(Path(ellipseIn: CGRect(x: tip.x - 3, y: tip.y - 3, width: 6, height: 6)), with: .color(color))
                context.fill(Path(ellipseIn: CGRect(x: tip.x - 1.3, y: tip.y - 1.3, width: 2.6, height: 2.6)), with: .color(.white))
            }
        }
        .accessibilityHidden(true)
    }
}

struct Meter: View {
    let value: Double?
    let alarm: Alarm
    let ink: Ink
    var tint: Color? = nil

    private static let width: CGFloat = 76

    var body: some View {
        let color = Ink.color(of: alarm, or: tint ?? ink.accent)
        ZStack(alignment: .leading) {
            Capsule().fill(ink.track)
            if let value, value.isFinite {
                let fillWidth = max(6, Self.width * min(max(value, 0), 1))
                Capsule()
                    .fill(LinearGradient(colors: [color.opacity(0.75), color], startPoint: .leading, endPoint: .trailing))
                    .frame(width: fillWidth)
            }
        }
        .frame(width: Self.width, height: 6.5)
        .accessibilityHidden(true)
    }
}

/// Observes only `meter`, so 10-25 Hz microphone ticks never redraw the rest of the panel.
struct MicRow: View {
    let name: String
    let fallbackLevel: Double?
    let muted: Bool
    let ink: Ink
    @ObservedObject var meter: LevelModel

    var body: some View {
        let level = muted ? nil : (meter.level ?? fallbackLevel)
        let active = min((level ?? 0) * 3, 1)
        Row(
            symbol: muted ? "mic.slash.fill" : "mic.fill",
            name: "Microphone",
            note: name.replacingOccurrences(of: " Microphone", with: ""),
            value: muted ? "Muted" : level == nil ? "Idle" : "Live",
            ink: ink,
            tint: muted ? ink.crimson : (level == nil ? ink.secondary : ink.mint)
        ) {
            // 10-segment studio LED level strip.
            HStack(spacing: 2.5) {
                ForEach(0..<10, id: \.self) { index in
                    let lit = !muted && level != nil && Double(index) / 10.0 < active
                    let barColor: Color = index >= 8 ? ink.crimson : index >= 6 ? ink.amber : ink.mint
                    RoundedRectangle(cornerRadius: 1.5)
                        .fill(lit ? barColor : ink.track)
                        .frame(width: 5, height: 10)
                }
            }
            .accessibilityHidden(true)
        }
    }
}

/// Icon, name, something small to look at, and the value.
struct Row<Middle: View>: View {
    let symbol: String
    let name: String
    let note: String
    let value: String
    let ink: Ink
    var tint: Color? = nil
    @ViewBuilder let middle: Middle

    var body: some View {
        let color = tint ?? ink.accent
        HStack(spacing: 10) {
            Image(systemName: symbol).font(.system(size: 12, weight: .semibold)).foregroundStyle(color)
                .frame(width: 28, height: 28)
                .background(RoundedRectangle(cornerRadius: 8, style: .continuous).fill(color.opacity(ink.isDark ? 0.14 : 0.11)))
                .overlay(RoundedRectangle(cornerRadius: 8, style: .continuous).strokeBorder(color.opacity(0.22), lineWidth: 0.75))
            VStack(alignment: .leading, spacing: 1) {
                Text(name).font(.system(size: 12.5, weight: .semibold)).foregroundStyle(ink.primary)
                Text(note).font(.system(size: 10.5)).foregroundStyle(ink.secondary)
            }
            .lineLimit(1)
            Spacer(minLength: 6)
            middle
            Text(value).font(.system(size: 12.5, weight: .semibold, design: .monospaced)).monospacedDigit().foregroundStyle(ink.primary)
                .lineLimit(1).frame(width: 78, alignment: .trailing)
        }
        .frame(height: 39)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(name): \(value), \(note)")
    }
}

struct DashboardView: View {
    @ObservedObject var model: DashboardModel
    var close: () -> Void = {}
    var mute: () -> Void = {}
    var stop: () -> Void = {}
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let ink = Ink.of(scheme)
        WindowShell(width: 820, ink: ink, glow: model.stopping.isOn ? ink.crimson : ink.accent) {
            VStack(spacing: 0) {
                header(ink)
                Rectangle().fill(ink.line).frame(height: 1)
                HStack(alignment: .top, spacing: 14) {
                    left(ink).frame(width: 382)
                    right(ink).frame(width: 392)
                }
                .padding(16)
                .fixedSize(horizontal: false, vertical: true)
            }
        }
    }

    private func card<Content: View>(_ ink: Ink, tint: Color? = nil, @ViewBuilder _ content: () -> Content) -> some View {
        let shape = RoundedRectangle(cornerRadius: 14, style: .continuous)
        return content()
            .padding(14)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(
                ZStack {
                    shape.fill(ink.card)
                    if let tint {
                        shape.fill(LinearGradient(colors: [tint.opacity(ink.isDark ? 0.10 : 0.06), .clear], startPoint: .topLeading, endPoint: .bottomTrailing))
                    }
                })
            .overlay(shape.strokeBorder(ink.line, lineWidth: 1))
    }

    private func header(_ ink: Ink) -> some View {
        let voiceColor = model.voice?.color(in: ink) ?? ink.secondary
        return HStack(spacing: 10) {
            VoiMark(size: 26, tint: model.stopping.isOn ? ink.crimson : nil)
            Text("VOI")
                .font(.system(size: 14, weight: .heavy, design: .monospaced))
                .tracking(2.0)
                .foregroundStyle(ink.primary)
            StatusPill(label: model.voice?.label ?? "Standing by", color: voiceColor, dot: model.voice != nil)
            Spacer()
            if let words = model.stopping.words(at: Date()) {
                Text(words).font(.system(size: 11.5, weight: .semibold)).foregroundStyle(ink.crimson).lineLimit(1)
            }
            Text(model.now, style: .time)
                .font(.system(size: 12, weight: .medium, design: .monospaced))
                .monospacedDigit()
                .foregroundStyle(ink.secondary)
            Button { mute() } label: {
                Image(systemName: model.muted ? "mic.slash.fill" : "mic.fill")
                    .font(.system(size: 12, weight: .semibold))
                    .foregroundStyle(model.muted ? ink.crimson : ink.primary)
                    .frame(width: 34, height: 28)
                    .background(RoundedRectangle(cornerRadius: 8, style: .continuous).fill(model.muted ? ink.crimson.opacity(0.16) : ink.card))
                    .overlay(RoundedRectangle(cornerRadius: 8, style: .continuous).strokeBorder(model.muted ? ink.crimson.opacity(0.4) : ink.line, lineWidth: 1))
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel(model.muted ? "Unmute" : "Mute")
            Button { stop() } label: {
                HStack(spacing: 4) {
                    Image(systemName: "octagon.fill").font(.system(size: 9))
                    Text("STOP").font(.system(size: 11.5, weight: .heavy, design: .monospaced)).tracking(0.8)
                }
                .foregroundStyle(.white)
                .padding(.horizontal, 12).frame(height: 28)
                .background(
                    RoundedRectangle(cornerRadius: 8, style: .continuous)
                        .fill(LinearGradient(colors: [Ink.hex(0xFF4F5E), Ink.hex(0xC92334)], startPoint: .top, endPoint: .bottom)))
                .overlay(RoundedRectangle(cornerRadius: 8, style: .continuous).strokeBorder(Color.white.opacity(0.24), lineWidth: 0.75))
                .opacity(model.stopping.isOn ? 0.42 : 1)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("Stop all of Voi's work")
            Button(action: close) {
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
        .frame(height: 54)
    }

    private func left(_ ink: Ink) -> some View {
        let vitals = model.vitals
        let state = alarm(vitals.cpu)
        let cpuColor = Ink.color(of: state, or: ink.accent)
        let cpuNumber = vitals.cpu.flatMap { $0.isFinite ? "\(whole(($0 * 100).rounded()))" : nil }
        return VStack(alignment: .leading, spacing: 12) {
            card(ink, tint: cpuColor) {
                VStack(alignment: .leading, spacing: 8) {
                    HStack {
                        Eyebrow(text: "Processor Telemetry", ink: ink)
                        Spacer()
                        if vitals.cpu != nil {
                            StatusPill(label: word(for: state), color: state == .none ? ink.mint : cpuColor)
                        }
                    }
                    HStack(alignment: .firstTextBaseline, spacing: 2) {
                        Text(cpuNumber ?? "n/a")
                            .font(.system(size: 50, weight: .semibold, design: .rounded))
                            .monospacedDigit()
                            .foregroundStyle(ink.primary)
                        if cpuNumber != nil {
                            Text("%")
                                .font(.system(size: 22, weight: .medium, design: .rounded))
                                .foregroundStyle(ink.secondary)
                        }
                    }
                    Trend(values: model.cpuHistory, color: cpuColor, ceiling: 1, filled: true, grid: true)
                        .frame(height: 128)
                        .background(RoundedRectangle(cornerRadius: 10, style: .continuous).fill(ink.well))
                        .overlay(RoundedRectangle(cornerRadius: 10, style: .continuous).strokeBorder(ink.line, lineWidth: 0.75))
                        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                    HStack {
                        Text("2 MIN WINDOW · 0–100%")
                        Spacer()
                        Text("LIVE")
                    }
                    .font(.system(size: 9.5, weight: .semibold, design: .monospaced))
                    .tracking(0.8)
                    .foregroundStyle(ink.secondary)
                }
            }

            card(ink) {
                VStack(alignment: .leading, spacing: 8) {
                    HStack {
                        Eyebrow(text: "Core Matrix", ink: ink)
                        Spacer()
                        if !vitals.cores.isEmpty {
                            Text("\(vitals.cores.count) CORES")
                                .font(.system(size: 9.5, weight: .semibold, design: .monospaced))
                                .foregroundStyle(ink.secondary)
                        }
                    }
                    if vitals.cores.isEmpty {
                        Text("Waiting for processor telemetry")
                            .font(.system(size: 11.5)).foregroundStyle(ink.secondary)
                            .frame(maxWidth: .infinity, minHeight: 40, alignment: .leading)
                    } else {
                        HStack(spacing: 4) {
                            ForEach(Array(vitals.cores.enumerated()), id: \.offset) { _, load in
                                let clamped = load.isFinite ? min(max(load, 0), 1) : 0
                                let barColor = clamped >= 0.92 ? ink.crimson : clamped >= 0.75 ? ink.amber : ink.accent
                                ZStack(alignment: .bottom) {
                                    RoundedRectangle(cornerRadius: 3.5, style: .continuous).fill(ink.well)
                                    RoundedRectangle(cornerRadius: 3.5, style: .continuous)
                                        .fill(LinearGradient(colors: [barColor, barColor.opacity(0.6)], startPoint: .top, endPoint: .bottom))
                                        .frame(height: max(2, 40 * clamped))
                                }
                                .overlay(RoundedRectangle(cornerRadius: 3.5, style: .continuous).strokeBorder(ink.line, lineWidth: 0.5))
                            }
                        }
                        .frame(height: 40)
                    }
                }
            }

            card(ink) {
                VStack(alignment: .leading, spacing: 7) {
                    Eyebrow(text: "Busiest Apps", ink: ink)
                    if vitals.busiest.isEmpty {
                        Text("Nothing much running").font(.system(size: 12)).foregroundStyle(ink.secondary)
                    }
                    ForEach(vitals.busiest, id: \.name) { app in
                        let share = app.share.isFinite ? min(max(app.share, 0), 1) : 0
                        HStack(spacing: 8) {
                            Text(app.name).font(.system(size: 12, weight: .medium)).lineLimit(1).foregroundStyle(ink.primary)
                            Spacer(minLength: 8)
                            ZStack(alignment: .leading) {
                                Capsule().fill(ink.track)
                                Capsule().fill(ink.accent.opacity(0.85)).frame(width: max(4, 44 * share))
                            }
                            .frame(width: 44, height: 4)
                            Text(percent(app.share))
                                .font(.system(size: 11.5, weight: .semibold, design: .monospaced))
                                .monospacedDigit()
                                .foregroundStyle(ink.secondary)
                                .frame(width: 42, alignment: .trailing)
                        }
                    }
                }
            }
            Spacer(minLength: 0)
        }
    }

    private func right(_ ink: Ink) -> some View {
        let vitals = model.vitals
        let wifi = wifiQuality(vitals.wifiSignal)
        let hot = heat(vitals.heat)
        let diskUsed = vitals.diskFree.flatMap { free in vitals.diskTotal.flatMap { $0 > 0 ? 1 - free / $0 : nil } }
        let speed = vitals.wifiSpeed.map { ", \(whole($0)) Mbit/s" } ?? ""
        let hearing = model.microphone
        return VStack(alignment: .leading, spacing: 12) {
            card(ink, tint: hearing.talking ? ink.mint : nil) {
                VStack(alignment: .leading, spacing: 2) {
                    Eyebrow(text: "Voice Console", ink: ink).padding(.bottom, 4)
                    MicRow(name: hearing.name, fallbackLevel: hearing.level, muted: model.muted, ink: ink, meter: model.meter)
                    Rectangle().fill(ink.line).frame(height: 1)
                    Row(
                        symbol: "waveform.and.mic", name: "Conversation",
                        note: hearing.note + (hearing.delay == nil ? "" : " · latency"),
                        value: hearing.delay.map { String(format: "%.1f s", $0) } ?? "—",
                        ink: ink, tint: hearing.connected ? ink.mint : ink.secondary
                    ) { EmptyView() }
                }
            }

            card(ink) {
                VStack(alignment: .leading, spacing: 0) {
                    Eyebrow(text: "System Vitals", ink: ink).padding(.bottom, 4)
                    Row(
                        symbol: "memorychip", name: "Memory",
                        note: alarm(vitals.memory) == .none ? "\(size(vitals.memoryUsed)) used" : word(for: alarm(vitals.memory)),
                        value: percent(vitals.memory), ink: ink, tint: ink.accent
                    ) { Meter(value: vitals.memory, alarm: alarm(vitals.memory), ink: ink, tint: ink.accent) }
                    Row(
                        symbol: "cube", name: "Graphics", note: vitals.gpu == nil ? "Not reported" : word(for: alarm(vitals.gpu)),
                        value: percent(vitals.gpu), ink: ink, tint: ink.steel
                    ) { Meter(value: vitals.gpu, alarm: alarm(vitals.gpu), ink: ink, tint: ink.steel) }
                    Row(
                        symbol: "wifi", name: vitals.wifiName ?? "Wi-Fi", note: wifi.word + speed,
                        value: vitals.wifiSignal.map { "\($0) dBm" } ?? "n/a", ink: ink, tint: ink.mint
                    ) { SignalBars(level: wifi.level, ink: ink) }
                    Row(
                        symbol: "arrow.down", name: "Download", note: "Last 2 minutes",
                        value: vitals.download == nil ? "n/a" : size(vitals.download) + "/s", ink: ink, tint: ink.mint
                    ) { Trend(values: model.downHistory, color: ink.mint).frame(width: 76, height: 22) }
                    Row(
                        symbol: "arrow.up", name: "Upload", note: "Last 2 minutes",
                        value: vitals.upload == nil ? "n/a" : size(vitals.upload) + "/s", ink: ink, tint: ink.accent
                    ) { Trend(values: model.upHistory, color: ink.accent).frame(width: 76, height: 22) }
                    Row(
                        symbol: "internaldrive", name: "Disk", note: "\(size(vitals.diskFree)) free",
                        value: percent(diskUsed), ink: ink, tint: ink.steel
                    ) { Meter(value: diskUsed, alarm: alarm(diskUsed), ink: ink, tint: ink.steel) }
                    Row(
                        symbol: "thermometer.medium", name: "Thermal", note: "macOS thermal state",
                        value: hot.word, ink: ink, tint: Ink.color(of: hot.alarm, or: ink.secondary)
                    ) { EmptyView() }
                    if let battery = vitals.battery {
                        let bAlarm: Alarm = battery <= 0.1 ? .critical : battery <= 0.2 ? .warning : .none
                        Row(
                            symbol: vitals.charging ? "battery.100percent.bolt" : "battery.75percent", name: "Battery",
                            note: vitals.charging ? "Charging" : battery <= 0.2 ? "Low" : "On battery",
                            value: percent(battery), ink: ink, tint: Ink.color(of: bAlarm, or: ink.mint)
                        ) { Meter(value: battery, alarm: bAlarm, ink: ink, tint: ink.mint) }
                    }
                }
            }

            card(ink) {
                VStack(alignment: .leading, spacing: 6) {
                    HStack {
                        Eyebrow(text: "Voi's Jobs", ink: ink)
                        Spacer()
                        Text("UP \(duration(vitals.uptime))")
                            .font(.system(size: 9.5, weight: .semibold, design: .monospaced))
                            .foregroundStyle(ink.secondary)
                    }
                    if model.jobs.isEmpty {
                        Text("Idle — ask Voi to start something").font(.system(size: 11.5)).foregroundStyle(ink.secondary)
                    }
                    ForEach(Array(model.jobs.prefix(3).enumerated()), id: \.offset) { _, job in
                        let dotColor = job.status == "running" ? ink.accent : job.status == "completed" ? ink.mint : ink.secondary
                        HStack(spacing: 7) {
                            Circle().fill(dotColor).frame(width: 6, height: 6)
                            Text(job.title).font(.system(size: 12, weight: .medium)).lineLimit(1).foregroundStyle(ink.primary)
                            Spacer(minLength: 6)
                            Text("\(job.cost.isEmpty ? "" : job.cost + " · ")\(duration(model.now.timeIntervalSince(job.since)))")
                                .font(.system(size: 11, design: .monospaced))
                                .lineLimit(1).layoutPriority(1).foregroundStyle(ink.secondary)
                        }
                    }
                }
            }
            Spacer(minLength: 0)
        }
    }
}

struct SignalBars: View {
    let level: Int  // 0 to 4
    let ink: Ink

    var body: some View {
        HStack(alignment: .bottom, spacing: 3) {
            ForEach(1...4, id: \.self) { bar in
                RoundedRectangle(cornerRadius: 1.5).fill(bar <= level ? ink.mint : ink.track)
                    .frame(width: 4.5, height: 5 + CGFloat(bar) * 3.5)
            }
        }
        .accessibilityHidden(true)
    }
}

/// Reacts to the first click, although the window never becomes the active one.
final class ClickableHost<Content: View>: NSHostingView<Content> {
    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }
}

@MainActor
final class Dashboard {
    let model = DashboardModel()
    private var panel: FloatingPanel!
    private var host: ClickableHost<DashboardView>!
    private let queue = DispatchQueue(label: "voi.vitals", qos: .utility)
    private var timer: DispatchSourceTimer?
    private var placed = false
    private var lastShape: DashboardLayoutShape?

    init() {
        host = ClickableHost(
            rootView: DashboardView(
                model: model, close: { [weak self] in self?.show(false) }, mute: { [weak self] in self?.onMute() },
                stop: { [weak self] in self?.stop() }))
        panel = FloatingPanel(content: host)
        panel.ignoresMouseEvents = false
        panel.isMovableByWindowBackground = true
    }

    var isVisible: Bool { panel.isVisible }
    /// The real window, for photographs.
    var shown: NSWindow { panel }
    var hasKeyboard: Bool { panel.isKeyWindow }
    /// Writes the latch and says whether that worked. Tests put something harmless here.
    var press: (@escaping @Sendable (Bool) -> Void) -> Void = { $0(false) }
    var onMute: () -> Void = {}

    /// Nil follows the Mac.
    func setAppearance(_ name: NSAppearance.Name?) {
        panel.appearance = name.flatMap(NSAppearance.init(named:))
    }

    /// One click, no question. Then the panel stays open and shows how it goes.
    func stop() {
        show(true)
        guard !model.stopping.isOn else { return }
        model.stopping.pressed = Date()
        model.stopping.written = nil
        press { [weak self] written in
            DispatchQueue.main.async { self?.model.stopping.written = written }
        }
        // By then, either Voi has answered or the words have to change.
        DispatchQueue.main.asyncAfter(deadline: .now() + Stopping.patience + 0.1) { [weak self] in
            self?.model.objectWillChange.send()
        }
    }

    /// Moves the microphone's bar, if anybody can see it.
    func setLevel(_ level: Double?) {
        guard let level else {
            if model.meter.level != nil { model.meter.level = nil }
            return
        }
        guard isVisible, !model.muted, abs(level - (model.meter.level ?? -1)) > 0.02 else { return }
        model.meter.level = level
    }

    func show(_ visible: Bool) {
        guard visible != isVisible else { return }
        if !visible {
            timer?.cancel()
            timer = nil
            lastShape = nil
            model.meter.level = nil
            panel.orderOut(nil)
            return
        }
        model.now = Date()
        model.cpuHistory = []
        model.downHistory = []
        model.upHistory = []
        let reader = VitalsReader()
        let timer = DispatchSource.makeTimerSource(queue: queue)
        timer.schedule(deadline: .now(), repeating: 2, leeway: .milliseconds(200))
        timer.setEventHandler { [weak self] in
            let vitals = reader.read()
            DispatchQueue.main.async {
                guard let self, self.isVisible else { return }
                self.model.take(vitals)
                self.fit()
            }
        }
        timer.resume()
        self.timer = timer
        fit(force: true)
        panel.orderFrontRegardless()
    }

    /// Keeps the top left corner where it is, so that a new row does not make it jump.
    /// Skips measuring SwiftUI when the row count and optional sections did not change.
    private func fit(force: Bool = false) {
        let shape = model.layoutShape
        if !force && placed && shape == lastShape { return }
        lastShape = shape
        let size = host.fittingSize
        if !placed, let screen = (NSScreen.main ?? NSScreen.screens.first)?.visibleFrame {
            placed = true
            panel.setFrame(
                NSRect(x: screen.midX - size.width / 2, y: screen.maxY - size.height - 70, width: size.width, height: size.height), display: true)
        } else if panel.frame.size != size {
            panel.setFrame(
                NSRect(x: panel.frame.minX, y: panel.frame.maxY - size.height, width: size.width, height: size.height), display: true)
        }
    }
}
