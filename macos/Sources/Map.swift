// The live map: Voi in the middle, one branch for each job, and what each worker reports.
//
// Every job at once. Click one to see more of its steps. The jobs and their states are facts
// from Voi's database. The steps are what a worker says it does, and the map calls them
// "reported". Nothing here is guessed: no percentages and no steps that nobody reported.
//
// It only gets news while it is open. A hidden map costs nothing.

import AppKit
import SwiftUI

struct MapStep: Equatable {
    let kind, place: String
    let reported: Bool
    let at: Date

    /// In the present, because a step is reported when it begins, not when it has worked.
    var words: String {
        let verb =
            switch kind {
            case "read": "Read"
            case "search": "Search"
            case "edit": "Edit"
            case "write": "Write"
            case "run": "Run"
            case "copy": "Copy the folder"
            case "compare": "Compare the files"
            case "web": "Web"
            case "open": "Open"
            case "think": "Start"
            default: "Step"
            }
        return place.isEmpty ? verb : "\(verb) \(place)"
    }
}

struct MapJob: Equatable, Identifiable {
    let id, title, worker, status: String
    let since: Date
    let count: Int
    let steps: [MapStep]

    init(id: String, title: String, worker: String, status: String, since: Date, count: Int, steps: [MapStep]) {
        (self.id, self.title, self.worker, self.status) = (id, title, worker, status)
        (self.since, self.count, self.steps) = (since, count, steps)
    }

    init(_ message: [String: Any]) {
        self.init(
            id: message["id"] as? String ?? "", title: message["title"] as? String ?? "", worker: message["worker"] as? String ?? "",
            status: message["status"] as? String ?? "", since: Date(timeIntervalSince1970: message["since"] as? Double ?? 0),
            count: message["count"] as? Int ?? 0,
            steps: (message["steps"] as? [[String: Any]] ?? []).map {
                MapStep(
                    kind: $0["kind"] as? String ?? "", place: $0["place"] as? String ?? "", reported: $0["reported"] as? Bool ?? true,
                    at: Date(timeIntervalSince1970: $0["at"] as? Double ?? 0))
            })
    }

    /// A word, a sign and a colour. The word is enough for anybody who sees no colours.
    func look(_ ink: Ink) -> (word: String, sign: String, color: Color) {
        switch status {
        case "running": ("Working", "bolt.fill", ink.accent)
        case "queued": ("Waiting", "clock", ink.secondary)
        case "completed": ("Done", "checkmark.circle.fill", ink.mint)
        case "failed": ("Failed", "xmark.octagon.fill", ink.crimson)
        case "cancelling": ("Stopping", "stop.circle.fill", ink.amber)
        case "interrupted": ("Interrupted", "exclamationmark.triangle.fill", ink.amber)
        case "blocked": ("Needs you", "hand.raised.fill", ink.amber)
        default: (status.capitalized, "circle", ink.secondary)
        }
    }
}

@MainActor
final class MapModel: ObservableObject {
    @Published var jobs: [MapJob] = []
    @Published var chosen: String?
    @Published var now = Date()

    static let most = 6

    /// Where the cards go: left, right, left, right, so that the picture stays balanced.
    static func place(of index: Int, count: Int) -> CGPoint {
        let left = index % 2 == 0
        let row = index / 2
        let rows = left ? (count + 1) / 2 : count / 2
        let step = 560.0 / Double(rows)
        return CGPoint(x: left ? 176 : 784, y: step * (Double(row) + 0.5))
    }
}

