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
        case "running": ("Working", "gearshape.fill", ink.accent)
        case "queued": ("Waiting", "clock", Ink.hex(0x8A919E))
        case "completed": ("Done", "checkmark.circle.fill", Ink.hex(0x1FA971))
        case "failed": ("Failed", "xmark.octagon.fill", Ink.hex(0xDC3C3D))
        case "cancelling": ("Stopping", "stop.circle", Ink.hex(0xFBB315))
        case "interrupted": ("Interrupted", "exclamationmark.triangle.fill", Ink.hex(0xFBB315))
        case "blocked": ("Needs you", "hand.raised.fill", Ink.hex(0xFBB315))
        default: (status.capitalized, "circle", Ink.hex(0x8A919E))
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
        return CGPoint(x: left ? 170 : 790, y: step * (Double(row) + 0.5))
    }
}

struct MapView: View {
    @ObservedObject var model: MapModel
    var close: () -> Void = {}
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let ink = Ink.of(scheme)
        let shown = Array(model.jobs.prefix(MapModel.most))
        VStack(spacing: 0) {
            HStack(spacing: 8) {
                Text("Work map").font(.system(size: 16, weight: .bold)).foregroundStyle(ink.primary)
                Text(headline).font(.system(size: 12, weight: .medium)).foregroundStyle(ink.accent)
                    .padding(.horizontal, 10).padding(.vertical, 4).background(Capsule().fill(ink.track))
                Spacer()
                Text("Open dots: reported by the worker").font(.system(size: 12)).foregroundStyle(ink.secondary)
                Button(action: close) {
                    Image(systemName: "xmark").font(.system(size: 11, weight: .bold)).foregroundStyle(ink.secondary)
                        .frame(width: 26, height: 26).background(Circle().fill(ink.line)).contentShape(Circle())
                }
                .buttonStyle(.plain).accessibilityLabel("Close")
            }
            .padding(.horizontal, 20).frame(height: 52)
            Rectangle().fill(ink.line).frame(height: 1)
            ZStack {
                Canvas { context, _ in
                    let middle = CGPoint(x: 480, y: 280)
                    for (index, job) in shown.enumerated() {
                        let end = MapModel.place(of: index, count: shown.count)
                        var branch = Path()
                        branch.move(to: middle)
                        branch.addCurve(
                            to: CGPoint(x: end.x + (end.x < middle.x ? 150 : -150), y: end.y),
                            control1: CGPoint(x: middle.x + (end.x - middle.x) * 0.35, y: middle.y),
                            control2: CGPoint(x: middle.x + (end.x - middle.x) * 0.25, y: end.y))
                        let active = job.status == "running" || job.status == "cancelling"
                        context.stroke(
                            branch, with: .color(active ? job.look(ink).color : ink.secondary.opacity(0.45)),
                            style: StrokeStyle(lineWidth: active ? 2.5 : 1.5, lineCap: .round, dash: job.status == "queued" ? [4, 5] : []))
                    }
                }
                center(ink).position(x: 480, y: 280)
                ForEach(Array(shown.enumerated()), id: \.element.id) { index, job in
                    card(job, ink).frame(width: 300).position(MapModel.place(of: index, count: shown.count))
                        .onTapGesture { model.chosen = model.chosen == job.id ? nil : job.id }
                }
                if let job = model.jobs.first(where: { $0.id == model.chosen }) { detail(job, ink) }
                if model.jobs.count > MapModel.most {
                    Text("and \(model.jobs.count - MapModel.most) more").font(.system(size: 12)).foregroundStyle(ink.secondary)
                        .position(x: 480, y: 540)
                }
            }
            .frame(width: 960, height: 560)
        }
        .frame(width: 960)
        .background(RoundedRectangle(cornerRadius: 16, style: .continuous).fill(ink.surface))
        .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous).strokeBorder(ink.line))
        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
    }

    private var headline: String {
        let working = model.jobs.filter { $0.status == "running" }.count
        return working == 0 ? "Nothing is running" : working == 1 ? "1 job working" : "\(working) jobs working"
    }

    private func center(_ ink: Ink) -> some View {
        Text("Voi").font(.system(size: 22, weight: .bold)).foregroundStyle(.white)
            .frame(width: 92, height: 92).background(Circle().fill(Ink.hex(0x0052FF)))
            .background(Circle().fill(ink.surface).frame(width: 104, height: 104))
    }

    private func card(_ job: MapJob, _ ink: Ink) -> some View {
        VStack(alignment: .leading, spacing: 5) {
            HStack(spacing: 6) {
                Image(systemName: job.look(ink).sign).font(.system(size: 12)).foregroundStyle(job.look(ink).color)
                Text(job.look(ink).word).font(.system(size: 12, weight: .semibold)).foregroundStyle(ink.primary)
                Spacer()
                Text(duration(model.now.timeIntervalSince(job.since))).font(.system(size: 12)).monospacedDigit().foregroundStyle(ink.secondary)
            }
            Text(job.title).font(.system(size: 14, weight: .semibold)).foregroundStyle(ink.primary).lineLimit(1)
            Text(job.count == 0 ? job.worker : "\(job.worker), \(job.count) steps").font(.system(size: 11)).foregroundStyle(ink.secondary)
            ForEach(Array(job.steps.suffix(3).enumerated()), id: \.offset) { _, step in line(step, ink) }
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 12, style: .continuous).fill(ink.surface))
        .overlay(
            RoundedRectangle(cornerRadius: 12, style: .continuous)
                .strokeBorder(model.chosen == job.id ? ink.accent : ink.line, lineWidth: model.chosen == job.id ? 2 : 1))
        .contentShape(Rectangle())
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isButton)
    }

    private func line(_ step: MapStep, _ ink: Ink) -> some View {
        HStack(spacing: 7) {
            // A full dot is Voi's own fact, an open one is the worker's word.
            Circle().strokeBorder(ink.accent, lineWidth: 1.5).background(Circle().fill(step.reported ? Color.clear : ink.accent))
                .frame(width: 8, height: 8)
            Text(step.words).font(.system(size: 12)).foregroundStyle(ink.primary).lineLimit(1).truncationMode(.middle)
        }
    }

    private func detail(_ job: MapJob, _ ink: Ink) -> some View {
        VStack(alignment: .leading, spacing: 7) {
            Text(job.title).font(.system(size: 16, weight: .semibold)).foregroundStyle(ink.primary).lineLimit(2)
            Text("\(job.worker), \(job.look(ink).word.lowercased()). Filled dots are Voi's own facts.")
                .font(.system(size: 11)).foregroundStyle(ink.secondary)
            ForEach(Array(job.steps.suffix(16).enumerated()), id: \.offset) { _, step in
                HStack {
                    line(step, ink)
                    Spacer()
                    Text(duration(model.now.timeIntervalSince(step.at)) + " ago").font(.system(size: 11)).monospacedDigit()
                        .foregroundStyle(ink.secondary)
                }
            }
            if job.steps.isEmpty { Text("No steps reported yet").font(.system(size: 12)).foregroundStyle(ink.secondary) }
        }
        .padding(18).frame(width: 420, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 14, style: .continuous).fill(ink.surface))
        .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous).strokeBorder(ink.accent))
        .shadow(color: .black.opacity(0.18), radius: 18, y: 6)
        .position(x: 480, y: 280)
        .onTapGesture { model.chosen = nil }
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
