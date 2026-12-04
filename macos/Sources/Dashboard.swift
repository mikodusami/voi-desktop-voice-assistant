// The big screen: what the computer and Voi are doing right now.
//
// A calm JARVIS-inspired telemetry surface: a deep midnight-indigo navigation rail with a
// curved cutout flowing into a pure-white (or obsidian dark) canvas, an indigo hero status
// banner, a 240-degree spectrum CPU arc gauge with a live knob, borderless metric tiles, a
// halftone dot-matrix CPU spline wave with a glowing live ring, paired white and royal-indigo
// circular donut cards, and a soft ice-lavender right rail with 2x2 color-coded Microphone,
// Conversation, Thermal and STOP tiles, a dual-layered indigo network spline chart, and
// Voi's Jobs.
//
// Colour always travels with words for colour-blind clarity, and the microphone meter stays
// isolated in `MicRow` + `LevelModel` so audio ticks never redraw the rest of the window.

import AppKit
import SwiftUI

struct Ink {
    let isDark: Bool
    let surface, card, well, primary, secondary, accent, accentSoft, mint, amber, crimson, steel, track, line, rim: Color

    // Seamless pure-white-with-accent (light) and borderless obsidian (dark) palettes.
    static func of(_ scheme: ColorScheme) -> Ink {
        scheme == .dark
            ? Ink(
                isDark: true,
                surface: hex(0x0D0F14), card: hex(0x151822), well: hex(0x12151D),
                primary: hex(0xF5F6F8), secondary: hex(0x8B93A3),
                accent: hex(0xFF6E3A), accentSoft: hex(0xFF6E3A).opacity(0.14),
                mint: hex(0x2EE59D), amber: hex(0xF7B955), crimson: hex(0xFF4557), steel: hex(0x6EA4FF),
                track: hex(0x1F2432), line: Color.white.opacity(0.06), rim: Color.white.opacity(0.06))
            : Ink(
                isDark: false,
                surface: hex(0xFFFFFF), card: hex(0xF5F6F8), well: hex(0xF6F7F9),
                primary: hex(0x111318), secondary: hex(0x6C7380),
                accent: hex(0xEA4E20), accentSoft: hex(0xEA4E20).opacity(0.10),
                mint: hex(0x0A8F5E), amber: hex(0xC27200), crimson: hex(0xDC2A3C), steel: hex(0x2B5FE3),
                track: hex(0xECEEF2), line: Color.black.opacity(0.05), rim: Color.black.opacity(0.04))
    }

    static func hex(_ value: Int) -> Color {
        Color(red: Double(value >> 16 & 255) / 255, green: Double(value >> 8 & 255) / 255, blue: Double(value & 255) / 255)
    }

    static func color(of alarm: Alarm, or calm: Color) -> Color {
        switch alarm {
        case .none: calm
        case .warning: hex(0xF59E0B)
        case .critical: hex(0xEF4444)
        }
    }
}

/// Dedicated JARVIS dashboard palette: midnight-indigo rail, pure-white or obsidian canvas,
/// soft ice-lavender right rail, and royal-indigo telemetry accents.
struct JarvisPalette {
    let isDark: Bool
    let canvas: Color
    let railTop: Color
    let railBottom: Color
    let railIcon: Color
    let railActiveIcon: Color
    let rightRail: Color
    let tileSurface: Color
    let elevatedCard: Color
    let cardShadow: Color
    let primary: Color
    let secondary: Color
    let track: Color
    let hairline: Color
    let heroTop: Color
    let heroBottom: Color
    let royalStart: Color
    let royalEnd: Color
    let periwinkle: Color
    let mint: Color
    let amber: Color
    let crimson: Color
    let cobalt: Color
    let violet: Color
    let tealStart: Color
    let tealEnd: Color

    static func of(_ scheme: ColorScheme) -> JarvisPalette {
        scheme == .dark
            ? JarvisPalette(
                isDark: true,
                canvas: Ink.hex(0x0D0F19),
                railTop: Ink.hex(0x211752),
                railBottom: Ink.hex(0x140D36),
                railIcon: Color.white.opacity(0.62),
                railActiveIcon: Ink.hex(0xB4B0FF),
                rightRail: Ink.hex(0x141728),
                tileSurface: Ink.hex(0x171B2C),
                elevatedCard: Ink.hex(0x1B2035),
                cardShadow: Color.black.opacity(0.34),
                primary: Ink.hex(0xF4F5FA),
                secondary: Ink.hex(0x9098B0),
                track: Ink.hex(0x262C44),
                hairline: Color.white.opacity(0.08),
                heroTop: Ink.hex(0x281B63),
                heroBottom: Ink.hex(0x3D2C8D),
                royalStart: Ink.hex(0x4C46D8),
                royalEnd: Ink.hex(0x6660F2),
                periwinkle: Ink.hex(0x8FA4FF),
                mint: Ink.hex(0x2EE59D),
                amber: Ink.hex(0xF7B955),
                crimson: Ink.hex(0xFF4D62),
                cobalt: Ink.hex(0x6390FF),
                violet: Ink.hex(0xB873FF),
                tealStart: Ink.hex(0x2EC9B9),
                tealEnd: Ink.hex(0x1EA69A))
            : JarvisPalette(
                isDark: false,
                canvas: Ink.hex(0xFFFFFF),
                railTop: Ink.hex(0x261857),
                railBottom: Ink.hex(0x1C1042),
                railIcon: Color.white.opacity(0.68),
                railActiveIcon: Ink.hex(0x241654),
                rightRail: Ink.hex(0xF1F3FA),
                tileSurface: Ink.hex(0xF6F7FC),
                elevatedCard: Ink.hex(0xFFFFFF),
                cardShadow: Ink.hex(0x1F184A).opacity(0.075),
                primary: Ink.hex(0x161829),
                secondary: Ink.hex(0x6E758C),
                track: Ink.hex(0xE8EAF4),
                hairline: Ink.hex(0x1E1B4B).opacity(0.07),
                heroTop: Ink.hex(0x241654),
                heroBottom: Ink.hex(0x37247A),
                royalStart: Ink.hex(0x4A45D1),
                royalEnd: Ink.hex(0x635EEB),
                periwinkle: Ink.hex(0x93A6F4),
                mint: Ink.hex(0x10B981),
                amber: Ink.hex(0xD97706),
                crimson: Ink.hex(0xE11D48),
                cobalt: Ink.hex(0x4F7DF3),
                violet: Ink.hex(0x9B59F5),
                tealStart: Ink.hex(0x4AD5C5),
                tealEnd: Ink.hex(0x26B7AA))
    }

    func alarmColor(_ state: Alarm, calm: Color) -> Color {
        switch state {
        case .none: calm
        case .warning: amber
        case .critical: crimson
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
            RoundedRectangle(cornerRadius: size * 0.32, style: .continuous)
                .fill(LinearGradient(colors: [top, bottom], startPoint: .topLeading, endPoint: .bottomTrailing))
                .shadow(color: top.opacity(0.28), radius: 6, y: 2)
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
        .background(Capsule().fill(color.opacity(0.11)))
    }
}

/// Shared seamless, borderless canvas shell for Voi's floating windows.
struct WindowShell<Content: View>: View {
    let width: CGFloat
    let ink: Ink
    var glow: Color? = nil
    @ViewBuilder let content: Content

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: 24, style: .continuous)
        let highlight = glow ?? ink.accent
        content
            .frame(width: width)
            .background(
                ZStack(alignment: .topLeading) {
                    ink.surface
                    RadialGradient(
                        colors: [highlight.opacity(ink.isDark ? 0.10 : 0.065), .clear],
                        center: .topLeading, startRadius: 0, endRadius: 380)
                })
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

/// Interactive navigation tabs along the midnight-indigo left rail.
enum DashboardTab: String, CaseIterable, Equatable {
    case overview
    case processor
    case voice
    case network
    case guardJobs

    var title: String {
        switch self {
        case .overview: "Overview"
        case .processor: "Processor"
        case .voice: "Voice"
        case .network: "Network"
        case .guardJobs: "Jobs & Guard"
        }
    }

    var symbol: String {
        switch self {
        case .overview: "square.grid.2x2.fill"
        case .processor: "cpu"
        case .voice: "waveform"
        case .network: "network"
        case .guardJobs: "shield.lefthalf.filled"
        }
    }
}

/// The parts of the panel that can change its height. Everything else fits in fixed space.
struct DashboardLayoutShape: Equatable {
    let busiestRows: Int
    let jobRows: Int
    let hasBattery: Bool
    let tab: DashboardTab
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

/// Live microphone level in its own observable box so audio ticks redraw only one tile body.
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
    @Published var tab: DashboardTab = .overview
    let meter = LevelModel()