struct MapView: View {
    @ObservedObject var model: MapModel
    var close: () -> Void = {}
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let ink = Ink.of(scheme)
        let shown = Array(model.jobs.prefix(MapModel.most))
        let working = model.jobs.filter { $0.status == "running" }.count
        WindowShell(width: 960, ink: ink, glow: working > 0 ? ink.accent : ink.steel) {
            VStack(spacing: 0) {
                HStack(spacing: 10) {
                    VoiMark(size: 26)
                    VStack(alignment: .leading, spacing: 1) {
                        Eyebrow(text: "Live Topology", ink: ink)
                        Text("Work Map").font(.system(size: 14.5, weight: .bold)).foregroundStyle(ink.primary)
                    }
                    StatusPill(label: headline, color: working > 0 ? ink.accent : ink.secondary, dot: working > 0)
                        .padding(.leading, 4)
                    Spacer()
                    HStack(spacing: 12) {
                        legendDot(filled: true, label: "Voi fact", ink: ink)
                        legendDot(filled: false, label: "Worker report", ink: ink)
                    }
                    .padding(.horizontal, 10).padding(.vertical, 5)
                    .background(Capsule().fill(ink.card))
                    .overlay(Capsule().strokeBorder(ink.line, lineWidth: 0.75))
                    Button(action: close) {
                        Image(systemName: "xmark").font(.system(size: 10.5, weight: .bold)).foregroundStyle(ink.secondary)
                            .frame(width: 28, height: 28)
                            .background(Circle().fill(ink.card))
                            .overlay(Circle().strokeBorder(ink.line, lineWidth: 1))
                            .contentShape(Circle())
                    }
                    .buttonStyle(.plain).accessibilityLabel("Close")
                }
                .padding(.horizontal, 18).frame(height: 58)
                Rectangle().fill(ink.line).frame(height: 1)
                ZStack {
                    Canvas { context, area in
                        // Architectural blueprint dot grid.
                        let gridColor = ink.secondary.opacity(ink.isDark ? 0.14 : 0.16)
                        var x: CGFloat = 24
                        while x < area.width {
                            var y: CGFloat = 24
                            while y < area.height {
                                context.fill(Path(ellipseIn: CGRect(x: x - 0.8, y: y - 0.8, width: 1.6, height: 1.6)), with: .color(gridColor))
                                y += 24
                            }
                            x += 24
                        }
                        // Concentric acoustic sonar rings around the hub.
                        let middle = CGPoint(x: 480, y: 280)
                        for radius in [86.0, 156.0, 236.0] {
                            let ring = Path(ellipseIn: CGRect(x: middle.x - radius, y: middle.y - radius, width: radius * 2, height: radius * 2))
                            context.stroke(ring, with: .color(ink.accent.opacity(ink.isDark ? 0.08 : 0.09)), style: StrokeStyle(lineWidth: 1, dash: [3, 6]))
                        }
                        // Luminous conduits to each job card.
                        for (index, job) in shown.enumerated() {
                            let end = MapModel.place(of: index, count: shown.count)
                            let dock = CGPoint(x: end.x + (end.x < middle.x ? 152 : -152), y: end.y)
                            var branch = Path()
                            branch.move(to: middle)
                            branch.addCurve(
                                to: dock,
                                control1: CGPoint(x: middle.x + (end.x - middle.x) * 0.38, y: middle.y),
                                control2: CGPoint(x: middle.x + (end.x - middle.x) * 0.24, y: end.y))
                            let active = job.status == "running" || job.status == "cancelling"
                            let look = job.look(ink)
                            let lineColor = active ? look.color : (job.status == "completed" ? ink.mint.opacity(0.45) : ink.secondary.opacity(0.42))
                            if active {
                                context.stroke(branch, with: .color(look.color.opacity(0.18)), style: StrokeStyle(lineWidth: 7, lineCap: .round))
                            }
                            context.stroke(
                                branch, with: .color(lineColor),
                                style: StrokeStyle(lineWidth: active ? 2.2 : 1.4, lineCap: .round, dash: job.status == "queued" ? [4, 5] : []))
                            context.fill(Path(ellipseIn: CGRect(x: dock.x - 4, y: dock.y - 4, width: 8, height: 8)), with: .color(lineColor))
                            context.fill(Path(ellipseIn: CGRect(x: dock.x - 1.6, y: dock.y - 1.6, width: 3.2, height: 3.2)), with: .color(ink.card))
                        }
                    }
                    center(ink, working: working).position(x: 480, y: 280)
                    ForEach(Array(shown.enumerated()), id: \.element.id) { index, job in
                        card(job, ink).frame(width: 304).position(MapModel.place(of: index, count: shown.count))
                            .onTapGesture { model.chosen = model.chosen == job.id ? nil : job.id }
                    }
                    if let job = model.jobs.first(where: { $0.id == model.chosen }) {
                        Rectangle().fill(Color.black.opacity(ink.isDark ? 0.45 : 0.20))
                            .onTapGesture { model.chosen = nil }
                        detail(job, ink)
                    }
                    if model.jobs.count > MapModel.most {
                        Text("+\(model.jobs.count - MapModel.most) MORE JOBS")
                            .font(.system(size: 10, weight: .semibold, design: .monospaced)).tracking(1)
                            .foregroundStyle(ink.secondary)
                            .padding(.horizontal, 12).padding(.vertical, 5)
                            .background(Capsule().fill(ink.card))
                            .overlay(Capsule().strokeBorder(ink.line, lineWidth: 1))
                            .position(x: 480, y: 534)
                    }
                }
                .frame(width: 960, height: 560)
            }
        }
    }

    private func legendDot(filled: Bool, label: String, ink: Ink) -> some View {
        HStack(spacing: 5) {
            Circle().strokeBorder(ink.accent, lineWidth: 1.5)
                .background(Circle().fill(filled ? ink.accent : Color.clear))
                .frame(width: 7, height: 7)
            Text(label).font(.system(size: 10.5, weight: .medium)).foregroundStyle(ink.secondary)
        }
    }

    private var headline: String {
        let working = model.jobs.filter { $0.status == "running" }.count
        return working == 0 ? "All quiet" : working == 1 ? "1 active" : "\(working) active"
    }

    private func center(_ ink: Ink, working: Int) -> some View {
        ZStack {
            Circle()
                .fill(RadialGradient(colors: [ink.accent.opacity(working > 0 ? 0.30 : 0.14), .clear], center: .center, startRadius: 20, endRadius: 82))
                .frame(width: 164, height: 164)
            Circle().fill(ink.card).frame(width: 108, height: 108)
                .overlay(Circle().strokeBorder(ink.line, lineWidth: 1))
            Circle()
                .fill(LinearGradient(colors: [Ink.hex(0xFF7D45), Ink.hex(0xD93B14)], startPoint: .topLeading, endPoint: .bottomTrailing))
                .frame(width: 86, height: 86)
                .overlay(Circle().strokeBorder(Color.white.opacity(0.32), lineWidth: 1))
                .shadow(color: ink.accent.opacity(0.35), radius: 14, y: 4)
            VStack(spacing: 4) {
                HStack(spacing: 4) {
                    Capsule().fill(.white.opacity(0.9)).frame(width: 4, height: 12)
                    Capsule().fill(.white).frame(width: 4.5, height: 22)
                    Capsule().fill(.white.opacity(0.9)).frame(width: 4, height: 12)
                }
                Text("VOI").font(.system(size: 11, weight: .heavy, design: .monospaced)).tracking(2).foregroundStyle(.white.opacity(0.95))
            }
        }
    }

    private func card(_ job: MapJob, _ ink: Ink) -> some View {
        let look = job.look(ink)
        let selected = model.chosen == job.id
        let shape = RoundedRectangle(cornerRadius: 14, style: .continuous)
        return VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 6) {
                HStack(spacing: 4) {
                    Image(systemName: look.sign).font(.system(size: 10, weight: .bold))
                    Text(look.word.uppercased()).font(.system(size: 9.5, weight: .bold, design: .monospaced)).tracking(0.8)
                }
                .foregroundStyle(look.color)
                .padding(.horizontal, 7).padding(.vertical, 2.5)
                .background(Capsule().fill(look.color.opacity(0.14)))
                Spacer()
                Text(duration(model.now.timeIntervalSince(job.since)))
                    .font(.system(size: 11, weight: .medium, design: .monospaced))
                    .monospacedDigit().foregroundStyle(ink.secondary)
            }
            Text(job.title).font(.system(size: 13.5, weight: .semibold)).foregroundStyle(ink.primary).lineLimit(1)
            HStack(spacing: 6) {
                Text(job.worker).font(.system(size: 10.5, weight: .medium)).foregroundStyle(ink.secondary)
                if job.count > 0 {
                    Text("·").foregroundStyle(ink.secondary.opacity(0.5))
                    Text("\(job.count) steps").font(.system(size: 10.5, design: .monospaced)).foregroundStyle(ink.secondary)
                }
            }
            if !job.steps.isEmpty {
                VStack(alignment: .leading, spacing: 4) {
                    ForEach(Array(job.steps.suffix(3).enumerated()), id: \.offset) { _, step in line(step, ink, color: look.color) }
                }
                .padding(.top, 2)
            }
        }
        .padding(.leading, 15).padding(.trailing, 12).padding(.vertical, 11)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(shape.fill(ink.card))
        .overlay(alignment: .leading) { Rectangle().fill(look.color).frame(width: 3.5) }
        .clipShape(shape)
        .overlay(shape.strokeBorder(selected ? ink.accent : ink.line, lineWidth: selected ? 1.8 : 1))
        .shadow(color: .black.opacity(ink.isDark ? 0.28 : 0.06), radius: 10, y: 4)
        .contentShape(Rectangle())
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isButton)
    }

    private func line(_ step: MapStep, _ ink: Ink, color: Color) -> some View {
        HStack(spacing: 7) {
            Circle().strokeBorder(color, lineWidth: 1.5)
                .background(Circle().fill(step.reported ? Color.clear : color))
                .frame(width: 7, height: 7)
            Text(step.words).font(.system(size: 11.5)).foregroundStyle(ink.primary.opacity(0.92)).lineLimit(1).truncationMode(.middle)
        }
    }

    private func detail(_ job: MapJob, _ ink: Ink) -> some View {
        let look = job.look(ink)
        let shape = RoundedRectangle(cornerRadius: 16, style: .continuous)
        return VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .top) {
                VStack(alignment: .leading, spacing: 4) {
                    StatusPill(label: look.word, color: look.color)
                    Text(job.title).font(.system(size: 16, weight: .bold)).foregroundStyle(ink.primary).lineLimit(2)
                    Text("\(job.worker) · filled dots are Voi's own facts")
                        .font(.system(size: 11)).foregroundStyle(ink.secondary)
                }
                Spacer()
                Button { model.chosen = nil } label: {
                    Image(systemName: "xmark").font(.system(size: 10, weight: .bold)).foregroundStyle(ink.secondary)
                        .frame(width: 24, height: 24).background(Circle().fill(ink.well)).contentShape(Circle())
                }
                .buttonStyle(.plain)
            }
            Rectangle().fill(ink.line).frame(height: 1)
            VStack(alignment: .leading, spacing: 6) {
                ForEach(Array(job.steps.suffix(16).enumerated()), id: \.offset) { _, step in
                    HStack {
                        line(step, ink, color: look.color)
                        Spacer(minLength: 8)
                        Text(duration(model.now.timeIntervalSince(step.at)) + " ago")
                            .font(.system(size: 10.5, design: .monospaced)).monospacedDigit()
                            .foregroundStyle(ink.secondary)
                    }
                }
                if job.steps.isEmpty { Text("No steps reported yet").font(.system(size: 12)).foregroundStyle(ink.secondary) }
            }
        }
        .padding(18).frame(width: 440, alignment: .leading)
        .background(shape.fill(ink.card))
        .overlay(shape.strokeBorder(look.color.opacity(0.55), lineWidth: 1.25))
        .clipShape(shape)
        .shadow(color: .black.opacity(0.35), radius: 24, y: 10)
        .position(x: 480, y: 280)
    }
}

