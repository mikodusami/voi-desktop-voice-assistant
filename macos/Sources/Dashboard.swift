// The big screen: what the computer and Voi are doing right now.
//
// It floats at the right edge, lets clicks through and never takes your keyboard. Open and
// close it from the menu bar icon, or by asking Voi.
//
// Colours: one blue means "how much". Yellow and red mean trouble, and always come with a
// word, because colour alone tells some people nothing.

import AppKit
import SwiftUI

enum Ink {
    private static func hex(_ value: Int) -> Color {
        Color(red: Double(value >> 16 & 255) / 255, green: Double(value >> 8 & 255) / 255, blue: Double(value & 255) / 255)
    }
    static let surface = hex(0x191919)
    static let primary = hex(0xEFEFEF)
    static let secondary = hex(0x9C9C9C)
    static let accent = hex(0x338CED)
    static let track = hex(0x0E3D7E)
    static let warning = hex(0xFBB315)
    static let critical = hex(0xDC3C3D)
}

struct Job: Equatable {
    let title: String
    let status: String
    let since: Date
}

@MainActor
final class DashboardModel: ObservableObject {
    @Published var vitals = Vitals()
    @Published var cpuHistory: [Double] = []
    @Published var downHistory: [Double] = []
    @Published var upHistory: [Double] = []
    @Published var jobs: [Job] = []
    @Published var voice: PillState?
    @Published var now = Date()

    func take(_ new: Vitals) {
        vitals = new
        now = Date()
        func add(_ value: Double?, to list: inout [Double]) {
            guard let value else { return }
            list = list.suffix(59) + [value]
        }
        add(new.cpu, to: &cpuHistory)
        add(new.download, to: &downHistory)
        add(new.upload, to: &upHistory)
    }
}

func percent(_ value: Double?) -> String {
    value.map { "\(Int(($0 * 100).rounded()))%" } ?? "n/a"
}

func size(_ bytes: Double?) -> String {
    guard let bytes else { return "n/a" }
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
    let total = max(0, Int(seconds))
    let (days, hours, minutes) = (total / 86_400, total / 3600 % 24, total / 60 % 60)
    if days > 0 { return "\(days)d \(hours)h" }
    if hours > 0 { return "\(hours)h \(minutes)m" }
    return minutes > 0 ? "\(minutes)m \(total % 60)s" : "\(total)s"
}

/// A word for trouble, or nil if all is well.
func trouble(_ share: Double?, high: Double = 0.85, critical: Double = 0.95) -> (word: String, color: Color)? {
    guard let share, share >= high else { return nil }
    return share >= critical ? ("Very high", Ink.critical) : ("High", Ink.warning)
}

struct Dial: View {
    let name: String
    let value: Double?

    var body: some View {
        let alarm = trouble(value)
        VStack(spacing: 6) {
            ZStack {
                Circle().trim(from: 0, to: 0.75).stroke(Ink.track, style: StrokeStyle(lineWidth: 6, lineCap: .round))
                    .rotationEffect(.degrees(135))
                if let value {
                    Circle().trim(from: 0, to: 0.75 * min(max(value, 0.005), 1))
                        .stroke(alarm?.color ?? Ink.accent, style: StrokeStyle(lineWidth: 6, lineCap: .round))
                        .rotationEffect(.degrees(135))
                }
                Text(percent(value)).font(.system(size: 17, weight: .semibold)).foregroundStyle(Ink.primary)
            }
            .frame(width: 78, height: 78)
            Text(name).font(.system(size: 11)).foregroundStyle(Ink.secondary)
            // Always takes up space, so that nothing jumps when there is trouble.
            Text(alarm?.word ?? " ").font(.system(size: 10, weight: .semibold)).foregroundStyle(Ink.primary)
        }
        .frame(maxWidth: .infinity)
    }
}

struct Spark: View {
    let values: [Double]
    /// Nil scales to the largest value.
    var ceiling: Double?

