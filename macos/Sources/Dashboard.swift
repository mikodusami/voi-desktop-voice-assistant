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
    let surface, primary, secondary, accent, track, line: Color

    // Both blues passed a contrast check against their own surface.
    static func of(_ scheme: ColorScheme) -> Ink {
        scheme == .dark
            ? Ink(surface: hex(0x141519), primary: hex(0xF5F6F8), secondary: hex(0x9AA1AD), accent: hex(0x578BFA), track: hex(0x26304A), line: hex(0x26282F))
            : Ink(surface: hex(0xFFFFFF), primary: hex(0x0A0B0D), secondary: hex(0x5B616E), accent: hex(0x0052FF), track: hex(0xDCE6FF), line: hex(0xE8EAEE))
    }

    static func hex(_ value: Int) -> Color {
        Color(red: Double(value >> 16 & 255) / 255, green: Double(value >> 8 & 255) / 255, blue: Double(value & 255) / 255)
    }

    static func color(of alarm: Alarm, or calm: Color) -> Color {
        switch alarm {
        case .none: calm
        case .warning: hex(0xFBB315)
        case .critical: hex(0xDC3C3D)
        }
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

/// A smooth line of the last 60 readings, newest at the right edge.
struct Trend: View {
    let values: [Double]
    let color: Color
    /// Nil scales to the largest value.
    var ceiling: Double?
    var filled = false

    var body: some View {
        Canvas { context, area in
            guard values.count > 1 else { return }
            let top = max(ceiling ?? values.max() ?? 1, 0.000_001)
            let step = (area.width - 4) / 59
            let start = area.width - 2 - step * CGFloat(values.count - 1)
            let points = values.enumerated().map { index, value in
                CGPoint(x: start + step * CGFloat(index), y: area.height - 2 - (area.height - 4) * CGFloat(min(max(value, 0) / top, 1)))
            }
            var line = Path()
            line.move(to: points[0])
            // Curves from middle to middle: smooth, and never above or below the readings.
            for (a, b) in zip(points, points.dropFirst()) {
                line.addQuadCurve(to: CGPoint(x: (a.x + b.x) / 2, y: (a.y + b.y) / 2), control: a)
            }
            line.addLine(to: points.last!)
            if filled {
                var shape = line
                shape.addLine(to: CGPoint(x: points.last!.x, y: area.height))
                shape.addLine(to: CGPoint(x: points[0].x, y: area.height))
                context.fill(shape, with: .color(color.opacity(0.1)))
            }
            context.stroke(line, with: .color(color), style: StrokeStyle(lineWidth: 2, lineCap: .round, lineJoin: .round))
        }
        .accessibilityHidden(true)
    }
}

struct Meter: View {
    let value: Double?
    let alarm: Alarm
    let ink: Ink

    private static let width: CGFloat = 76

    var body: some View {
        ZStack(alignment: .leading) {
            Capsule().fill(ink.track)
            if let value, value.isFinite {
                Capsule().fill(Ink.color(of: alarm, or: ink.accent))
                    .frame(width: max(6, Self.width * min(max(value, 0), 1)))
            }
        }
        .frame(width: Self.width, height: 6)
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
        Row(
            symbol: "mic", name: "Microphone", note: name.replacingOccurrences(of: " Microphone", with: ""),
            value: muted ? "Muted" : level == nil ? "" : "On", ink: ink
        ) { Meter(value: level.map { min($0 * 3, 1) }, alarm: .none, ink: ink) }
    }
}

/// Icon, name, something small to look at, and the value. Like a list of holdings.
struct Row<Middle: View>: View {
    let symbol: String
    let name: String
    let note: String
    let value: String
    let ink: Ink
    @ViewBuilder let middle: Middle

    var body: some View {
        HStack(spacing: 10) {
            Image(systemName: symbol).font(.system(size: 13, weight: .medium)).foregroundStyle(ink.accent)
                .frame(width: 30, height: 30).background(Circle().fill(ink.track))
            VStack(alignment: .leading, spacing: 1) {
                Text(name).font(.system(size: 13, weight: .semibold)).foregroundStyle(ink.primary)
                Text(note).font(.system(size: 11)).foregroundStyle(ink.secondary)
            }
            .lineLimit(1)
            Spacer(minLength: 6)
            middle
            Text(value).font(.system(size: 13, weight: .semibold)).monospacedDigit().foregroundStyle(ink.primary)
                .lineLimit(1).frame(width: 78, alignment: .trailing)
        }
        .frame(height: 41)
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
        VStack(spacing: 0) {
            header(ink)
            Rectangle().fill(ink.line).frame(height: 1)
            HStack(alignment: .top, spacing: 0) {
                left(ink).padding(20).frame(width: 400)
                Rectangle().fill(ink.line).frame(width: 1)
                right(ink).padding(.horizontal, 20).padding(.vertical, 12).frame(width: 379)
            }
            .fixedSize(horizontal: false, vertical: true)
        }
        .frame(width: 780)
        .background(RoundedRectangle(cornerRadius: 16, style: .continuous).fill(ink.surface))
        .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous).strokeBorder(ink.line))
        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
    }

    private func header(_ ink: Ink) -> some View {
        HStack(spacing: 8) {
            Text("Voi").font(.system(size: 16, weight: .bold)).foregroundStyle(ink.primary)
            Text(model.voice?.label ?? "Standing by").font(.system(size: 12, weight: .medium))
                .foregroundStyle(ink.accent).padding(.horizontal, 10).padding(.vertical, 4)
                .background(Capsule().fill(ink.track))
            Spacer()
            if let words = model.stopping.words(at: Date()) {
                Text(words).font(.system(size: 12, weight: .semibold)).foregroundStyle(Ink.hex(0xDC3C3D)).lineLimit(1)
            }
            Text(model.now, style: .time).font(.system(size: 13)).foregroundStyle(ink.secondary)
            Button { mute() } label: {
                Image(systemName: model.muted ? "mic.slash.fill" : "mic.fill").font(.system(size: 12, weight: .semibold))
                    .foregroundStyle(model.muted ? Ink.hex(0xDC3C3D) : ink.primary)
                    .frame(width: 34, height: 28).background(RoundedRectangle(cornerRadius: 8).fill(ink.line)).contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel(model.muted ? "Unmute" : "Mute")
            Button { stop() } label: {
                Text("STOP").font(.system(size: 13, weight: .bold)).foregroundStyle(.white)
                    .frame(width: 64, height: 28).background(RoundedRectangle(cornerRadius: 8).fill(Ink.hex(0xDC3C3D)))
                    .opacity(model.stopping.isOn ? 0.4 : 1).contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("Stop all of Voi's work")
            Button(action: close) {
                Image(systemName: "xmark").font(.system(size: 11, weight: .bold)).foregroundStyle(ink.secondary)
                    .frame(width: 26, height: 26).background(Circle().fill(ink.line)).contentShape(Circle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("Close")
        }
        .padding(.horizontal, 20)
        .frame(height: 52)
    }

    private func left(_ ink: Ink) -> some View {
        let vitals = model.vitals
        let state = alarm(vitals.cpu)
        return VStack(alignment: .leading, spacing: 6) {
            Text("Processor").font(.system(size: 13)).foregroundStyle(ink.secondary)
            HStack(alignment: .firstTextBaseline, spacing: 10) {
                Text(percent(vitals.cpu)).font(.system(size: 44, weight: .semibold)).monospacedDigit().foregroundStyle(ink.primary)
                Text(vitals.cpu == nil ? "" : word(for: state)).font(.system(size: 13, weight: .medium)).foregroundStyle(ink.secondary)
            }
            Trend(values: model.cpuHistory, color: Ink.color(of: state, or: ink.accent), ceiling: 1, filled: true).frame(height: 92)
            HStack {
                Text("Last 2 minutes, 0 to 100%")
                Spacer()
                Text("Now")
            }
            .font(.system(size: 11)).foregroundStyle(ink.secondary)

            Text("Each core").font(.system(size: 11)).foregroundStyle(ink.secondary).padding(.top, 8)
            HStack(spacing: 4) {
                ForEach(Array(vitals.cores.enumerated()), id: \.offset) { _, load in
                    ZStack(alignment: .bottom) {
                        Rectangle().fill(ink.track)
                        Rectangle().fill(ink.accent).frame(height: 24 * load)
                    }
                    .clipShape(RoundedRectangle(cornerRadius: 3))
                }
            }
            .frame(height: 24)

            Text("Busiest of your apps").font(.system(size: 13, weight: .semibold)).foregroundStyle(ink.primary).padding(.top, 12)
            if vitals.busiest.isEmpty {
                Text("Nothing much").font(.system(size: 12)).foregroundStyle(ink.secondary)
            }
            ForEach(vitals.busiest, id: \.name) { app in
                HStack {
                    Text(app.name).lineLimit(1).foregroundStyle(ink.primary)
                    Spacer()
                    Text("\(percent(app.share)) of a core").monospacedDigit().foregroundStyle(ink.secondary)
                }
                .font(.system(size: 12))
            }
            Spacer(minLength: 0)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func right(_ ink: Ink) -> some View {
        let vitals = model.vitals
        let wifi = wifiQuality(vitals.wifiSignal)
        let hot = heat(vitals.heat)
        let diskUsed = vitals.diskFree.flatMap { free in vitals.diskTotal.flatMap { $0 > 0 ? 1 - free / $0 : nil } }
        let speed = vitals.wifiSpeed.map { ", \(whole($0)) Mbit/s link" } ?? ""
        let hearing = model.microphone
        return VStack(alignment: .leading, spacing: 0) {
            MicRow(name: hearing.name, fallbackLevel: hearing.level, muted: model.muted, ink: ink, meter: model.meter)
            Row(
                symbol: "bubble.left.and.bubble.right", name: "Conversation",
                note: hearing.note + (hearing.delay == nil ? "" : ", time to answer"),
                value: hearing.delay.map { String(format: "%.1f s", $0) } ?? "", ink: ink
            ) { EmptyView() }
            Row(
                symbol: "memorychip", name: "Memory",
                note: alarm(vitals.memory) == .none ? "\(size(vitals.memoryUsed)) used" : word(for: alarm(vitals.memory)),
                value: percent(vitals.memory), ink: ink
            ) { Meter(value: vitals.memory, alarm: alarm(vitals.memory), ink: ink) }
            Row(
                symbol: "cube", name: "Graphics", note: vitals.gpu == nil ? "Not reported" : word(for: alarm(vitals.gpu)),
                value: percent(vitals.gpu), ink: ink
            ) { Meter(value: vitals.gpu, alarm: alarm(vitals.gpu), ink: ink) }
            Row(
                symbol: "wifi", name: vitals.wifiName ?? "Wi-Fi", note: wifi.word + speed,
                value: vitals.wifiSignal.map { "\($0) dBm" } ?? "n/a", ink: ink
            ) { SignalBars(level: wifi.level, ink: ink) }
            Row(
                symbol: "arrow.down", name: "Download", note: "Last 2 minutes",
                value: vitals.download == nil ? "n/a" : size(vitals.download) + "/s", ink: ink
            ) { Trend(values: model.downHistory, color: ink.accent).frame(width: 76, height: 24) }
            Row(
                symbol: "arrow.up", name: "Upload", note: "Last 2 minutes",
                value: vitals.upload == nil ? "n/a" : size(vitals.upload) + "/s", ink: ink
            ) { Trend(values: model.upHistory, color: ink.accent).frame(width: 76, height: 24) }
            Row(
                symbol: "internaldrive", name: "Disk", note: "Used, \(size(vitals.diskFree)) free",
                value: percent(diskUsed), ink: ink
            ) { Meter(value: diskUsed, alarm: alarm(diskUsed), ink: ink) }
            Row(
                symbol: "thermometer.medium", name: "Heat level", note: "As reported by macOS, not degrees",
                value: hot.word, ink: ink
            ) { EmptyView() }
            if let battery = vitals.battery {
                Row(
                    symbol: "battery.75percent", name: "Battery",
                    note: vitals.charging ? "Charging" : battery <= 0.2 ? "Low" : "Not charging",
                    value: percent(battery), ink: ink
                ) { Meter(value: battery, alarm: battery <= 0.1 ? .critical : battery <= 0.2 ? .warning : .none, ink: ink) }
            }
            Text("Voi's jobs").font(.system(size: 13, weight: .semibold)).foregroundStyle(ink.primary)
                .padding(.top, 10).padding(.bottom, 4)
            if model.jobs.isEmpty {
                Text("No jobs").font(.system(size: 12)).foregroundStyle(ink.secondary)
            }
            ForEach(Array(model.jobs.prefix(3).enumerated()), id: \.offset) { _, job in
                HStack {
                    Text(job.title).lineLimit(1).foregroundStyle(ink.primary)
                    Spacer()
                    Text("\(job.cost.isEmpty ? "" : job.cost + ", ")\(job.status), \(duration(model.now.timeIntervalSince(job.since)))")
                        .lineLimit(1).layoutPriority(1).foregroundStyle(ink.secondary)
                }
                .font(.system(size: 12)).padding(.vertical, 2)
            }
            Spacer(minLength: 0)
            Text("Mac on for \(duration(vitals.uptime))").font(.system(size: 11)).foregroundStyle(ink.secondary).padding(.top, 8)
        }
    }
}

struct SignalBars: View {
    let level: Int  // 0 to 4
    let ink: Ink

    var body: some View {
        HStack(alignment: .bottom, spacing: 3) {
            ForEach(1...4, id: \.self) { bar in
                RoundedRectangle(cornerRadius: 1.5).fill(bar <= level ? ink.accent : ink.track)
                    .frame(width: 5, height: CGFloat(4 + bar * 4))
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