@MainActor
final class WorkMap {
    let model = MapModel()
    /// Tells Python whether anybody is looking, so that a hidden map costs nothing.
    var onVisible: (Bool) -> Void = { _ in }
    private var panel: FloatingPanel!
    private var host: ClickableHost<MapView>!
    private var timer: Timer?
    private var placed = false

    init() {
        host = ClickableHost(rootView: MapView(model: model) { [weak self] in self?.show(false) })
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

    func take(_ jobs: [MapJob]) {
        model.jobs = jobs
        if !jobs.contains(where: { $0.id == model.chosen }) { model.chosen = nil }
    }

    func show(_ visible: Bool) {
        guard visible != isVisible else { return }
        timer?.invalidate()
        timer = nil
        onVisible(visible)
        guard visible else {
            panel.orderOut(nil)
            return
        }
        model.now = Date()
        // Only the clocks on active cards need it; terminal states (completed, failed,
        // interrupted) never change once finished.
        let active: Set<String> = ["running", "queued", "cancelling", "blocked"]
        timer = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in
            MainActor.assumeIsolated {
                guard let self, self.model.jobs.contains(where: { active.contains($0.status) }) else { return }
                self.model.now = Date()
            }
        }
        if !placed, let screen = (NSScreen.main ?? NSScreen.screens.first)?.visibleFrame {
            placed = true
            let size = host.fittingSize
            panel.setFrame(
                NSRect(x: screen.midX - size.width / 2, y: max(screen.minY, screen.midY - size.height / 2), width: size.width, height: size.height),
                display: true)
        }
        panel.orderFrontRegardless()
    }
}