    var body: some View {
        Canvas { context, area in
            guard values.count > 1 else { return }
            let top = max(ceiling ?? values.max() ?? 1, 0.000_001)
            let step = (area.width - 4) / 59
            let start = area.width - 2 - step * CGFloat(values.count - 1)
            var line = Path()
            for (index, value) in values.enumerated() {
                let point = CGPoint(
                    x: start + step * CGFloat(index), y: area.height - 2 - (area.height - 4) * CGFloat(min(value / top, 1)))
                index == 0 ? line.move(to: point) : line.addLine(to: point)
            }
            context.stroke(line, with: .color(Ink.accent), style: StrokeStyle(lineWidth: 2, lineCap: .round, lineJoin: .round))
        }
        .accessibilityHidden(true)
    }
}

struct Section<Content: View>: View {
    let title: String
    @ViewBuilder let content: Content

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title).font(.system(size: 11, weight: .semibold)).foregroundStyle(Ink.secondary)
            content
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
        .background(RoundedRectangle(cornerRadius: 12).fill(Color.white.opacity(0.05)))
    }
}

struct Tile: View {
    let name: String
    let value: String
    var note = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(name).font(.system(size: 11)).foregroundStyle(Ink.secondary)
            Text(value).font(.system(size: 15, weight: .semibold)).foregroundStyle(Ink.primary)
            if !note.isEmpty { Text(note).font(.system(size: 10)).foregroundStyle(Ink.secondary) }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct SignalBars: View {
    let level: Int  // 0 to 4

    var body: some View {
        HStack(alignment: .bottom, spacing: 3) {
            ForEach(1...4, id: \.self) { bar in
                RoundedRectangle(cornerRadius: 1.5).fill(bar <= level ? Ink.accent : Ink.track)
                    .frame(width: 5, height: CGFloat(5 + bar * 4))
            }
        }
        .accessibilityHidden(true)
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

func heatWord(_ state: ProcessInfo.ThermalState) -> String {
    switch state {
    case .nominal: "Cool"
    case .fair: "Warm"
    case .serious: "Hot"
    case .critical: "Very hot"
    @unknown default: "n/a"
    }
}

struct DashboardView: View {
    @ObservedObject var model: DashboardModel

    var body: some View {
        let vitals = model.vitals
        let wifi = wifiQuality(vitals.wifiSignal)
        VStack(spacing: 8) {
            HStack {
                Text("Voi").font(.system(size: 16, weight: .bold)).foregroundStyle(Ink.primary)
                Text(model.voice?.label ?? "Standing by").font(.system(size: 12)).foregroundStyle(Ink.secondary)
                Spacer()
                Text(model.now, style: .time).font(.system(size: 13)).foregroundStyle(Ink.primary)
            }
            .padding(.horizontal, 4)

            Section(title: "Computer") {
                HStack(spacing: 0) {
                    Dial(name: "Processor", value: vitals.cpu)
                    Dial(name: "Memory", value: vitals.memory)
                    Dial(name: "Graphics", value: vitals.gpu)
                }
                Text("Each processor core").font(.system(size: 10)).foregroundStyle(Ink.secondary)
                HStack(alignment: .bottom, spacing: 2) {
                    ForEach(Array(vitals.cores.enumerated()), id: \.offset) { _, load in
                        ZStack(alignment: .bottom) {
                            RoundedRectangle(cornerRadius: 2).fill(Ink.track)
                            RoundedRectangle(cornerRadius: 2).fill(Ink.accent).frame(height: max(1, 26 * load))
                        }
                    }
                }
                .frame(height: 26)
                Text("Processor, last 2 minutes").font(.system(size: 10)).foregroundStyle(Ink.secondary)
                Spark(values: model.cpuHistory, ceiling: 1).frame(height: 30)
            }

            Section(title: "Network") {
                HStack(spacing: 10) {
                    SignalBars(level: wifi.level)
                    Text(wifi.word).font(.system(size: 15, weight: .semibold)).foregroundStyle(Ink.primary)
                    Spacer()
                    Text(vitals.wifiSignal.map { "\($0) dBm" } ?? "").font(.system(size: 12)).foregroundStyle(Ink.secondary)
                    Text(vitals.wifiSpeed.map { "\(Int($0)) Mbit/s link" } ?? "").font(.system(size: 12)).foregroundStyle(Ink.secondary)
                }
                HStack(spacing: 12) {
                    VStack(alignment: .leading) {
                        Tile(name: "Download", value: size(vitals.download) + (vitals.download == nil ? "" : "/s"))
                        Spark(values: model.downHistory).frame(height: 22)
                    }
                    VStack(alignment: .leading) {
                        Tile(name: "Upload", value: size(vitals.upload) + (vitals.upload == nil ? "" : "/s"))
                        Spark(values: model.upHistory).frame(height: 22)
                    }
                }
            }

            Section(title: "Health") {
                HStack(alignment: .top) {
                    Tile(
                        name: "Battery", value: vitals.battery == nil ? "None" : percent(vitals.battery),
                        note: vitals.charging ? "Charging" : "")
                    Tile(name: "Heat", value: heatWord(vitals.heat))
                    Tile(name: "Disk free", value: size(vitals.diskFree), note: vitals.diskTotal.map { "of \(size($0))" } ?? "")
                    Tile(name: "Up for", value: duration(vitals.uptime))
                }
            }

            Section(title: "Busiest of your apps (100% is one core)") {
                if vitals.busiest.isEmpty {
                    Text("Nothing much").font(.system(size: 12)).foregroundStyle(Ink.secondary)
                }
                ForEach(vitals.busiest, id: \.name) { app in
                    HStack {
                        Text(app.name).lineLimit(1).foregroundStyle(Ink.primary)
                        Spacer()
                        Text(percent(app.share)).monospacedDigit().foregroundStyle(Ink.secondary)
                    }
                    .font(.system(size: 12))
                }
            }

            Section(title: "Voi's jobs") {
                if model.jobs.isEmpty {
                    Text("No jobs").font(.system(size: 12)).foregroundStyle(Ink.secondary)
                }
                ForEach(Array(model.jobs.enumerated()), id: \.offset) { _, job in
                    HStack {
                        Text(job.title).lineLimit(1).foregroundStyle(Ink.primary)
                        Spacer()
                        Text("\(job.status), \(duration(model.now.timeIntervalSince(job.since)))").foregroundStyle(Ink.secondary)
                    }
                    .font(.system(size: 12))
                }
            }
        }
        .padding(12)
        .frame(width: 340)
        .background(RoundedRectangle(cornerRadius: 18).fill(Ink.surface.opacity(0.96)))
        .overlay(RoundedRectangle(cornerRadius: 18).strokeBorder(Ink.accent.opacity(0.4)))
        .fixedSize(horizontal: false, vertical: true)
        .environment(\.colorScheme, .dark)
    }
}

@MainActor
final class Dashboard {
    let model = DashboardModel()
    private let panel: NSPanel
    private let host: NSHostingView<DashboardView>
    private let queue = DispatchQueue(label: "voi.vitals", qos: .utility)
    private var timer: DispatchSourceTimer?

    init() {
        host = NSHostingView(rootView: DashboardView(model: model))
        panel = FloatingPanel(content: host)
    }

    var isVisible: Bool { panel.isVisible }
    var hasKeyboard: Bool { panel.isKeyWindow }

    func show(_ visible: Bool) {
        guard visible != isVisible else { return }
        if !visible {
            timer?.cancel()
            timer = nil
            panel.orderOut(nil)
            return
        }
        model.cpuHistory = []
        model.downHistory = []
        model.upHistory = []
        let reader = VitalsReader()
        let timer = DispatchSource.makeTimerSource(queue: queue)
        timer.schedule(deadline: .now(), repeating: 2, leeway: .milliseconds(200))
        timer.setEventHandler { [weak self] in
            let vitals = reader.read()
            DispatchQueue.main.async {
                self?.model.take(vitals)
                self?.place()
            }
        }
        timer.resume()
        self.timer = timer
        place()
        panel.orderFrontRegardless()
    }

    private func place() {
        guard let screen = NSScreen.main?.visibleFrame else { return }
        let size = host.fittingSize
        let frame = NSRect(x: screen.maxX - size.width - 12, y: screen.maxY - size.height - 12, width: size.width, height: size.height)
        if panel.frame != frame { panel.setFrame(frame, display: true) }
    }
}