    /// Whether the panel's row count or optional sections changed since last layout.
    var layoutShape: DashboardLayoutShape {
        DashboardLayoutShape(
            busiestRows: max(1, vitals.busiest.count),
            jobRows: max(1, min(jobs.count, 3)),
            hasBattery: vitals.battery != nil,
            tab: tab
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

/// Smoothly interpolates an RGB color along the 240-degree cyan-emerald-gold-coral-violet spectrum.
private func spectrumColor(at fraction: Double) -> Color {
    let stops: [(Double, Double, Double, Double)] = [
        (0.00, 0.22, 0.74, 0.98),  // Sky cyan
        (0.22, 0.08, 0.78, 0.56),  // Emerald mint
        (0.45, 0.65, 0.86, 0.22),  // Lime gold
        (0.66, 0.98, 0.68, 0.14),  // Warm amber
        (0.84, 0.96, 0.30, 0.38),  // Coral red
        (1.00, 0.66, 0.30, 0.96),  // Vivid violet
    ]
    let clamped = min(max(fraction, 0), 1)
    for index in 0..<(stops.count - 1) {
        let a = stops[index]
        let b = stops[index + 1]
        if clamped <= b.0 {
            let span = max(b.0 - a.0, 0.0001)
            let t = (clamped - a.0) / span
            return Color(
                red: a.1 + (b.1 - a.1) * t,
                green: a.2 + (b.2 - a.2) * t,
                blue: a.3 + (b.3 - a.3) * t)
        }
    }
    let last = stops.last!
    return Color(red: last.1, green: last.2, blue: last.3)
}

/// Subtle diagonal sheen plane for the hero banner without introducing a GeometryReader.
private struct BannerSheenShape: Shape {
    func path(in rect: CGRect) -> Path {
        var p = Path()
        p.move(to: CGPoint(x: rect.minX, y: rect.minY))
        p.addLine(to: CGPoint(x: rect.width * 0.34, y: rect.minY))
        p.addLine(to: CGPoint(x: rect.width * 0.22, y: rect.maxY))
        p.addLine(to: CGPoint(x: rect.minX, y: rect.maxY))
        p.closeSubpath()
        return p
    }
}

/// Concave-filleted active rail cutout that merges seamlessly from the midnight-indigo left
/// rail into the center canvas.
private struct RailCutoutShape: Shape {
    let fillet: CGFloat = 16
    let insetLeft: CGFloat = 12

    func path(in rect: CGRect) -> Path {
        let w = rect.maxX + 1.5  // +1.5pt bleed prevents any sub-pixel seam against the canvas.
        let f = min(fillet, rect.height / 4)
        let topY = rect.minY + f
        let botY = rect.maxY - f
        let pillR = (botY - topY) / 2
        let leftX = min(insetLeft, w - pillR - f)
        let capCenterX = leftX + pillR
        let midY = topY + pillR
        let k: CGFloat = 0.55228475 * pillR

        var p = Path()
        p.move(to: CGPoint(x: w, y: rect.minY))
        // Concave upper flare from vertical rail edge into horizontal top of the pill.
        p.addQuadCurve(to: CGPoint(x: w - f, y: topY), control: CGPoint(x: w, y: topY))
        p.addLine(to: CGPoint(x: capCenterX, y: topY))
        // Exact semicircular left cap via two cubic Bezier quarter-arcs.
        p.addCurve(
            to: CGPoint(x: leftX, y: midY),
            control1: CGPoint(x: capCenterX - k, y: topY),
            control2: CGPoint(x: leftX, y: midY - k))
        p.addCurve(
            to: CGPoint(x: capCenterX, y: botY),
            control1: CGPoint(x: leftX, y: midY + k),
            control2: CGPoint(x: capCenterX - k, y: botY))
        p.addLine(to: CGPoint(x: w - f, y: botY))
        // Concave lower flare returning vertically to the rail edge.
        p.addQuadCurve(to: CGPoint(x: w, y: rect.maxY), control: CGPoint(x: w, y: botY))
        p.closeSubpath()
        return p
    }
}

/// 240-degree open spectrum arc gauge with a live floating ring knob positioned at the
/// current CPU fraction.
private struct SpectrumArcGauge: View {
    let value: Double?
    let palette: JarvisPalette

    var body: some View {
        let clamped = value.flatMap { $0.isFinite ? min(max($0, 0), 1) : nil }
        let numberText = clamped.map { "\(whole(($0 * 100).rounded()))" } ?? "n/a"
        ZStack {
            Canvas { context, size in
                let center = CGPoint(x: size.width / 2, y: size.height * 0.56)
                let radius = min(size.width, size.height) * 0.42
                let lineWidth: CGFloat = 8.5
                let startDeg = 150.0
                let sweepDeg = 240.0

                // Subtle background track for empty state and visual grounding.
                var track = Path()
                track.addArc(
                    center: center, radius: radius,
                    startAngle: .degrees(startDeg), endAngle: .degrees(startDeg + sweepDeg), clockwise: false)
                context.stroke(
                    track,
                    with: .color(palette.track),
                    style: StrokeStyle(lineWidth: lineWidth, lineCap: .round))

                // Smooth 64-step spectrum arc so the arc and live knob share identical colors.
                let segments = 64
                let arcOpacity = clamped == nil ? 0.30 : 1.0
                for step in 0..<segments {
                    let t0 = Double(step) / Double(segments)
                    let t1 = Double(step + 1) / Double(segments)
                    let a0 = startDeg + sweepDeg * t0
                    let a1 = startDeg + sweepDeg * t1 + (step < segments - 1 ? 0.8 : 0)
                    var seg = Path()
                    seg.addArc(
                        center: center, radius: radius,
                        startAngle: .degrees(a0), endAngle: .degrees(a1), clockwise: false)
                    let cap: CGLineCap = (step == 0 || step == segments - 1) ? .round : .butt
                    context.stroke(
                        seg,
                        with: .color(spectrumColor(at: (t0 + t1) / 2).opacity(arcOpacity)),
                        style: StrokeStyle(lineWidth: lineWidth, lineCap: cap))
                }

                // Live knob positioned right on the arc at the current CPU fraction.
                if let clamped {
                    let angleRad = (startDeg + sweepDeg * clamped) * .pi / 180.0
                    let knobCenter = CGPoint(
                        x: center.x + radius * CGFloat(cos(angleRad)),
                        y: center.y + radius * CGFloat(sin(angleRad)))
                    let knobColor = spectrumColor(at: clamped)
                    context.fill(
                        Path(ellipseIn: CGRect(x: knobCenter.x - 10.5, y: knobCenter.y - 10.5, width: 21, height: 21)),
                        with: .color(knobColor.opacity(0.24)))
                    context.fill(
                        Path(ellipseIn: CGRect(x: knobCenter.x - 7.5, y: knobCenter.y - 7.5, width: 15, height: 15)),
                        with: .color(knobColor))
                    context.fill(
                        Path(ellipseIn: CGRect(x: knobCenter.x - 4.0, y: knobCenter.y - 4.0, width: 8, height: 8)),
                        with: .color(.white))
                }
            }
            VStack(spacing: 0) {
                Text(numberText)
                    .font(.system(size: clamped == nil ? 18 : 24, weight: .bold, design: .rounded))
                    .monospacedDigit()
                    .foregroundStyle(palette.primary)
                Text("CPU %")
                    .font(.system(size: 8.5, weight: .semibold, design: .monospaced))
                    .tracking(0.6)
                    .foregroundStyle(palette.secondary)
            }
            .offset(y: 7)
        }
        .frame(width: 108, height: 92)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Processor load: \(percent(value))")
    }
}

/// Halftone dot-matrix CPU spline wave with subtle vertical rules and a glowing live ring.
private struct HalftoneSplineWave: View {
    let values: [Double]
    let alarmState: Alarm
    let palette: JarvisPalette
    var chartHeight: CGFloat = 100

    var body: some View {
        let primaryColor: Color = switch alarmState {
        case .none: Ink.hex(0x16B981)
        case .warning: palette.amber
        case .critical: palette.crimson
        }
        let lowerDotTint: Color = switch alarmState {
        case .none: Ink.hex(0x38BDF8)
        case .warning: Ink.hex(0xFACC15)
        case .critical: Ink.hex(0xFB7185)
        }
        let waveStrokeEnd: Color = switch alarmState {
        case .none: Ink.hex(0x65D844)
        case .warning: Ink.hex(0xF59E0B)
        case .critical: Ink.hex(0xF43F5E)
        }

        VStack(spacing: 4) {
            Canvas { context, area in
                let padTop: CGFloat = 14
                let padBottom: CGFloat = 8
                let padX: CGFloat = 13
                let usableH = max(1, area.height - padTop - padBottom)
                let usableW = max(1, area.width - padX * 2)

                // Five quiet vertical guide rules.
                for idx in 0..<5 {
                    let x = padX + usableW * CGFloat(idx) / 4.0
                    var rule = Path()
                    rule.move(to: CGPoint(x: x, y: 2))
                    rule.addLine(to: CGPoint(x: x, y: area.height - 2))
                    context.stroke(rule, with: .color(palette.hairline), style: StrokeStyle(lineWidth: 1))
                }

                guard values.count > 1 else {
                    // Calm baseline when waiting for first samples.
                    var base = Path()
                    let y = area.height - padBottom
                    base.move(to: CGPoint(x: padX, y: y))
                    base.addLine(to: CGPoint(x: area.width - padX, y: y))
                    context.stroke(
                        base,
                        with: .color(palette.secondary.opacity(0.28)),
                        style: StrokeStyle(lineWidth: 1.5, dash: [4, 5]))
                    return
                }

                let step = usableW / 59.0
                let startX = area.width - padX - step * CGFloat(values.count - 1)
                let points = values.enumerated().map { index, raw -> CGPoint in
                    let clamped = raw.isFinite ? min(max(raw, 0), 1) : 0
                    return CGPoint(
                        x: startX + step * CGFloat(index),
                        y: area.height - padBottom - usableH * CGFloat(clamped))
                }

                var curve = Path()
                curve.move(to: points[0])
                for (a, b) in zip(points, points.dropFirst()) {
                    curve.addQuadCurve(to: CGPoint(x: (a.x + b.x) / 2, y: (a.y + b.y) / 2), control: a)
                }
                curve.addLine(to: points.last!)

                // Halftone dot-matrix fill clipped beneath the spline curve.
                var fillRegion = curve
                fillRegion.addLine(to: CGPoint(x: points.last!.x, y: area.height - 2))
                fillRegion.addLine(to: CGPoint(x: points[0].x, y: area.height - 2))
                fillRegion.closeSubpath()

                context.drawLayer { layer in
                    layer.clip(to: fillRegion)
                    let minY = points.map(\.y).min() ?? padTop
                    let maxY = area.height - 2
                    let spanY = max(1, maxY - minY)
                    let colStep: CGFloat = 7.0
                    let rowStep: CGFloat = 6.2
                    let dotR: CGFloat = 1.65

                    var y = minY + 3
                    while y < maxY {
                        let depth = Double(min(max((y - minY) / spanY, 0), 1))
                        let opacity = (palette.isDark ? 0.72 : 0.78) * (1.0 - depth * 0.72)
                        let dotColor = depth < 0.55 ? primaryColor : lowerDotTint
                        var x = points[0].x + 2
                        while x <= points.last!.x {
                            layer.fill(
                                Path(ellipseIn: CGRect(x: x - dotR, y: y - dotR, width: dotR * 2, height: dotR * 2)),
                                with: .color(dotColor.opacity(opacity)))
                            x += colStep
                        }
                        y += rowStep
                    }
                }

                // Soft luminous halo behind the spline line.
                context.stroke(
                    curve,
                    with: .color(primaryColor.opacity(palette.isDark ? 0.28 : 0.18)),
                    style: StrokeStyle(lineWidth: 6.0, lineCap: .round, lineJoin: .round))

                // Main spline stroke.
                context.stroke(
                    curve,
                    with: .linearGradient(
                        Gradient(colors: [primaryColor, waveStrokeEnd, primaryColor]),
                        startPoint: CGPoint(x: padX, y: 0),
                        endPoint: CGPoint(x: area.width - padX, y: 0)),
                    style: StrokeStyle(lineWidth: 2.6, lineCap: .round, lineJoin: .round))

                // Live drop guide and glowing live ring at the newest reading.
                if let tip = points.last {
                    var drop = Path()
                    drop.move(to: CGPoint(x: tip.x, y: tip.y + 7))
                    drop.addLine(to: CGPoint(x: tip.x, y: area.height - 2))
                    context.stroke(
                        drop,
                        with: .color(primaryColor.opacity(0.45)),
                        style: StrokeStyle(lineWidth: 1.2, dash: [2.5, 2.5]))

                    context.fill(
                        Path(ellipseIn: CGRect(x: tip.x - 11.5, y: tip.y - 11.5, width: 23, height: 23)),
                        with: .color(primaryColor.opacity(0.22)))
                    context.fill(
                        Path(ellipseIn: CGRect(x: tip.x - 7.0, y: tip.y - 7.0, width: 14, height: 14)),
                        with: .color(primaryColor))
                    context.fill(
                        Path(ellipseIn: CGRect(x: tip.x - 3.3, y: tip.y - 3.3, width: 6.6, height: 6.6)),
                        with: .color(.white))
                }
            }
            .frame(height: chartHeight)

            HStack {
                Text("-2m")
                Spacer()
                Text("-90s")
                Spacer()
                Text("-60s")
                Spacer()
                Text("-30s")
                Spacer()
                Text("Live")
                    .foregroundStyle(primaryColor)
            }
            .font(.system(size: 9.5, weight: .semibold, design: .monospaced))
            .foregroundStyle(palette.secondary.opacity(0.85))
            .padding(.horizontal, 4)
        }
        .accessibilityHidden(true)
    }
}

/// Circular donut progress ring for the paired Memory (white) and Storage (royal-indigo) cards.
private struct DonutGauge: View {
    let value: Double?
    let ringColor: Color
    let trackColor: Color
    let textColor: Color

    var body: some View {
        let clamped = value.flatMap { $0.isFinite ? min(max($0, 0), 1) : nil }
        ZStack {
            Circle()
                .stroke(trackColor, lineWidth: 5.5)
            if let clamped {
                Circle()
                    .trim(from: 0, to: CGFloat(max(clamped, 0.02)))
                    .stroke(ringColor, style: StrokeStyle(lineWidth: 5.5, lineCap: .round))
                    .rotationEffect(.degrees(-90))
            }
            Text(percent(value))
                .font(.system(size: 11.5, weight: .bold, design: .rounded))
                .monospacedDigit()
                .foregroundStyle(textColor)
        }
        .frame(width: 52, height: 52)
        .accessibilityHidden(true)
    }
}

/// Dual-layered filled indigo spline network chart (back periwinkle Upload, front royal-indigo Download).
private struct DualIndigoSplineChart: View {
    let downValues: [Double]
    let upValues: [Double]
    let palette: JarvisPalette
    var chartHeight: CGFloat = 92

    var body: some View {
        Canvas { context, area in
            let padTop: CGFloat = 10
            let padBottom: CGFloat = 4
            let padX: CGFloat = 4
            let usableH = max(1, area.height - padTop - padBottom)
            let usableW = max(1, area.width - padX * 2)

            // Quiet horizontal gridlines.
            for fraction in [0.25, 0.55, 0.85] {
                let y = padTop + usableH * fraction
                var rule = Path()
                rule.move(to: CGPoint(x: padX, y: y))
                rule.addLine(to: CGPoint(x: area.width - padX, y: y))
                context.stroke(rule, with: .color(palette.hairline), style: StrokeStyle(lineWidth: 0.9))
            }

            func makeArea(_ series: [Double], scaleFloor: Double) -> (fill: Path, stroke: Path)? {
                guard series.count > 1 else { return nil }
                let peak = max(series.filter(\.isFinite).max() ?? 0, scaleFloor)
                let step = usableW / CGFloat(max(series.count - 1, 1))
                let pts = series.enumerated().map { idx, raw -> CGPoint in
                    let clamped = raw.isFinite ? min(max(raw, 0) / peak, 1) : 0
                    return CGPoint(
                        x: padX + step * CGFloat(idx),
                        y: area.height - padBottom - usableH * CGFloat(clamped) * 0.92)
                }
                var line = Path()
                line.move(to: pts[0])
                for (a, b) in zip(pts, pts.dropFirst()) {
                    line.addQuadCurve(to: CGPoint(x: (a.x + b.x) / 2, y: (a.y + b.y) / 2), control: a)
                }
                line.addLine(to: pts.last!)
                var closed = line
                closed.addLine(to: CGPoint(x: pts.last!.x, y: area.height - padBottom))
                closed.addLine(to: CGPoint(x: pts[0].x, y: area.height - padBottom))
                closed.closeSubpath()
                return (closed, line)
            }

            // Back layer: Upload in soft periwinkle-lavender.
            if let up = makeArea(upValues, scaleFloor: 5_000) {
                context.fill(
                    up.fill,
                    with: .linearGradient(
                        Gradient(colors: [
                            palette.periwinkle.opacity(palette.isDark ? 0.52 : 0.62),
                            palette.periwinkle.opacity(palette.isDark ? 0.14 : 0.20),
                        ]),
                        startPoint: CGPoint(x: 0, y: padTop),
                        endPoint: CGPoint(x: 0, y: area.height)))
                context.stroke(
                    up.stroke,
                    with: .color(palette.periwinkle.opacity(0.85)),
                    style: StrokeStyle(lineWidth: 1.4, lineCap: .round, lineJoin: .round))
            }

            // Front layer: Download in rich royal-indigo.
            if let down = makeArea(downValues, scaleFloor: 10_000) {
                context.fill(
                    down.fill,
                    with: .linearGradient(
                        Gradient(colors: [
                            palette.royalStart.opacity(palette.isDark ? 0.88 : 0.90),
                            palette.royalEnd.opacity(palette.isDark ? 0.65 : 0.72),
                        ]),
                        startPoint: CGPoint(x: 0, y: padTop),
                        endPoint: CGPoint(x: 0, y: area.height)))
                context.stroke(
                    down.stroke,
                    with: .color(palette.royalStart),
                    style: StrokeStyle(lineWidth: 1.8, lineCap: .round, lineJoin: .round))
            }
        }
        .frame(height: chartHeight)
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
        let statusText = muted ? "Muted" : level == nil ? "Idle" : "Live"
        let statusColor = muted ? ink.crimson : (level == nil ? ink.secondary : ink.mint)
        let shortName = name.replacingOccurrences(of: " Microphone", with: "")

        VStack(alignment: .leading, spacing: 5) {
            HStack(spacing: 4) {
                Text(statusText)
                    .font(.system(size: 11.5, weight: .bold))
                    .foregroundStyle(ink.primary)
                Spacer(minLength: 2)
                // Compact 8-segment studio LED level strip.
                let emptySlot = ink.isDark ? Color.white.opacity(0.13) : ink.track
                HStack(spacing: 2) {
                    ForEach(0..<8, id: \.self) { index in
                        let lit = !muted && level != nil && Double(index) / 8.0 < active
                        let barColor: Color = index >= 6 ? ink.crimson : index >= 5 ? ink.amber : ink.mint
                        RoundedRectangle(cornerRadius: 1.2)
                            .fill(lit ? barColor : emptySlot)
                            .frame(width: 3.8, height: 9)
                    }
                }
                .accessibilityHidden(true)
            }
            HStack(spacing: 5) {
                Circle().fill(statusColor).frame(width: 5.5, height: 5.5)
                Text(shortName)
                    .font(.system(size: 10, weight: .medium))
                    .foregroundStyle(ink.secondary)
                    .lineLimit(1)
            }
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Microphone: \(statusText), \(shortName)")
    }
}

/// Large 24-segment studio input meter for the Voice tab. Observes only `meter` so
/// 10-25 Hz audio ticks never redraw `DashboardView`.
private struct VoiceStudioMeter: View {
    let name: String
    let fallbackLevel: Double?
    let muted: Bool
    let palette: JarvisPalette
    @ObservedObject var meter: LevelModel

    var body: some View {
        let level = muted ? nil : (meter.level ?? fallbackLevel)
        let active = min((level ?? 0) * 3, 1)
        let statusText = muted ? "Muted" : level == nil ? "Idle" : "Live"
        let statusColor = muted ? palette.crimson : (level == nil ? palette.secondary : palette.mint)
        let emptySlot = palette.isDark ? Color.white.opacity(0.11) : palette.track

        VStack(alignment: .leading, spacing: 12) {
            HStack {
                VStack(alignment: .leading, spacing: 2) {
                    Text("Studio Input Meter")
                        .font(.system(size: 13.5, weight: .bold))
                        .foregroundStyle(palette.primary)
                    Text(name)
                        .font(.system(size: 11, weight: .medium))
                        .foregroundStyle(palette.secondary)
                        .lineLimit(1)
                }
                Spacer()
                StatusPill(label: statusText, color: statusColor, dot: !muted && level != nil)
            }

            HStack(spacing: 4) {
                ForEach(0..<24, id: \.self) { index in
                    let lit = !muted && level != nil && Double(index) / 24.0 < active
                    let barColor: Color = index >= 20 ? palette.crimson : index >= 15 ? palette.amber : palette.mint
                    RoundedRectangle(cornerRadius: 3, style: .continuous)
                        .fill(lit ? barColor : emptySlot)
                        .frame(maxWidth: .infinity)
                        .frame(height: 26)
                }
            }
            .accessibilityHidden(true)

            HStack {
                Text("-48 dB")
                Spacer()
                Text("-24 dB")
                Spacer()
                Text("-12 dB")
                Spacer()
                Text("0 dB")
            }
            .font(.system(size: 9.5, weight: .semibold, design: .monospaced))
            .foregroundStyle(palette.secondary.opacity(0.85))
        }
        .padding(16)
        .background(
            RoundedRectangle(cornerRadius: 18, style: .continuous)
                .fill(palette.elevatedCard)
                .shadow(color: palette.cardShadow, radius: 14, y: 4))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Studio input meter for \(name): \(statusText)")
    }
}

struct DashboardView: View {
    @ObservedObject var model: DashboardModel
    var close: () -> Void = {}
    var mute: () -> Void = {}
    var stop: () -> Void = {}
    var onTabChange: () -> Void = {}
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let ink = Ink.of(scheme)
        let palette = JarvisPalette.of(scheme)
        let shape = RoundedRectangle(cornerRadius: 24, style: .continuous)

        HStack(spacing: 0) {
            leftRail(palette)
                .frame(width: 68)
            centerCanvas(palette)
                .frame(width: 532)
            rightRail(palette, ink: ink)
                .frame(width: 320)
        }
        .frame(width: 920)
        .fixedSize(horizontal: false, vertical: true)
        .background(palette.canvas)
        .clipShape(shape)
    }

    // MARK: - Left Midnight-Indigo Rail with Interactive Tabs & Curved Active Cutout

    private func leftRail(_ palette: JarvisPalette) -> some View {
        let stopActive = model.stopping.isOn
        return VStack(spacing: 0) {
            // Brand emblem at top of rail — clicking returns to Overview.
            Button {
                selectTab(.overview)
            } label: {
                VStack(spacing: 5) {
                    ZStack {
                        RoundedRectangle(cornerRadius: 11, style: .continuous)
                            .fill(
                                LinearGradient(
                                    colors: stopActive
                                        ? [Ink.hex(0xFF5E6C), Ink.hex(0xD82038)]
                                        : [Ink.hex(0x6D68FF), Ink.hex(0x463FD0)],
                                    startPoint: .topLeading, endPoint: .bottomTrailing))
                            .frame(width: 34, height: 34)
                            .shadow(color: Color.black.opacity(0.28), radius: 6, y: 2)
                        HStack(spacing: 3) {
                            Capsule().fill(.white.opacity(0.88)).frame(width: 3.2, height: 9)
                            Capsule().fill(.white).frame(width: 3.5, height: 18)
                            Capsule().fill(.white.opacity(0.88)).frame(width: 3.2, height: 9)
                        }
                    }
                    Text("VOI")
                        .font(.system(size: 9.5, weight: .heavy, design: .monospaced))
                        .tracking(1.8)
                        .foregroundStyle(.white.opacity(0.92))
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .help("Overview")
            .accessibilityLabel("Voi Overview")
            .padding(.top, 22)
            .padding(.bottom, 26)

            // Interactive navigation tabs: active tab carries the concave cutout into the canvas.
            VStack(spacing: 2) {
                ForEach(DashboardTab.allCases, id: \.self) { tab in
                    railTabButton(tab, palette: palette)
                }
            }

            Spacer(minLength: 24)

            // Close affordance at bottom of the rail.
            Button(action: close) {
                Image(systemName: "rectangle.portrait.and.arrow.right")
                    .font(.system(size: 14, weight: .medium))
                    .foregroundStyle(palette.railIcon)
                    .frame(width: 38, height: 38)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .help("Close dashboard")
            .accessibilityLabel("Close")
            .padding(.bottom, 18)
        }
        .frame(maxHeight: .infinity)
        .background(
            LinearGradient(
                colors: [palette.railTop, palette.railBottom],
                startPoint: .top, endPoint: .bottom))
    }

    private func selectTab(_ tab: DashboardTab) {
        guard model.tab != tab else { return }
        model.tab = tab
        onTabChange()
    }

    private func railTabButton(_ tab: DashboardTab, palette: JarvisPalette) -> some View {
        let selected = model.tab == tab
        return Button {
            selectTab(tab)
        } label: {
            ZStack {
                if selected {
                    RailCutoutShape()
                        .fill(palette.canvas)
                        .frame(width: 68, height: 78)
                }
                Image(systemName: tab.symbol)
                    .font(.system(size: selected ? 16 : 15, weight: selected ? .semibold : .medium))
                    .foregroundStyle(selected ? palette.railActiveIcon : palette.railIcon)
                    .offset(x: selected ? 4 : 0)
            }
            .frame(width: 68, height: selected ? 78 : 46)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .help(tab.title)
        .accessibilityLabel(tab.title)
        .accessibilityAddTraits(selected ? .isSelected : [])
    }

    // MARK: - Center Pure-White / Obsidian Canvas (Tab Router)

    @ViewBuilder
    private func centerCanvas(_ palette: JarvisPalette) -> some View {
        Group {
            switch model.tab {
            case .overview: overviewTab(palette)
            case .processor: processorTab(palette)
            case .voice: voiceTab(palette)
            case .network: networkTab(palette)
            case .guardJobs: guardJobsTab(palette)
            }
        }
        .padding(.horizontal, 22)
        .padding(.top, 18)
        .padding(.bottom, 20)
        .frame(maxHeight: .infinity, alignment: .topLeading)
    }

    private func overviewTab(_ palette: JarvisPalette) -> some View {
        let vitals = model.vitals
        let cpuAlarm = alarm(vitals.cpu)
        let cpuBadgeColor: Color = vitals.cpu == nil
            ? palette.secondary
            : palette.alarmColor(cpuAlarm, calm: palette.mint)
        let cpuBadgeLabel = vitals.cpu == nil ? "Idle" : word(for: cpuAlarm)
        let wifi = wifiQuality(vitals.wifiSignal)

        return VStack(alignment: .leading, spacing: 16) {
            heroBanner(palette, wifi: wifi)

            // Processor header + 240-degree spectrum arc CPU gauge with live knob.
            HStack(alignment: .center, spacing: 12) {
                VStack(alignment: .leading, spacing: 6) {
                    StatusPill(label: cpuBadgeLabel, color: cpuBadgeColor, dot: vitals.cpu != nil)
                    Text("Processor Telemetry")
                        .font(.system(size: 21, weight: .bold, design: .rounded))
                        .foregroundStyle(palette.primary)
                    HStack(spacing: 6) {
                        Image(systemName: "cpu.fill")
                            .font(.system(size: 11))
                            .foregroundStyle(palette.royalStart)
                        Text(
                            vitals.cores.isEmpty
                                ? "Waiting for macOS core readings"
                                : "\(vitals.cores.count) cores active · \(vitals.busiest.first.map { "Top: \($0.name)" } ?? "System calm")"
                        )
                        .font(.system(size: 11.5, weight: .medium))
                        .foregroundStyle(palette.secondary)
                        .lineLimit(1)
                    }
                }
                Spacer(minLength: 8)
                SpectrumArcGauge(value: vitals.cpu, palette: palette)
            }

            // Four borderless metric tiles.
            metricTiles(palette, wifi: wifi)

            // Halftone dot-matrix CPU spline wave with glowing live ring.
            VStack(alignment: .leading, spacing: 8) {
                HStack(alignment: .center) {
                    Text("Processor Load Wave")
                        .font(.system(size: 13.5, weight: .bold))
                        .foregroundStyle(palette.primary)
                    Spacer()
                    if !vitals.cores.isEmpty {
                        // Ultra-compact per-core load mini bars beside the header.
                        HStack(spacing: 2.5) {
                            ForEach(Array(vitals.cores.enumerated()), id: \.offset) { _, load in
                                let c = load.isFinite ? min(max(load, 0), 1) : 0
                                let barColor = c >= 0.92 ? palette.crimson : c >= 0.75 ? palette.amber : palette.royalStart
                                RoundedRectangle(cornerRadius: 1.5)
                                    .fill(barColor.opacity(0.85))
                                    .frame(width: 3.5, height: max(4, 14 * c))
                            }
                        }
                        .frame(height: 14, alignment: .bottom)
                        .accessibilityHidden(true)
                        Text("\(vitals.cores.count)C")
                            .font(.system(size: 9.5, weight: .semibold, design: .monospaced))
                            .foregroundStyle(palette.secondary)
                    }
                }
                HalftoneSplineWave(values: model.cpuHistory, alarmState: cpuAlarm, palette: palette)
            }

            // Compact busiest apps row (keeps layoutShape.busiestRows reflected cleanly).
            busiestStrip(palette, maxRows: 3)

            // Paired White + Royal-Indigo circular donut gauge cards.
            memoryAndStoragePair(palette)
        }
    }

    /// Processor & Cores deep-dive tab.
    private func processorTab(_ palette: JarvisPalette) -> some View {
        let vitals = model.vitals
        let cpuAlarm = alarm(vitals.cpu)
        let cpuBadgeColor: Color = vitals.cpu == nil
            ? palette.secondary
            : palette.alarmColor(cpuAlarm, calm: palette.mint)
        let cpuBadgeLabel = vitals.cpu == nil ? "Idle" : word(for: cpuAlarm)
        let finiteHistory = model.cpuHistory.filter(\.isFinite)
        let peakCpu = finiteHistory.max()
        let avgCpu = finiteHistory.isEmpty ? nil : finiteHistory.reduce(0, +) / Double(finiteHistory.count)

        return VStack(alignment: .leading, spacing: 15) {
            HStack(alignment: .center, spacing: 12) {
                VStack(alignment: .leading, spacing: 6) {
                    StatusPill(label: cpuBadgeLabel, color: cpuBadgeColor, dot: vitals.cpu != nil)
                    Text("Processor & Cores")
                        .font(.system(size: 21, weight: .bold, design: .rounded))
                        .foregroundStyle(palette.primary)
                    Text(
                        vitals.cores.isEmpty
                            ? "Waiting for per-core telemetry from macOS"
                            : "\(vitals.cores.count) logical cores · 2-minute live history"
                    )
                    .font(.system(size: 11.5, weight: .medium))
                    .foregroundStyle(palette.secondary)
                }
                Spacer(minLength: 8)
                SpectrumArcGauge(value: vitals.cpu, palette: palette)
            }

            HStack(spacing: 10) {
                metricTile(
                    symbol: "gauge.with.dots.needle.67percent",
                    tint: cpuBadgeColor,
                    label: "Current",
                    value: percent(vitals.cpu),
                    unit: cpuBadgeLabel,
                    palette: palette)
                metricTile(
                    symbol: "arrow.up.right",
                    tint: palette.amber,
                    label: "2m Peak",
                    value: percent(peakCpu),
                    unit: "Highest reading",
                    palette: palette)
                metricTile(
                    symbol: "chart.line.flattrend.xyaxis",
                    tint: palette.royalStart,
                    label: "2m Average",
                    value: percent(avgCpu),
                    unit: "\(finiteHistory.count) samples",
                    palette: palette)
            }

            // Full Per-Core Load Matrix Card.
            VStack(alignment: .leading, spacing: 10) {
                HStack {
                    Text("Per-Core Load Matrix")
                        .font(.system(size: 13.5, weight: .bold))
                        .foregroundStyle(palette.primary)
                    Spacer()
                    Text(vitals.cores.isEmpty ? "WAITING" : "\(vitals.cores.count) CORES")
                        .font(.system(size: 9.5, weight: .semibold, design: .monospaced))
                        .foregroundStyle(palette.secondary)
                }
                if vitals.cores.isEmpty {
                    Text("Waiting for processor telemetry")
                        .font(.system(size: 11.5))
                        .foregroundStyle(palette.secondary)
                        .frame(maxWidth: .infinity, minHeight: 82, alignment: .center)
                } else {
                    HStack(alignment: .bottom, spacing: 6) {
                        ForEach(Array(vitals.cores.enumerated()), id: \.offset) { idx, load in
                            let c = load.isFinite ? min(max(load, 0), 1) : 0
                            let barColor = c >= 0.92 ? palette.crimson : c >= 0.75 ? palette.amber : palette.royalStart
                            VStack(spacing: 4) {
                                ZStack(alignment: .bottom) {
                                    RoundedRectangle(cornerRadius: 6, style: .continuous)
                                        .fill(palette.track)
                                    RoundedRectangle(cornerRadius: 6, style: .continuous)
                                        .fill(LinearGradient(colors: [barColor, barColor.opacity(0.62)], startPoint: .top, endPoint: .bottom))
                                        .frame(height: max(5, 72 * c))
                                }
                                .frame(height: 72)
                                Text("C\(idx + 1)")
                                    .font(.system(size: 8.5, weight: .semibold, design: .monospaced))
                                    .foregroundStyle(palette.secondary)
                            }
                            .frame(maxWidth: .infinity)
                        }
                    }
                }
            }
            .padding(14)
            .background(
                RoundedRectangle(cornerRadius: 16, style: .continuous)
                    .fill(palette.elevatedCard)
                    .shadow(color: palette.cardShadow, radius: 12, y: 3))

            VStack(alignment: .leading, spacing: 8) {
                HStack {
                    Text("Processor Load Wave")
                        .font(.system(size: 13.5, weight: .bold))
                        .foregroundStyle(palette.primary)
                    Spacer()
                    Text("0–100% · LIVE")
                        .font(.system(size: 9.5, weight: .semibold, design: .monospaced))
                        .foregroundStyle(palette.secondary)
                }
                HalftoneSplineWave(values: model.cpuHistory, alarmState: cpuAlarm, palette: palette, chartHeight: 116)
            }

            busiestStrip(palette, maxRows: 4)
        }
    }

    /// Voice & Audio deep-dive tab (keeps microphone level strictly isolated inside VoiceStudioMeter).
    private func voiceTab(_ palette: JarvisPalette) -> some View {
        let hearing = model.microphone
        let stopOn = model.stopping.isOn
        let stateColor: Color = stopOn
            ? palette.crimson
            : (model.muted ? palette.crimson
                : model.voice == .listening ? palette.mint
                : model.voice == .speaking ? palette.royalStart
                : palette.secondary)
        let voiceStateLabel = model.muted ? "Muted" : (model.voice?.label ?? "Standing by")

        return VStack(alignment: .leading, spacing: 16) {
            // Voice status banner with direct Mute / Unmute control.
            ZStack {
                RoundedRectangle(cornerRadius: 18, style: .continuous)
                    .fill(
                        LinearGradient(
                            colors: model.muted
                                ? [Ink.hex(0x6E142D), Ink.hex(0xA81D3A)]
                                : [palette.heroTop, palette.heroBottom],
                            startPoint: .topLeading, endPoint: .bottomTrailing))
                BannerSheenShape()
                    .fill(Color.white.opacity(0.045))
                    .clipShape(RoundedRectangle(cornerRadius: 18, style: .continuous))

                HStack(spacing: 12) {
                    VStack(alignment: .leading, spacing: 5) {
                        HStack(spacing: 6) {
                            Circle().fill(stateColor).frame(width: 6, height: 6)
                            Text(voiceStateLabel.uppercased())
                                .font(.system(size: 9, weight: .bold, design: .monospaced))
                                .tracking(1.1)
                                .foregroundStyle(.white.opacity(0.9))
                        }
                        .padding(.horizontal, 8).padding(.vertical, 3)
                        .background(Capsule().fill(Color.white.opacity(0.12)))

                        Text("Voice & Acoustics")
                            .font(.system(size: 18, weight: .bold, design: .rounded))
                            .foregroundStyle(.white)
                        Text(hearing.name)
                            .font(.system(size: 11.5, weight: .medium))
                            .foregroundStyle(.white.opacity(0.78))
                            .lineLimit(1)
                    }
                    Spacer()
                    Button { mute() } label: {
                        HStack(spacing: 6) {
                            Image(systemName: model.muted ? "mic.fill" : "mic.slash.fill")
                                .font(.system(size: 11.5, weight: .bold))
                            Text(model.muted ? "Unmute" : "Mute Mic")
                                .font(.system(size: 12, weight: .bold))
                        }
                        .foregroundStyle(model.muted ? Ink.hex(0x241654) : .white)
                        .padding(.horizontal, 14).padding(.vertical, 8)
                        .background(Capsule().fill(model.muted ? Color.white : Color.white.opacity(0.18)))
                        .contentShape(Capsule())
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(model.muted ? "Unmute microphone" : "Mute microphone")
                }
                .padding(.horizontal, 18).padding(.vertical, 14)
            }
            .frame(height: 98)

            // Isolated 24-segment studio LED input meter.
            VoiceStudioMeter(
                name: hearing.name,
                fallbackLevel: hearing.level,
                muted: model.muted,
                palette: palette,
                meter: model.meter)

            // Paired White (Conversation Link) + Royal-Indigo (Turn Latency) cards.
            HStack(spacing: 12) {
                HStack(spacing: 10) {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("Conversation")
                            .font(.system(size: 13.5, weight: .bold))
                            .foregroundStyle(palette.primary)
                        Text(hearing.note)
                            .font(.system(size: 11.5, weight: .semibold))
                            .foregroundStyle(hearing.connected ? palette.mint : palette.secondary)
                        Text(hearing.talking ? "Live session active" : "Waiting for wake word")
                            .font(.system(size: 10, weight: .medium))
                            .foregroundStyle(palette.secondary)
                    }
                    Spacer()
                    Image(systemName: hearing.connected ? "checkmark.circle.fill" : "waveform.and.mic")
                        .font(.system(size: 26, weight: .semibold))
                        .foregroundStyle(hearing.connected ? palette.mint : palette.secondary.opacity(0.6))
                }
                .padding(.horizontal, 14).padding(.vertical, 14)
                .frame(maxWidth: .infinity)
                .background(
                    RoundedRectangle(cornerRadius: 18, style: .continuous)
                        .fill(palette.elevatedCard)
                        .shadow(color: palette.cardShadow, radius: 14, y: 4))

                HStack(spacing: 10) {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("Turn Latency")
                            .font(.system(size: 13.5, weight: .bold))
                            .foregroundStyle(.white)
                        Text("Speech to first audio")
                            .font(.system(size: 10.5, weight: .medium))
                            .foregroundStyle(.white.opacity(0.78))
                            .lineLimit(1)
                    }
                    Spacer()
                    Text(hearing.delay.map { String(format: "%.1fs", $0) } ?? "—")
                        .font(.system(size: 22, weight: .bold, design: .rounded))
                        .monospacedDigit()
                        .foregroundStyle(.white)
                }
                .padding(.horizontal, 14).padding(.vertical, 14)
                .frame(maxWidth: .infinity)
                .background(
                    RoundedRectangle(cornerRadius: 18, style: .continuous)
                        .fill(LinearGradient(colors: [palette.royalStart, palette.royalEnd], startPoint: .topLeading, endPoint: .bottomTrailing))
                        .shadow(color: palette.royalStart.opacity(palette.isDark ? 0.35 : 0.28), radius: 14, y: 5))
            }

            // Honest acoustic pipeline summary strip (derived purely from DashboardModel).
            VStack(alignment: .leading, spacing: 10) {
                Text("Audio Pipeline State")
                    .font(.system(size: 13, weight: .bold))
                    .foregroundStyle(palette.primary)
                HStack(spacing: 10) {
                    metricTile(
                        symbol: model.muted ? "mic.slash.fill" : "mic.fill",
                        tint: model.muted ? palette.crimson : palette.mint,
                        label: "Capture",
                        value: model.muted ? "Muted" : "Open",
                        unit: model.muted ? "Audio blocked" : "Ready to listen",
                        palette: palette)
                    metricTile(
                        symbol: "antenna.radiowaves.left.and.right",
                        tint: hearing.connected ? palette.mint : palette.cobalt,
                        label: "Session",
                        value: hearing.talking ? "Active" : "Idle",
                        unit: hearing.note,
                        palette: palette)
                    metricTile(
                        symbol: "speaker.wave.2.fill",
                        tint: palette.royalStart,
                        label: "Assistant",
                        value: model.voice?.label ?? "Standby",
                        unit: "Reported by Voi",
                        palette: palette)
                }
            }
            .padding(14)
            .background(
                RoundedRectangle(cornerRadius: 16, style: .continuous)
                    .fill(palette.tileSurface))
        }
    }

    /// Network & Storage deep-dive tab.
    private func networkTab(_ palette: JarvisPalette) -> some View {
        let vitals = model.vitals
        let wifi = wifiQuality(vitals.wifiSignal)
        let peakDown = model.downHistory.filter(\.isFinite).max()
        let peakUp = model.upHistory.filter(\.isFinite).max()

        return VStack(alignment: .leading, spacing: 16) {
            // Wi-Fi Signal Header Card.
            HStack(alignment: .center, spacing: 12) {
                VStack(alignment: .leading, spacing: 6) {
                    StatusPill(
                        label: wifi.word,
                        color: vitals.wifiSignal == nil ? palette.secondary : (wifi.level <= 1 ? palette.amber : palette.mint),
                        dot: vitals.wifiSignal != nil)
                    Text(vitals.wifiName ?? "Network & Storage")
                        .font(.system(size: 21, weight: .bold, design: .rounded))
                        .foregroundStyle(palette.primary)
                    Text(
                        vitals.wifiSpeed.map { "Router link speed: \(whole($0)) Mbit/s" }
                            ?? (vitals.wifiSignal == nil ? "No active Wi-Fi interface reported" : "Link speed not reported")
                    )
                    .font(.system(size: 11.5, weight: .medium))
                    .foregroundStyle(palette.secondary)
                }
                Spacer()
                VStack(alignment: .trailing, spacing: 6) {
                    SignalBars(level: wifi.level, ink: Ink.of(scheme))
                    Text(vitals.wifiSignal.map { "\($0) dBm" } ?? "n/a")
                        .font(.system(size: 14, weight: .bold, design: .monospaced))
                        .monospacedDigit()
                        .foregroundStyle(palette.primary)
                }
            }

            HStack(spacing: 10) {
                metricTile(
                    symbol: "arrow.down.circle.fill",
                    tint: palette.royalStart,
                    label: "Download",
                    value: vitals.download == nil ? "n/a" : size(vitals.download),
                    unit: "Live per second",
                    suffix: vitals.download == nil ? nil : "/s",
                    palette: palette)
                metricTile(
                    symbol: "arrow.up.circle.fill",
                    tint: palette.periwinkle,
                    label: "Upload",
                    value: vitals.upload == nil ? "n/a" : size(vitals.upload),
                    unit: "Live per second",
                    suffix: vitals.upload == nil ? nil : "/s",
                    palette: palette)
                metricTile(
                    symbol: "arrow.down",
                    tint: palette.cobalt,
                    label: "Peak Down",
                    value: peakDown == nil ? "n/a" : size(peakDown),
                    unit: "Last 2 minutes",
                    suffix: peakDown == nil ? nil : "/s",
                    palette: palette)
                metricTile(
                    symbol: "arrow.up",
                    tint: palette.violet,
                    label: "Peak Up",
                    value: peakUp == nil ? "n/a" : size(peakUp),
                    unit: "Last 2 minutes",
                    suffix: peakUp == nil ? nil : "/s",
                    palette: palette)
            }

            // Full-Width Dual-Layered Indigo Spline Network Chart Card.
            VStack(alignment: .leading, spacing: 10) {
                HStack {
                    Text("Live Traffic Wave")
                        .font(.system(size: 13.5, weight: .bold))
                        .foregroundStyle(palette.primary)
                    Spacer()
                    HStack(spacing: 12) {
                        HStack(spacing: 4) {
                            Circle().fill(palette.royalStart).frame(width: 6.5, height: 6.5)
                            Text("Download")
                        }
                        HStack(spacing: 4) {
                            Circle().fill(palette.periwinkle).frame(width: 6.5, height: 6.5)
                            Text("Upload")
                        }
                    }
                    .font(.system(size: 10, weight: .semibold))
                    .foregroundStyle(palette.secondary)
                }

                if model.downHistory.count < 2 && model.upHistory.count < 2 {
                    Text("Waiting for network traffic readings")
                        .font(.system(size: 11.5))
                        .foregroundStyle(palette.secondary)
                        .frame(maxWidth: .infinity, minHeight: 152, alignment: .center)
                } else {
                    DualIndigoSplineChart(
                        downValues: model.downHistory,
                        upValues: model.upHistory,
                        palette: palette,
                        chartHeight: 152)
                }
            }
            .padding(14)
            .background(
                RoundedRectangle(cornerRadius: 18, style: .continuous)
                    .fill(palette.elevatedCard)
                    .shadow(color: palette.cardShadow, radius: 14, y: 4))

            // Paired White + Royal-Indigo Memory & Storage donut cards.
            memoryAndStoragePair(palette)
        }
    }

    /// Jobs & Guard deep-dive tab (Emergency Stop latch + full Voi's Jobs + Thermal & Power).
    private func guardJobsTab(_ palette: JarvisPalette) -> some View {
        let vitals = model.vitals
        let hot = heat(vitals.heat)
        let stopWords = model.stopping.words(at: Date())
        let isStopping = model.stopping.isOn || stopWords != nil

        return VStack(alignment: .leading, spacing: 16) {
            // Emergency Stop Guard Banner with direct tactile STOP button.
            ZStack {
                RoundedRectangle(cornerRadius: 18, style: .continuous)
                    .fill(
                        LinearGradient(
                            colors: isStopping
                                ? [Ink.hex(0x6E142D), Ink.hex(0xA81D3A)]
                                : [palette.heroTop, palette.heroBottom],
                            startPoint: .topLeading, endPoint: .bottomTrailing))
                BannerSheenShape()
                    .fill(Color.white.opacity(0.045))
                    .clipShape(RoundedRectangle(cornerRadius: 18, style: .continuous))

                HStack(spacing: 12) {
                    VStack(alignment: .leading, spacing: 5) {
                        HStack(spacing: 6) {
                            Circle()
                                .fill(isStopping ? Ink.hex(0xFF6B7D) : Ink.hex(0x34E8A5))
                                .frame(width: 6, height: 6)
                            Text(isStopping ? "LATCH ENGAGED" : "SAFETY GUARD")
                                .font(.system(size: 9, weight: .bold, design: .monospaced))
                                .tracking(1.1)
                                .foregroundStyle(.white.opacity(0.9))
                        }
                        .padding(.horizontal, 8).padding(.vertical, 3)
                        .background(Capsule().fill(Color.white.opacity(0.12)))

                        Text(isStopping ? "Emergency Stop Active" : "Voi Guard Ready")
                            .font(.system(size: 17.5, weight: .bold, design: .rounded))
                            .foregroundStyle(.white)
                        Text(stopWords ?? "One click writes STOP to Voi's database and blocks all new work.")
                            .font(.system(size: 11, weight: .medium))
                            .foregroundStyle(.white.opacity(0.80))
                            .lineLimit(2)
                    }
                    Spacer(minLength: 8)
                    Button { stop() } label: {
                        HStack(spacing: 6) {
                            Image(systemName: "octagon.fill")
                                .font(.system(size: 11))
                            Text(model.stopping.isOn ? "ENGAGED" : "STOP NOW")
                                .font(.system(size: 11, weight: .heavy, design: .monospaced))
                                .tracking(0.8)
                        }
                        .foregroundStyle(.white)
                        .padding(.horizontal, 14).padding(.vertical, 9)
                        .background(
                            Capsule().fill(
                                LinearGradient(
                                    colors: [Ink.hex(0xFF5666), Ink.hex(0xD92136)],
                                    startPoint: .top, endPoint: .bottom)))
                        .opacity(model.stopping.isOn ? 0.55 : 1.0)
                        .contentShape(Capsule())
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("Stop all of Voi's work")
                }
                .padding(.horizontal, 18).padding(.vertical, 14)
            }
            .frame(height: 102)

            // Full Voi's Jobs Card.
            VStack(alignment: .leading, spacing: 10) {
                HStack {
                    Text("Voi's Jobs")
                        .font(.system(size: 14, weight: .bold))
                        .foregroundStyle(palette.primary)
                    Spacer()
                    Text("\(model.jobs.count) TRACKED · UP \(duration(vitals.uptime))")
                        .font(.system(size: 9.5, weight: .semibold, design: .monospaced))
                        .foregroundStyle(palette.secondary)
                }

                if model.jobs.isEmpty {
                    Text("Idle — ask Voi to start something")
                        .font(.system(size: 12))
                        .foregroundStyle(palette.secondary)
                        .frame(maxWidth: .infinity, minHeight: 110, alignment: .center)
                } else {
                    VStack(spacing: 8) {
                        ForEach(Array(model.jobs.prefix(6).enumerated()), id: \.offset) { _, job in
                            let dotColor = job.status == "running"
                                ? palette.royalStart
                                : job.status == "completed" ? palette.mint : palette.secondary
                            HStack(spacing: 10) {
                                Circle().fill(dotColor).frame(width: 7, height: 7)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(job.title)
                                        .font(.system(size: 12.5, weight: .semibold))
                                        .foregroundStyle(palette.primary)
                                        .lineLimit(1)
                                    Text(job.cost.isEmpty ? job.status.capitalized : "\(job.status.capitalized) · \(job.cost)")
                                        .font(.system(size: 10.5, weight: .medium))
                                        .foregroundStyle(palette.secondary)
                                }
                                Spacer(minLength: 8)
                                Text(duration(model.now.timeIntervalSince(job.since)))
                                    .font(.system(size: 11, weight: .semibold, design: .monospaced))
                                    .monospacedDigit()
                                    .foregroundStyle(palette.secondary)
                                    .padding(.horizontal, 8).padding(.vertical, 3)
                                    .background(Capsule().fill(palette.tileSurface))
                            }
                            .padding(.horizontal, 10).padding(.vertical, 8)
                            .background(
                                RoundedRectangle(cornerRadius: 12, style: .continuous)
                                    .fill(palette.tileSurface))
                        }
                    }
                }
            }
            .padding(14)
            .background(
                RoundedRectangle(cornerRadius: 18, style: .continuous)
                    .fill(palette.elevatedCard)
                    .shadow(color: palette.cardShadow, radius: 14, y: 4))

            // System Thermal, Power & Uptime row.
            HStack(spacing: 10) {
                metricTile(
                    symbol: "thermometer.medium",
                    tint: palette.alarmColor(hot.alarm, calm: palette.violet),
                    label: "Thermal",
                    value: hot.word,
                    unit: "macOS thermal state",
                    unitColor: hot.alarm == .none ? nil : palette.alarmColor(hot.alarm, calm: palette.secondary),
                    palette: palette)

                if let battery = vitals.battery {
                    let bAlarm: Alarm = battery <= 0.1 ? .critical : battery <= 0.2 ? .warning : .none
                    metricTile(
                        symbol: vitals.charging ? "battery.100percent.bolt" : "battery.75percent",
                        tint: palette.alarmColor(bAlarm, calm: palette.mint),
                        label: "Battery",
                        value: percent(battery),
                        unit: vitals.charging ? "Charging" : battery <= 0.2 ? "Low power" : "On battery",
                        unitColor: bAlarm == .none ? nil : palette.alarmColor(bAlarm, calm: palette.secondary),
                        palette: palette)
                } else {
                    metricTile(
                        symbol: "bolt.circle.fill",
                        tint: palette.mint,
                        label: "Power",
                        value: "AC Power",
                        unit: "No internal battery",
                        palette: palette)
                }

                metricTile(
                    symbol: "clock.fill",
                    tint: palette.royalStart,
                    label: "Uptime",
                    value: duration(vitals.uptime),
                    unit: "Since boot",
                    palette: palette)
            }

            if isStopping {
                HStack(spacing: 8) {
                    Image(systemName: "terminal.fill")
                        .font(.system(size: 11))
                        .foregroundStyle(palette.crimson)
                    Text("To resume work after checking Voi, run: voi emergency-reset")
                        .font(.system(size: 10.5, weight: .semibold, design: .monospaced))
                        .foregroundStyle(palette.secondary)
                        .lineLimit(1)
                }
                .padding(.horizontal, 12).padding(.vertical, 8)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(
                    RoundedRectangle(cornerRadius: 12, style: .continuous)
                        .fill(palette.crimson.opacity(palette.isDark ? 0.14 : 0.08)))
            }
        }
    }

    /// Paired White (Memory) + Royal-Indigo (Storage) circular donut gauge cards.
    private func memoryAndStoragePair(_ palette: JarvisPalette) -> some View {
        let vitals = model.vitals
        let diskUsed = vitals.diskFree.flatMap { free in vitals.diskTotal.flatMap { $0 > 0 ? 1 - free / $0 : nil } }
        let memAlarm = alarm(vitals.memory)
        let diskAlarm = alarm(diskUsed)

        return HStack(spacing: 12) {
            HStack(spacing: 10) {
                VStack(alignment: .leading, spacing: 3) {
                    Text("Memory")
                        .font(.system(size: 13.5, weight: .bold))
                        .foregroundStyle(palette.primary)
                    Text(vitals.memoryUsed == nil ? "n/a" : "\(size(vitals.memoryUsed)) used")
                        .font(.system(size: 11, weight: .medium))
                        .foregroundStyle(palette.secondary)
                        .lineLimit(1)
                    Text(vitals.memory == nil ? "Waiting" : word(for: memAlarm))
                        .font(.system(size: 10, weight: .semibold))
                        .foregroundStyle(vitals.memory == nil ? palette.secondary : palette.alarmColor(memAlarm, calm: palette.mint))
                }
                Spacer(minLength: 4)
                Rectangle()
                    .fill(palette.hairline)
                    .frame(width: 1, height: 42)
                DonutGauge(
                    value: vitals.memory,
                    ringColor: palette.alarmColor(memAlarm, calm: palette.royalStart),
                    trackColor: palette.track,
                    textColor: palette.primary)
            }
            .padding(.horizontal, 14).padding(.vertical, 12)
            .frame(maxWidth: .infinity)
            .background(
                RoundedRectangle(cornerRadius: 18, style: .continuous)
                    .fill(palette.elevatedCard)
                    .shadow(color: palette.cardShadow, radius: 14, y: 4))
            .accessibilityElement(children: .ignore)
            .accessibilityLabel("Memory: \(percent(vitals.memory)), \(size(vitals.memoryUsed)) used")

            HStack(spacing: 10) {
                VStack(alignment: .leading, spacing: 3) {
                    Text("Storage")
                        .font(.system(size: 13.5, weight: .bold))
                        .foregroundStyle(.white)
                    Text(vitals.diskFree == nil ? "n/a" : "\(size(vitals.diskFree)) free")
                        .font(.system(size: 11, weight: .medium))
                        .foregroundStyle(.white.opacity(0.76))
                        .lineLimit(1)
                    Text(diskUsed == nil ? "Waiting" : word(for: diskAlarm))
                        .font(.system(size: 10, weight: .semibold))
                        .foregroundStyle(
                            diskAlarm == .critical ? Ink.hex(0xFF8FA3)
                                : diskAlarm == .warning ? Ink.hex(0xFDE047)
                                : Ink.hex(0xA7F3D0))
                }
                Spacer(minLength: 4)
                Rectangle()
                    .fill(Color.white.opacity(0.18))
                    .frame(width: 1, height: 42)
                DonutGauge(
                    value: diskUsed,
                    ringColor: diskAlarm == .critical ? Ink.hex(0xFF6B81) : Ink.hex(0xFFAB5E),
                    trackColor: Color.white.opacity(0.22),
                    textColor: .white)
            }
            .padding(.horizontal, 14).padding(.vertical, 12)
            .frame(maxWidth: .infinity)
            .background(
                RoundedRectangle(cornerRadius: 18, style: .continuous)
                    .fill(LinearGradient(colors: [palette.royalStart, palette.royalEnd], startPoint: .topLeading, endPoint: .bottomTrailing))
                    .shadow(color: palette.royalStart.opacity(palette.isDark ? 0.35 : 0.28), radius: 14, y: 5))
            .accessibilityElement(children: .ignore)
            .accessibilityLabel("Storage: \(percent(diskUsed)), \(size(vitals.diskFree)) free")
        }
    }

    /// Deep indigo hero status banner echoing Screenshot 2's top command card.
    private func heroBanner(_ palette: JarvisPalette, wifi: (level: Int, word: String)) -> some View {
        let stopWords = model.stopping.words(at: Date())
        let isStopping = model.stopping.isOn || stopWords != nil
        let badgeLabel = isStopping ? "Emergency Stop" : (model.voice?.label ?? "Standing by")
        let badgeColor: Color = isStopping
            ? Ink.hex(0xFF6B7D)
            : (model.voice == .listening ? Ink.hex(0x34E8A5)
                : model.voice == .speaking ? Ink.hex(0xA5B4FC)
                : model.voice == .error ? Ink.hex(0xFF6B7D)
                : Ink.hex(0xC7D2FE))

        let headline: String = if isStopping {
            model.stopping.written == false ? "Emergency Stop Could Not Save" : "Emergency Stop Engaged"
        } else {
            switch model.voice {
            case .listening: "Voi is listening"
            case .speaking: "Voi is speaking"
            case .thinking: "Voi is thinking"
            case .connecting: "Connecting to Voi"
            case .muted: "Microphone is muted"
            case .error: "Voi reported a problem"
            case nil: "Voi is standing by"
            }
        }

        let subtitle: String = if let stopWords {
            stopWords
        } else if model.vitals.cores.isEmpty {
            "Live macOS vitals and voice telemetry ready"
        } else {
            "Up \(duration(model.vitals.uptime)) · \(wifi.word) Wi-Fi · \(model.jobs.count) active job\(model.jobs.count == 1 ? "" : "s")"
        }

        let bgStart = isStopping ? Ink.hex(0x6E142D) : palette.heroTop
        let bgEnd = isStopping ? Ink.hex(0xA81D3A) : palette.heroBottom

        return ZStack {
            RoundedRectangle(cornerRadius: 18, style: .continuous)
                .fill(LinearGradient(colors: [bgStart, bgEnd], startPoint: .topLeading, endPoint: .bottomTrailing))

            // Subtle diagonal sheen plane across the banner.
            BannerSheenShape()
                .fill(Color.white.opacity(0.045))
                .clipShape(RoundedRectangle(cornerRadius: 18, style: .continuous))

            HStack(spacing: 12) {
                VStack(alignment: .leading, spacing: 5) {
                    HStack(spacing: 6) {
                        Circle().fill(badgeColor).frame(width: 6, height: 6)
                            .shadow(color: badgeColor.opacity(0.75), radius: 3)
                        Text(badgeLabel.uppercased())
                            .font(.system(size: 9, weight: .bold, design: .monospaced))
                            .tracking(1.1)
                            .foregroundStyle(badgeColor)
                    }
                    .padding(.horizontal, 8).padding(.vertical, 3)
                    .background(Capsule().fill(Color.white.opacity(0.11)))

                    Text(headline)
                        .font(.system(size: 16.5, weight: .bold, design: .rounded))
                        .foregroundStyle(.white)
                        .lineLimit(1)

                    Text(subtitle)
                        .font(.system(size: 11, weight: .medium))
                        .foregroundStyle(Color.white.opacity(0.78))
                        .lineLimit(2)
                }

                Spacer(minLength: 8)

                // Crisp vector JARVIS orbital telemetry artwork on the right of the banner.
                ZStack {
                    Circle()
                        .stroke(Color.white.opacity(0.10), lineWidth: 1)
                        .frame(width: 66, height: 66)
                    Circle()
                        .stroke(
                            LinearGradient(colors: [badgeColor.opacity(0.75), Color.white.opacity(0.10)], startPoint: .topLeading, endPoint: .bottomTrailing),
                            style: StrokeStyle(lineWidth: 2, dash: [14, 6]))
                        .frame(width: 48, height: 48)
                    Circle()
                        .fill(
                            RadialGradient(
                                colors: [badgeColor.opacity(0.36), Color.clear],
                                center: .center, startRadius: 2, endRadius: 24))
                        .frame(width: 44, height: 44)
                    HStack(spacing: 3) {
                        Capsule().fill(.white.opacity(0.70)).frame(width: 2.8, height: 10)
                        Capsule().fill(.white.opacity(0.95)).frame(width: 3.0, height: 20)
                        Capsule().fill(badgeColor).frame(width: 3.0, height: 14)
                        Capsule().fill(.white.opacity(0.95)).frame(width: 3.0, height: 22)
                        Capsule().fill(.white.opacity(0.70)).frame(width: 2.8, height: 10)
                    }
                }
                .accessibilityHidden(true)
            }
            .padding(.horizontal, 18)
            .padding(.vertical, 13)
        }
        .frame(height: 92)
    }

    /// Four borderless metric tiles below the CPU gauge (GPU, Wi-Fi, Top App, Battery/Uptime).
    private func metricTiles(_ palette: JarvisPalette, wifi: (level: Int, word: String)) -> some View {
        let vitals = model.vitals
        let gpuAlarm = alarm(vitals.gpu)
        let wifiSpeedText = vitals.wifiSpeed.map { " · \(whole($0))M" } ?? ""

        return HStack(spacing: 10) {
            metricTile(
                symbol: "cube.fill",
                tint: palette.alarmColor(gpuAlarm, calm: palette.cobalt),
                label: "GPU",
                value: percent(vitals.gpu),
                unit: vitals.gpu == nil ? "Not reported" : word(for: gpuAlarm),
                palette: palette)

            metricTile(
                symbol: "wifi",
                tint: wifi.level <= 1 ? palette.amber : palette.mint,
                label: vitals.wifiName ?? "Wi-Fi",
                value: vitals.wifiSignal.map { "\($0)" } ?? "n/a",
                unit: vitals.wifiSignal == nil ? "No Wi-Fi" : "\(wifi.word)\(wifiSpeedText)",
                unitColor: (vitals.wifiSignal != nil && wifi.level <= 1) ? palette.amber : nil,
                suffix: vitals.wifiSignal == nil ? nil : "dBm",
                palette: palette)

            metricTile(
                symbol: "bolt.fill",
                tint: palette.violet,
                label: "Top App",
                value: vitals.busiest.first.map { percent($0.share) } ?? "0%",
                unit: vitals.busiest.first?.name ?? "Nothing busy",
                palette: palette)

            if let battery = vitals.battery {
                let bAlarm: Alarm = battery <= 0.1 ? .critical : battery <= 0.2 ? .warning : .none
                metricTile(
                    symbol: vitals.charging ? "battery.100percent.bolt" : "battery.75percent",
                    tint: palette.alarmColor(bAlarm, calm: palette.mint),
                    label: "Battery",
                    value: percent(battery),
                    unit: vitals.charging ? "Charging" : battery <= 0.2 ? "Low power" : "On battery",
                    unitColor: bAlarm == .none ? nil : palette.alarmColor(bAlarm, calm: palette.secondary),
                    palette: palette)
            } else {
                metricTile(
                    symbol: "clock.fill",
                    tint: palette.royalStart,
                    label: "Uptime",
                    value: duration(vitals.uptime),
                    unit: "Since boot",
                    palette: palette)
            }
        }
    }

    private func metricTile(
        symbol: String,
        tint: Color,
        label: String,
        value: String,
        unit: String,
        unitColor: Color? = nil,
        suffix: String? = nil,
        palette: JarvisPalette
    ) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 5) {
                Image(systemName: symbol)
                    .font(.system(size: 10, weight: .bold))
                    .foregroundStyle(tint)
                Text(label)
                    .font(.system(size: 11, weight: .semibold))
                    .foregroundStyle(palette.secondary)
                    .lineLimit(1)
            }
            HStack(alignment: .firstTextBaseline, spacing: 2) {
                Text(value)
                    .font(.system(size: 17.5, weight: .bold, design: .rounded))
                    .monospacedDigit()
                    .foregroundStyle(palette.primary)
                    .lineLimit(1)
                    .minimumScaleFactor(0.8)
                if let suffix {
                    Text(suffix)
                        .font(.system(size: 9.5, weight: .semibold))
                        .foregroundStyle(palette.secondary)
                }
            }
            Text(unit)
                .font(.system(size: 10, weight: unitColor == nil ? .medium : .semibold))
                .foregroundStyle(unitColor ?? palette.secondary)
                .lineLimit(1)
        }
        .padding(.horizontal, 12).padding(.vertical, 10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(
            RoundedRectangle(cornerRadius: 14, style: .continuous)
                .fill(palette.tileSurface))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(label): \(value) \(suffix ?? ""), \(unit)")
    }

    /// Quiet compact strip of the busiest apps so heavy processes remain visible at a glance.
    private func busiestStrip(_ palette: JarvisPalette, maxRows: Int = 3) -> some View {
        VStack(alignment: .leading, spacing: 5) {
            HStack {
                Text("Busiest Apps")
                    .font(.system(size: 11.5, weight: .bold))
                    .foregroundStyle(palette.primary)
                Spacer()
                if !model.vitals.busiest.isEmpty {
                    Text("CPU SHARE")
                        .font(.system(size: 9, weight: .semibold, design: .monospaced))
                        .tracking(0.8)
                        .foregroundStyle(palette.secondary)
                }
            }
            if model.vitals.busiest.isEmpty {
                Text("Nothing much running")
                    .font(.system(size: 11))
                    .foregroundStyle(palette.secondary)
            } else {
                ForEach(model.vitals.busiest.prefix(maxRows), id: \.name) { app in
                    let share = app.share.isFinite ? min(max(app.share, 0), 1) : 0
                    HStack(spacing: 8) {
                        Text(app.name)
                            .font(.system(size: 11.5, weight: .medium))
                            .foregroundStyle(palette.primary)
                            .lineLimit(1)
                        Spacer(minLength: 8)
                        ZStack(alignment: .leading) {
                            Capsule().fill(palette.track)
                            Capsule()
                                .fill(LinearGradient(colors: [palette.royalStart, palette.periwinkle], startPoint: .leading, endPoint: .trailing))
                                .frame(width: max(4, 58 * share))
                        }
                        .frame(width: 58, height: 4.5)
                        Text(percent(app.share))
                            .font(.system(size: 11, weight: .semibold, design: .monospaced))
                            .monospacedDigit()
                            .foregroundStyle(palette.secondary)
                            .frame(width: 38, alignment: .trailing)
                    }
                }
            }
        }
        .padding(.horizontal, 12).padding(.vertical, 9)
        .background(
            RoundedRectangle(cornerRadius: 14, style: .continuous)
                .fill(palette.tileSurface))
    }

    // MARK: - Soft Ice-Lavender Right Rail

    private func rightRail(_ palette: JarvisPalette, ink: Ink) -> some View {
        let vitals = model.vitals
        let hearing = model.microphone
        let hot = heat(vitals.heat)
        let stopOn = model.stopping.isOn

        return VStack(spacing: 0) {
            // Top utility bar sitting in the pure-white/obsidian header above the right rail.
            HStack(spacing: 10) {
                HStack(spacing: 5) {
                    Circle()
                        .fill(stopOn ? palette.crimson : (model.voice == .listening ? palette.mint : palette.royalStart))
                        .frame(width: 6.5, height: 6.5)
                    Text(model.now, style: .time)
                        .font(.system(size: 12, weight: .semibold, design: .monospaced))
                        .monospacedDigit()
                        .foregroundStyle(palette.secondary)
                }
                Spacer()
                Button { mute() } label: {
                    Image(systemName: model.muted ? "mic.slash.fill" : "mic.fill")
                        .font(.system(size: 12, weight: .semibold))
                        .foregroundStyle(model.muted ? palette.crimson : palette.primary)
                        .frame(width: 30, height: 30)
                        .background(Circle().fill(model.muted ? palette.crimson.opacity(0.14) : palette.tileSurface))
                        .contentShape(Circle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel(model.muted ? "Unmute" : "Mute")

                Button(action: close) {
                    Image(systemName: "xmark")
                        .font(.system(size: 10.5, weight: .bold))
                        .foregroundStyle(palette.secondary)
                        .frame(width: 30, height: 30)
                        .background(Circle().fill(palette.tileSurface))
                        .contentShape(Circle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel("Close")
            }
            .padding(.horizontal, 18)
            .frame(height: 50)

            // Soft ice-lavender rounded right panel.
            VStack(alignment: .leading, spacing: 14) {
                Text("Voice & Guard")
                    .font(.system(size: 13.5, weight: .bold))
                    .foregroundStyle(palette.primary)

                // 2x2 color-coded Microphone / Conversation / Thermal / STOP tiles.
                VStack(spacing: 10) {
                    HStack(spacing: 10) {
                        // Microphone tile — isolates LevelModel inside MicRow.
                        Button { mute() } label: {
                            functionTile(
                                symbol: model.muted ? "mic.slash.fill" : "mic.fill",
                                title: "Microphone",
                                headerColors: model.muted
                                    ? [Ink.hex(0xFF5D6C), Ink.hex(0xDF2D42)]
                                    : [palette.tealStart, palette.tealEnd],
                                palette: palette
                            ) {
                                MicRow(
                                    name: hearing.name,
                                    fallbackLevel: hearing.level,
                                    muted: model.muted,
                                    ink: ink,
                                    meter: model.meter)
                            }
                        }
                        .buttonStyle(.plain)
                        .accessibilityLabel(model.muted ? "Unmute microphone" : "Mute microphone")

                        // Conversation tile (Cobalt Blue).
                        functionTile(
                            symbol: "waveform.and.mic",
                            title: "Conversation",
                            headerColors: [Ink.hex(0x6394FF), Ink.hex(0x4672EB)],
                            palette: palette
                        ) {
                            VStack(alignment: .leading, spacing: 5) {
                                HStack {
                                    Text(hearing.delay.map { String(format: "%.1fs", $0) } ?? "—")
                                        .font(.system(size: 11.5, weight: .bold, design: .monospaced))
                                        .monospacedDigit()
                                        .foregroundStyle(palette.primary)
                                    Spacer()
                                    togglePill(active: hearing.connected, color: palette.mint, palette: palette)
                                }
                                Text(hearing.note)
                                    .font(.system(size: 10, weight: .medium))
                                    .foregroundStyle(palette.secondary)
                                    .lineLimit(1)
                            }
                        }
                        .accessibilityElement(children: .ignore)
                        .accessibilityLabel("Conversation: \(hearing.note)")
                    }

                    HStack(spacing: 10) {
                        // Thermal tile (Violet -> Amber/Crimson on heat alarm).
                        let thermalHeader: [Color] = switch hot.alarm {
                        case .none: [Ink.hex(0xBD78FF), Ink.hex(0x954DF2)]
                        case .warning: [Ink.hex(0xFBBF24), Ink.hex(0xD97706)]
                        case .critical: [Ink.hex(0xFF5D6C), Ink.hex(0xDC2626)]
                        }
                        functionTile(
                            symbol: "thermometer.medium",
                            title: "Thermal",
                            headerColors: thermalHeader,
                            palette: palette
                        ) {
                            VStack(alignment: .leading, spacing: 5) {
                                HStack {
                                    Text(hot.word)
                                        .font(.system(size: 11.5, weight: .bold))
                                        .foregroundStyle(
                                            hot.alarm == .none ? palette.primary : palette.alarmColor(hot.alarm, calm: palette.primary))
                                    Spacer()
                                    togglePill(
                                        active: hot.alarm != .none,
                                        color: palette.alarmColor(hot.alarm, calm: palette.violet),
                                        palette: palette)
                                }
                                Text("macOS thermal")
                                    .font(.system(size: 10, weight: .medium))
                                    .foregroundStyle(palette.secondary)
                                    .lineLimit(1)
                            }
                        }
                        .accessibilityElement(children: .ignore)
                        .accessibilityLabel("Thermal: \(hot.word)")

                        // STOP tile (Coral-Red, clickable emergency stop).
                        Button { stop() } label: {
                            functionTile(
                                symbol: "octagon.fill",
                                title: "STOP",
                                headerColors: stopOn
                                    ? [Ink.hex(0xD94B57), Ink.hex(0xB82536)]
                                    : [Ink.hex(0xFF6068), Ink.hex(0xDE293C)],
                                palette: palette
                            ) {
                                VStack(alignment: .leading, spacing: 5) {
                                    HStack {
                                        Text(stopOn ? "Engaged" : "Halt Voi")
                                            .font(.system(size: 11.5, weight: .bold))
                                            .foregroundStyle(stopOn ? palette.crimson : palette.primary)
                                        Spacer()
                                        togglePill(active: stopOn, color: palette.crimson, palette: palette)
                                    }
                                    Text(stopOn ? "Latch active" : "Emergency stop")
                                        .font(.system(size: 10, weight: .medium))
                                        .foregroundStyle(palette.secondary)
                                        .lineLimit(1)
                                }
                            }
                        }
                        .buttonStyle(.plain)
                        .accessibilityLabel("Stop all of Voi's work")
                    }
                }

                // Dual-layered indigo spline network chart.
                VStack(alignment: .leading, spacing: 8) {
                    HStack {
                        Text("Network Traffic")
                            .font(.system(size: 13.5, weight: .bold))
                            .foregroundStyle(palette.primary)
                        Spacer()
                        Text("2 MIN")
                            .font(.system(size: 9, weight: .semibold, design: .monospaced))
                            .tracking(0.8)
                            .foregroundStyle(palette.secondary)
                    }

                    VStack(alignment: .leading, spacing: 8) {
                        if model.downHistory.count < 2 && model.upHistory.count < 2 {
                            Text("Waiting for network traffic")
                                .font(.system(size: 11.5))
                                .foregroundStyle(palette.secondary)
                                .frame(maxWidth: .infinity, minHeight: 92, alignment: .center)
                        } else {
                            DualIndigoSplineChart(
                                downValues: model.downHistory,
                                upValues: model.upHistory,
                                palette: palette)
                        }

                        // Throughput readout & slim dual-tone activity bar.
                        HStack(spacing: 8) {
                            HStack(spacing: 4) {
                                Circle().fill(palette.royalStart).frame(width: 6, height: 6)
                                Text("↓ " + (vitals.download == nil ? "n/a" : size(vitals.download) + "/s"))
                                    .font(.system(size: 11, weight: .bold, design: .monospaced))
                                    .monospacedDigit()
                                    .foregroundStyle(palette.primary)
                            }
                            Spacer(minLength: 4)
                            HStack(spacing: 4) {
                                Circle().fill(palette.periwinkle).frame(width: 6, height: 6)
                                Text("↑ " + (vitals.upload == nil ? "n/a" : size(vitals.upload) + "/s"))
                                    .font(.system(size: 10.5, weight: .semibold, design: .monospaced))
                                    .monospacedDigit()
                                    .foregroundStyle(palette.secondary)
                            }
                        }

                        // Slim throughput balance track echoing Screenshot 2's bottom chart bar.
                        let downVal = max(0, vitals.download ?? 0)
                        let upVal = max(0, vitals.upload ?? 0)
                        let totalNet = downVal + upVal
                        let ratio = totalNet > 0 ? min(max(downVal / totalNet, 0.12), 0.92) : 0
                        Canvas { context, area in
                            let bg = Path(roundedRect: CGRect(origin: .zero, size: area), cornerRadius: area.height / 2)
                            context.fill(bg, with: .color(palette.track))
                            if totalNet > 0 {
                                let fillW = max(8, area.width * ratio)
                                let fg = Path(roundedRect: CGRect(x: 0, y: 0, width: fillW, height: area.height), cornerRadius: area.height / 2)
                                context.fill(
                                    fg,
                                    with: .linearGradient(
                                        Gradient(colors: [palette.royalStart, palette.periwinkle]),
                                        startPoint: CGPoint(x: 0, y: 0),
                                        endPoint: CGPoint(x: fillW, y: 0)))
                            }
                        }
                        .frame(height: 4.5)
                        .accessibilityHidden(true)
                    }
                    .padding(12)
                    .background(
                        RoundedRectangle(cornerRadius: 16, style: .continuous)
                            .fill(palette.elevatedCard)
                            .shadow(color: palette.cardShadow, radius: 10, y: 3))
                }

                // Voi's Jobs section.
                VStack(alignment: .leading, spacing: 7) {
                    HStack {
                        Text("Voi's Jobs")
                            .font(.system(size: 13.5, weight: .bold))
                            .foregroundStyle(palette.primary)
                        Spacer()
                        Text("UP \(duration(vitals.uptime))")
                            .font(.system(size: 9.5, weight: .semibold, design: .monospaced))
                            .foregroundStyle(palette.secondary)
                    }

                    VStack(alignment: .leading, spacing: 7) {
                        if model.jobs.isEmpty {
                            Text("Idle — ask Voi to start something")
                                .font(.system(size: 11.5))
                                .foregroundStyle(palette.secondary)
                                .frame(maxWidth: .infinity, alignment: .leading)
                        } else {
                            ForEach(Array(model.jobs.prefix(3).enumerated()), id: \.offset) { _, job in
                                let dotColor = job.status == "running"
                                    ? palette.royalStart
                                    : job.status == "completed" ? palette.mint : palette.secondary
                                HStack(spacing: 7) {
                                    Circle().fill(dotColor).frame(width: 6.5, height: 6.5)
                                    Text(job.title)
                                        .font(.system(size: 11.5, weight: .semibold))
                                        .foregroundStyle(palette.primary)
                                        .lineLimit(1)
                                    Spacer(minLength: 4)
                                    Text("\(job.cost.isEmpty ? "" : job.cost + " · ")\(duration(model.now.timeIntervalSince(job.since)))")
                                        .font(.system(size: 10, weight: .medium, design: .monospaced))
                                        .monospacedDigit()
                                        .foregroundStyle(palette.secondary)
                                        .lineLimit(1)
                                        .layoutPriority(1)
                                }
                            }
                        }
                    }
                    .padding(.horizontal, 12).padding(.vertical, 10)
                    .background(
                        RoundedRectangle(cornerRadius: 14, style: .continuous)
                            .fill(palette.elevatedCard)
                            .shadow(color: palette.cardShadow, radius: 8, y: 2))
                }

                Spacer(minLength: 0)
            }
            .padding(.horizontal, 16)
            .padding(.top, 16)
            .padding(.bottom, 18)
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
            .background(
                UnevenRoundedRectangle(
                    topLeadingRadius: 22, bottomLeadingRadius: 0,
                    bottomTrailingRadius: 24, topTrailingRadius: 0,
                    style: .continuous)
                    .fill(palette.rightRail))
        }
    }

    /// Signature color-capped function tile from Screenshot 2's right rail.
    private func functionTile<Body: View>(
        symbol: String,
        title: String,
        headerColors: [Color],
        palette: JarvisPalette,
        @ViewBuilder body: () -> Body
    ) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 6) {
                Image(systemName: symbol)
                    .font(.system(size: 10.5, weight: .bold))
                    .foregroundStyle(.white)
                    .frame(width: 19, height: 19)
                    .background(Circle().fill(Color.white.opacity(0.22)))
                Text(title)
                    .font(.system(size: 10.5, weight: .bold))
                    .foregroundStyle(.white)
                    .lineLimit(1)
                Spacer(minLength: 0)
            }
            .padding(.horizontal, 7).padding(.vertical, 5)
            .background(
                RoundedRectangle(cornerRadius: 9, style: .continuous)
                    .fill(LinearGradient(colors: headerColors, startPoint: .topLeading, endPoint: .bottomTrailing)))

            body()
                .padding(.horizontal, 2)
        }
        .padding(7)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(
            RoundedRectangle(cornerRadius: 15, style: .continuous)
                .fill(palette.elevatedCard)
                .shadow(color: palette.cardShadow, radius: 10, y: 3))
    }

    /// Small capsule status switch echoing Screenshot 2's toggle pills.
    private func togglePill(active: Bool, color: Color, palette: JarvisPalette) -> some View {
        ZStack(alignment: active ? .trailing : .leading) {
            Capsule()
                .fill(active ? color.opacity(0.25) : palette.track)
                .frame(width: 24, height: 13)
            Circle()
                .fill(active ? color : palette.secondary.opacity(0.55))
                .frame(width: 9, height: 9)
                .padding(2)
        }
        .accessibilityHidden(true)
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
                stop: { [weak self] in self?.stop() },
                onTabChange: { [weak self] in
                    DispatchQueue.main.async { self?.fit() }
                }))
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
