// Voi's ears and face. Python is the brain.
//
//   Voi --socket PATH                 normal use, started by `voi start`
//   Voi --socket PATH --file AUDIO    hears a file instead of the microphone (tests), and
//                                     with --locked behaves as if the screen were locked
//   Voi --self-test                   checks the parts that need no hardware
//   Voi --context                     prints the front app's name, without title or document
//   Voi --menu-test                   clicks through the menu by program
//   Voi --pictures FOLDER             draws every pill state into PNG files
//   Voi --show FOLDER                 shows the real windows with made-up work, photographs them
//                                     (and nothing else on the screen) and ends
//   Voi --vitals                      prints one reading of the computer's vitals
//   Voi --engage-stop DATABASE        writes the emergency stop and ends (see Stop.swift)
//   Voi --document FILE               prints a document's text (see Document.swift)
//   Voi --focus-test                  shows the pill and checks that focus stays put

import AVFoundation
import AppKit
import SwiftUI

func value(after option: String) -> String? {
    let arguments = CommandLine.arguments
    guard let index = arguments.firstIndex(of: option), index + 1 < arguments.count else { return nil }
    return arguments[index + 1]
}

func fail(_ message: String) -> Never {
    FileHandle.standardError.write(Data((message + "\n").utf8))
    exit(1)
}

if let path = value(after: "--document") {
    printDocument(path)
}
if let database = value(after: "--engage-stop") {
    exit(engageLatch(at: database) ? 0 : 1)
}

MainActor.assumeIsolated {
    let app = NSApplication.shared
    app.setActivationPolicy(.accessory)  // No Dock icon, no menu, no stealing focus.

    if CommandLine.arguments.contains("--self-test") {
        selfTest()
    } else if CommandLine.arguments.contains("--context") {
        print(String(decoding: try! JSONSerialization.data(withJSONObject: context(of: .now, refusing: []).filter { $0.key != "title" && $0.key != "document" }), as: UTF8.self))
        exit(0)
    } else if CommandLine.arguments.contains("--menu-test") {
        menuTest()
    } else if let folder = value(after: "--pictures") {
        drawPictures(into: folder)
    } else if let folder = value(after: "--show") {
        photographWindows(into: folder)
    } else if CommandLine.arguments.contains("--vitals") {
        printVitals()
    } else if CommandLine.arguments.contains("--focus-test") {
        focusTest()
    } else if let path = value(after: "--socket") {
        serve(path)
    } else {
        fail("Start Voi from the terminal: voi start --foreground")
    }
    app.run()
}

@MainActor
func serve(_ path: String) {
    guard let wire = Wire(path: path) else { fail("Voi is not running.") }
    let pill = Pill()
    let dashboard = Dashboard()
    var listeners: [(Bool) -> Void] = []
    let window = ReviewWindow(send: wire.send) { visible in listeners.forEach { $0(visible) } }
    let map = WorkMap()
    map.onVisible = { wire.send(["type": "menu", "action": "map", "on": $0]) }
    let question = AskWindow(send: wire.send)
    let menu = MenuIcon(dashboard: dashboard, pill: pill, window: window, map: map, question: question) { action, on in
        wire.send(["type": "menu", "action": action, "on": on])
    }
    // The database lies next to the socket. Nobody sends its path over the line.
    let database = URL(fileURLWithPath: path).deletingLastPathComponent().appendingPathComponent("voi.sqlite3").path
    dashboard.press = { pressStop(database: database, done: $0) }
    dashboard.onMute = { wire.send(["type": "menu", "action": "mute", "on": !dashboard.model.muted]) }
    let file = value(after: "--file")
    let ears = Ears(
        send: wire.send, sendAudio: wire.send(audio:),
        onLevel: { level in
            DispatchQueue.main.async {
                pill.setLevel(CGFloat(level))
                dashboard.setLevel(Double(level))
            }
        },
        onAnswer: { answer, began, ended in
            DispatchQueue.main.async { window.hear(answer, began: began, ended: ended) }
        },
        onApproving: { on in DispatchQueue.main.async { window.model.hears = on } },
        makeSource: { name in
            if let file { return FileSource(path: file) }
            return Microphone(name: name)
        })

    listeners.append(ears.setReviewing)

    let center = DistributedNotificationCenter.default()
    for (name, on) in [("com.apple.screenIsLocked", true), ("com.apple.screenIsUnlocked", false)] {
        center.addObserver(forName: Notification.Name(name), object: nil, queue: .main) { _ in
            ears.setLocked(on)
            // Whoever talks to a locked Mac may not be its owner. This also ends
            // conversations through the other microphone, which is not ours.
            if on { wire.send(["type": "menu", "action": "talk", "on": false]) }
        }
    }
    NSWorkspace.shared.notificationCenter.addObserver(forName: NSWorkspace.didWakeNotification, object: nil, queue: .main) { _ in
        ears.refresh()
    }
    // Voi may also be started while the screen is already locked.
    let session = CGSessionCopyCurrentDictionary() as? [String: Any]
    let alreadyLocked = session?["CGSSessionScreenIsLocked"] as? Bool ?? false
    ears.setLocked(CommandLine.arguments.contains("--locked") || (file == nil && alreadyLocked))

    let calendar = CalendarDesk()
    let pages = PagesDesk()
    let microphone = MicrophoneQuestion(isFile: file != nil) {
        wire.send(["type": "problem", "text": "Allow Voi in System Settings > Privacy & Security > Microphone."])
        wire.send(["type": "menu", "action": "talk", "on": false])
    }

    func listen() {
        // One picture after the other, or their pieces would get mixed up.
        var lastPicture: Task<Void, Never>?
        wire.listen { message in
            switch message["type"] as? String {
            case "standby":
                let words = message["words"] as? [[String]]
                let device = message["device"] as? String ?? "default"
                let language = message["language"] as? String ?? "en_US"
                microphone.before("standby", needed: words != nil) { ears.setStandby(words: words, device: device, language: language) }
            case "capture":
                let on = message["on"] as? Bool ?? false
                let id = message["id"] as? Int ?? 0
                microphone.before("capture", needed: on) { ears.setCapture(on, id: id) }
            case "state":
                let state = (message["name"] as? String).flatMap(PillState.init)
                DispatchQueue.main.async {
                    pill.show(state)
                    dashboard.model.voice = state
                }
            case "panel":
                let visible = message["visible"] as? Bool ?? false
                DispatchQueue.main.async { dashboard.show(visible) }
            case "map":
                let jobs = (message["jobs"] as? [[String: Any]] ?? []).map(MapJob.init)
                DispatchQueue.main.async { map.take(jobs) }
            case "ask":
                let words = ["id", "title", "detail"].map { message[$0] as? String ?? "" }
                DispatchQueue.main.async { question.ask(words[0], title: words[1], detail: words[2]) }
            case "ask_end":
                let id = message["id"] as? String ?? ""
                DispatchQueue.main.async { question.end(id) }
            case "map_panel":
                let visible = message["visible"] as? Bool ?? false
                DispatchQueue.main.async { map.show(visible) }
            case "review":
                let review = Review(message)
                DispatchQueue.main.async { window.begin(review) }
            case "review_text":
                let text = message["text"] as? String ?? ""
                DispatchQueue.main.async { window.add(text) }
            case "review_end":
                let id = message["id"] as? String ?? ""
                DispatchQueue.main.async { window.finish(id) }
            case "jobs":
                let jobs = (message["jobs"] as? [[String: Any]] ?? []).prefix(5).map {
                    Job(
                        title: $0["title"] as? String ?? "", status: $0["status"] as? String ?? "",
                        since: Date(timeIntervalSince1970: $0["since"] as? Double ?? 0), cost: $0["cost"] as? String ?? "")
                }
                DispatchQueue.main.async { dashboard.model.jobs = jobs }
            case "status":
                let talking = message["talking"] as? Bool ?? false
                let muted = message["muted"] as? Bool ?? false
                let wake = message["wake"] as? Bool ?? false
                DispatchQueue.main.async {
                    menu.status = (talking, muted, wake)
                    dashboard.model.muted = muted
                    dashboard.model.microphone.talking = talking
                    if !talking || muted {
                        dashboard.setLevel(nil)
                        dashboard.model.microphone.level = nil
                    }
                }
            case "emergency":
                let engaged = message["engaged"] as? Bool ?? false
                let running = message["running"] as? Int ?? 0
                DispatchQueue.main.async { dashboard.model.stopping.take(engaged: engaged, running: running) }
            case "voice":
                let delay = message["delay"] as? Double
                let connected = message["connected"] as? Bool ?? false
                let name = message["microphone"] as? String ?? "Unknown"
                DispatchQueue.main.async {
                    dashboard.model.microphone.delay = delay
                    dashboard.model.microphone.connected = connected
                    dashboard.model.microphone.name = name == "default" ? Microphone.usualName : name
                }
            case "context":
                let id = message["id"] as? Int ?? 0
                let refused = message["refuse"] as? [String] ?? []
                DispatchQueue.main.async {
                    let app = FrontApp.now
                    // Reading a window can take a second, so not on the main thread.
                    DispatchQueue.global(qos: .userInitiated).async {
                        wire.send(["type": "answer", "id": id, "answer": context(of: app, refusing: refused)])
                    }
                }
            case "picture":
                let id = message["id"] as? Int ?? 0
                let refused = message["refuse"] as? [String] ?? []
                lastPicture = Task { [before = lastPicture] in
                    await before?.value
                    do {
                        let picture = try await frontPicture(refusing: refused)
                        wire.send(["type": "drawing", "id": id])
                        wire.send(picture: picture.data)
                        wire.send(["type": "answer", "id": id, "answer": ["app": picture.app, "size": picture.data.count]])
                    } catch {
                        let text = (error as? Problem)?.text ?? "The picture could not be taken."
                        wire.send(["type": "answer", "id": id, "answer": ["problem": text]])
                    }
                }
            case "calendar_busy", "calendar_add", "calendar_remove":
                calendar.handle(message) { answer in wire.send(answer) }
            case "pages_new", "pages_add", "pages_show", "pages_save":
                pages.handle(message) { answer in wire.send(answer) }
            case "layout":
                let id = message["id"] as? Int ?? 0
                DispatchQueue.main.async { wire.send(["type": "answer", "id": id, "answer": layout()]) }
            case "vitals":
                // Only when somebody asked Voi about the computer.
                DispatchQueue.global(qos: .utility).async { wire.send(["type": "vitals", "vitals": measure()]) }
            default:
                break  // "ping" only proves that Python is alive.
            }
        }
        wire.send(["type": "hello", "version": 1])
    }

    listen()
    withExtendedLifetime(menu) { NSApp.run() }
}

/// Asks macOS the first time the microphone is really needed. The panel alone never needs it.
///
/// Nobody waits for your answer, because the same thread reads Python's messages. Wishes are
/// kept meanwhile, the newest of each kind, and carried out after a yes. A wish that needs no
/// microphone, such as "stop", goes first and cancels an older one that does.
final class MicrophoneQuestion: @unchecked Sendable {
    private let isFile: Bool
    private let refused: () -> Void
    private let lock = NSLock()
    private var wishes: [String: () -> Void] = [:]
    private var asking = false

    init(isFile: Bool, refused: @escaping () -> Void) {
        self.isFile = isFile
        self.refused = refused
    }

    func before(_ kind: String, needed: Bool, _ wish: @escaping () -> Void) {
        let allowed = isFile || !needed || AVCaptureDevice.authorizationStatus(for: .audio) == .authorized
        lock.lock()
        wishes[kind] = allowed ? nil : wish
        let ask = !allowed && !asking
        if ask { asking = true }
        lock.unlock()
        if allowed { wish() }
        if ask { AVCaptureDevice.requestAccess(for: .audio) { self.answered($0) } }
    }

    private func answered(_ yes: Bool) {
        lock.lock()
        let waiting = wishes
        wishes = [:]
        asking = false
        lock.unlock()
        if yes {
            // In this order, as Python sends them: first "capture", then "standby".
            for kind in ["capture", "standby"] { waiting[kind]?() }
        } else if !waiting.isEmpty {
            refused()
        }
    }
}

/// The little icon in the menu bar: talking, muting, "Hey Voi", the panel and its looks.
///
/// It shows what Python last reported and sends wishes. Python decides and reports back, so
/// a tick in this menu is always a fact.
@MainActor
final class MenuIcon: NSObject, NSMenuDelegate {
    private let item = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
    private let talk = NSMenuItem(title: "", action: #selector(toggleTalk), keyEquivalent: "")
    private let mute = NSMenuItem(title: "", action: #selector(toggleMute), keyEquivalent: "")
    private let wake = NSMenuItem(title: "Listen for Wake Phrase", action: #selector(toggleWake), keyEquivalent: "")
    private let panel = NSMenuItem(title: "", action: #selector(togglePanel), keyEquivalent: "")
    private let work = NSMenuItem(title: "", action: #selector(toggleMap), keyEquivalent: "")
    private let browser = NSMenuItem(title: "Open Voi's Browser", action: #selector(openBrowser), keyEquivalent: "")
    private let stop = NSMenuItem(title: "STOP All Work", action: #selector(stopEverything), keyEquivalent: "")
    private let changes = NSMenuItem(title: "Review Changes", action: #selector(reviewChanges), keyEquivalent: "")
    private let place = NSMenuItem(title: "", action: #selector(chooseLocation), keyEquivalent: "")
    private let windowTitles = NSMenuItem(title: "", action: #selector(allowTitles), keyEquivalent: "")
    private let pictures = NSMenuItem(title: "", action: #selector(allowPictures), keyEquivalent: "")
    private let looks: [(title: String, key: String, name: NSAppearance.Name?)] = [
        ("Same as Mac", "auto", nil), ("Light", "light", .aqua), ("Dark", "dark", .darkAqua),
    ]
    private var lookItems: [NSMenuItem] = []
    private let dashboard: Dashboard
    private let pill: Pill
    private let window: ReviewWindow
    private let map: WorkMap
    private let question: AskWindow
    private var location: LocationPermission!
    private let wish: (String, Bool) -> Void
    var status = (talking: false, muted: false, wake: false) { didSet { refresh() } }

    init(dashboard: Dashboard, pill: Pill, window: ReviewWindow, map: WorkMap, question: AskWindow, wish: @escaping (String, Bool) -> Void) {
        self.question = question
        self.wish = wish
        self.map = map
        self.dashboard = dashboard
        self.pill = pill
        self.window = window
        super.init()
        location = LocationPermission { [weak self] in self?.refresh() }
        item.button?.image = NSImage(systemSymbolName: "waveform.circle", accessibilityDescription: "Voi")
        let menu = NSMenu()
        menu.delegate = self
        menu.autoenablesItems = false
        wake.subtitle = "The microphone stays on while waiting"
        for entry in [talk, mute, wake] { menu.addItem(entry) }
        menu.addItem(.separator())
        menu.addItem(panel)
        menu.addItem(work)
        menu.addItem(changes)
        menu.addItem(browser)
        menu.addItem(.separator())
        menu.addItem(stop)
        menu.addItem(.separator())
        lookItems = looks.enumerated().map { index, look in
            let entry = NSMenuItem(title: look.title, action: #selector(chooseLook), keyEquivalent: "")
            entry.tag = index
            return entry
        }
        let submenu = NSMenu()
        lookItems.forEach(submenu.addItem)
        let appearance = NSMenuItem(title: "Appearance", action: nil, keyEquivalent: "")
        appearance.submenu = submenu
        menu.addItem(appearance)
        for entry in [place, windowTitles, pictures] { menu.addItem(entry) }
        for entry in [talk, mute, wake, panel, work, changes, browser, stop, place, windowTitles, pictures] + lookItems { entry.target = self }
        item.menu = menu
        refresh()
    }

    var entries: [NSMenuItem] { item.menu?.items ?? [] }

    func menuWillOpen(_ menu: NSMenu) { refresh() }

    private func refresh() {
        talk.title = status.talking ? "End Talking" : "Start Talking"
        mute.title = status.muted ? "Unmute" : "Mute"
        mute.isEnabled = status.talking || status.wake
        wake.state = status.wake ? .on : .off
        stop.isEnabled = !dashboard.model.stopping.isOn
        stop.title = dashboard.model.stopping.isOn ? "STOP Is Active" : "STOP All Work"
        panel.title = dashboard.isVisible ? "Hide Computer Panel" : "Show Computer Panel"
        work.title = map.isVisible ? "Hide Work Map" : "Show Work Map"
        place.title = location.label
        windowTitles.title = AXIsProcessTrusted() ? "Window Titles: Allowed" : "Allow Window Titles (Accessibility)..."
        pictures.title = CGPreflightScreenCaptureAccess() ? "Window Pictures: Allowed" : "Allow Window Pictures (Screen Recording)..."
        let chosen = UserDefaults.standard.string(forKey: "appearance") ?? "auto"
        let look = looks.firstIndex { $0.key == chosen } ?? 0
        for entry in lookItems { entry.state = entry.tag == look ? .on : .off }
        dashboard.setAppearance(looks[look].name)
        pill.setAppearance(looks[look].name)
        window.setAppearance(looks[look].name)
        map.setAppearance(looks[look].name)
        question.setAppearance(looks[look].name)
    }

    @objc private func toggleTalk() { wish("talk", !status.talking) }
    @objc private func toggleMute() { wish("mute", !status.muted) }
    @objc private func toggleWake() { wish("wake", !status.wake) }
    @objc private func reviewChanges() { wish("review", true) }
    @objc private func openBrowser() { wish("browser", true) }
    @objc private func toggleMap() { map.show(!map.isVisible) }
    @objc private func stopEverything() { dashboard.stop() }
    @objc private func togglePanel() { dashboard.show(!dashboard.isVisible) }
    @objc private func chooseLocation() { location.choose() }
    @objc private func allowTitles() {
        // Shows macOS's own question. Saying yes happens in System Settings.
        AXIsProcessTrustedWithOptions(["AXTrustedCheckOptionPrompt": true] as CFDictionary)
    }
    @objc private func allowPictures() { CGRequestScreenCaptureAccess() }
    @objc private func chooseLook(_ sender: NSMenuItem) {
        UserDefaults.standard.set(looks[sender.tag].key, forKey: "appearance")
        refresh()
    }
}

/// Two readings a second apart, because speeds need two.
func measure() -> [String: Any] {
    let reader = VitalsReader()
    _ = reader.read()
    Thread.sleep(forTimeInterval: 1)
    let v = reader.read()
    var facts: [String: Any] = [
        "cores": v.cores, "memory_total": v.memoryTotal, "uptime": v.uptime, "heat": heat(v.heat).word,
        "busiest": v.busiest.map { ["name": $0.name, "share": $0.share] as [String: Any] },
    ]
    facts["cpu"] = v.cpu
    facts["memory_used"] = v.memoryUsed
    facts["gpu"] = v.gpu
    facts["wifi_dbm"] = v.wifiSignal
    facts["wifi_mbit"] = v.wifiSpeed
    facts["download"] = v.download
    facts["upload"] = v.upload
    facts["battery"] = v.battery
    facts["disk_free"] = v.diskFree
    facts["disk_total"] = v.diskTotal
    // A number that is none has no place in a message.
    return facts.filter { ($0.value as? Double)?.isFinite ?? true }
}

func printVitals() -> Never {
    print(String(decoding: try! JSONSerialization.data(withJSONObject: measure()), as: UTF8.self))
    exit(0)
}

/// Clicks through the menu without a mouse and compares it with what was reported.
@MainActor
func menuTest() -> Never {
    var wishes: [String] = []
    let menu = MenuIcon(dashboard: Dashboard(), pill: Pill(), window: ReviewWindow(send: { _ in }), map: WorkMap(), question: AskWindow(send: { _ in })) { wishes.append("\($0) \($1)") }
    let start = menu.titles
    check(start.contains("Start Talking") && start.contains("Mute"), "titles at rest")
    menu.click("Start Talking")
    menu.click("Start Talking")  // Nothing reported yet, so it is still the same wish.
    menu.status = (talking: true, muted: true, wake: true)
    check(menu.titles.contains("End Talking") && menu.titles.contains("Unmute"), "titles follow the report")
    for title in ["End Talking", "Unmute", "Listen for Wake Phrase", "Review Changes"] { menu.click(title) }
    check(
        wishes == ["talk true", "talk true", "talk false", "mute false", "wake false", "review true"],
        "wishes: \(wishes)")
    var pressed = 0
    menu.useStop { pressed += 1; $0(true) }
    menu.click("STOP All Work")
    check(pressed == 1 && menu.titles.contains("STOP All Work"), "one click on STOP")
    menu.menuWillOpen(NSMenu())
    check(menu.titles.contains("STOP Is Active") && pressed == 1, "STOP is shown as active")
    print("ok")
    exit(0)
}

extension MenuIcon {
    func useStop(_ press: @escaping (@escaping @Sendable (Bool) -> Void) -> Void) { dashboard.press = press }
    var titles: [String] { entries.map(\.title) }
    func click(_ title: String) {
        guard let entry = entries.first(where: { $0.title == title }), entry.isEnabled, let action = entry.action
        else { fail("FAILED: no entry \(title)") }
        NSApp.sendAction(action, to: entry.target, from: entry)
    }
}

func check(_ truth: Bool, _ what: String) {
    if !truth { fail("FAILED: \(what)") }
}

@MainActor
func selfTest() -> Never {
    let matcher = WakeMatcher([["hey"], ["voi", "voy", "boy"]])!
    func heard(_ text: String) -> Double? {
        let words = text.split(separator: " ").enumerated().map { HeardWord(text: String($1), end: Double($0)) }
        return matcher.find(in: words)?.end
    }
    check(heard("Hey Voi, what is running?") == 1, "plain phrase")
    check(heard("so I said HEY BOY. stop") == 4, "mishearing, capitals and punctuation")
    check(heard("hey there voi") == nil, "words in between")
    check(heard("voi hey") == nil, "wrong order")
    check(heard("they voice") == nil, "parts of words")
    check(heard("hey") == nil, "half a phrase")
    check(heard("") == nil, "silence")
    check(heard("hey - voi") == 2, "loose punctuation")
    check(isRefused("com.1password.mac", ["com.1password"]) && isRefused("COM.APPLE.PASSWORDS", ["com.apple.Passwords"]), "refused apps")
    check(!isRefused("com.apple.Safari", ["com.apple.Passwords"]), "ordinary apps")
    check(percent(nil) == "n/a" && size(nil) == "n/a", "unknown stays unknown")
    check(size(999) == "999 B" && size(2_400_000) == "2.4 MB" && size(994e9) == "994 GB", "sizes")
    check(duration(59) == "59s" && duration(3661) == "1h 1m" && duration(-5) == "0s", "durations")
    check(heat(.nominal).word == "Normal" && heat(.critical).alarm == .critical, "heat words")
    check(alarm(0.84) == .none && alarm(0.85) == .warning && alarm(0.95) == .critical && alarm(nil) == .none, "alarms")
    check(wifiQuality(nil).level == 0 && wifiQuality(-50).level == 4 && wifiQuality(-90).level == 1, "signal")
    // Each word takes half a second, and "..." is a pause of one second.
    func answer(_ text: String, after last: Double? = nil) -> Spoken? {
        var time = 10.0
        var words: [HeardWord] = []
        for word in text.split(separator: " ") {
            if word == "..." { time += 1 } else {
                words.append(HeardWord(text: String(word), end: time + 0.5, start: time))
                time += 0.5
            }
        }
        return Spoken.find(in: words, after: last)?.answer
    }
    check(answer("Apply it.") == .apply && answer("Undo that!") == .undo && answer("discard the changes") == .discard, "plain answers")
    check(answer("okay looks good ... apply it") == .apply, "an answer after a pause")
    check(answer("do not apply it") == nil && answer("should I apply it") == nil, "part of a sentence")
    check(answer("apply it later") == nil && answer("apply it ... no wait") == nil, "not the last words")
    check(answer("apply") == nil && answer("") == nil && answer("reapply it") == nil, "half an answer")
    check(answer("apply it", after: 9.5) == nil && answer("apply it", after: 9) == .apply, "earlier speech")
    let stretched = [HeardWord(text: "Apply", end: 3.36, start: 1.86), HeardWord(text: "it.", end: 3.9, start: 3.36)]
    check(Spoken.find(in: stretched, after: 1.26)?.answer == .apply, "silence counted as part of a word")
    check(Spoken.find(in: stretched, after: 2.2) == nil, "a pause that is too short")
    check(Spoken.find(in: [HeardWord(text: "apply", end: nil), HeardWord(text: "it", end: nil)], after: nil) == nil, "no times")
    check(Spoken.find(in: stretched, after: .nan) == nil, "a broken clock")
    let broken = [HeardWord(text: "apply", end: .nan, start: .nan), HeardWord(text: "it", end: .nan, start: .nan)]
    check(Spoken.find(in: broken, after: nil) == nil && Spoken.find(in: broken, after: 5) == nil, "broken times")
    let together = words(in: "apply it", from: 3, to: 4)
    check(together[0].start == 3 && together[0].end == nil && together[1].start == nil && together[1].end == 4, "a piece of two words")
    check(Spoken.find(in: together, after: 2)?.start == 3 && Spoken.find(in: together, after: 2.5) == nil, "its earliest moment counts")
    check(Spoken.find(in: words(in: "do not apply it", from: 3, to: 4), after: nil) == nil, "a piece with more in it")
    check(seconds(.invalid) == nil && seconds(.indefinite) == nil && seconds(.positiveInfinity) == nil && seconds(nil) == nil, "odd times")
    check(seconds(CMTime(value: 3, timescale: 2)) == 1.5, "an ordinary time")
    check(Spoken.apply.fits("waiting") && !Spoken.apply.fits("applied") && Spoken.undo.fits("applied") && !Spoken.undo.fits("waiting"), "answers that fit")
    check(whole(.nan) == 0 && whole(.infinity) == 0 && whole(1e300) == 1_000_000_000_000_000 && whole(-2.9) == -2, "whole numbers")
    check(percent(.nan) == "n/a" && size(.infinity) == "n/a" && duration(.nan) == "0s" && alarm(.nan) == .none, "numbers that are none")
    var last = LastSeconds(limit: 10)
    last.append(Data([1, 2, 3, 4]))
    check(last.from(0) == Data([1, 2, 3, 4]) && last.from(3) == Data([4]) && last.from(99).isEmpty, "a few seconds")
    last.append(Data([5, 6, 7, 8, 9, 10, 11, 12]))
    check(last.total == 12 && last.from(0) == Data(3...12) && last.from(10) == Data([11, 12]), "round and round")
    last.append(Data(13...40))
    check(last.total == 40 && last.from(0) == Data(31...40), "far too much at once")
    last.clear()
    check(last.total == 0 && last.from(0).isEmpty, "forgotten")
    check(pieces(of: Data(1...7).dropFirst(2), size: 2) == [Data([3, 4]), Data([5, 6]), Data([7])], "pieces")
    let job = MapJob(["id": "1", "title": "T", "status": "failed", "steps": [["kind": "read", "place": "a.py", "reported": false], ["kind": "evil"], 5]])
    check(job.steps.isEmpty && job.look(Ink.of(.light)).word == "Failed", "a map message with nonsense in it")
    let steps = MapJob(["steps": [["kind": "read", "place": "a.py", "reported": false], ["kind": "evil", "place": ""]]]).steps
    check(steps.map(\.words) == ["Read a.py", "Step"] && !steps[0].reported && steps[1].reported, "steps in words")
    for count in 1...6 {
        let places = (0..<count).map { MapModel.place(of: $0, count: count) }
        check(Set(places.map { "\($0)" }).count == count && places.allSatisfy { $0.y > 60 && $0.y < 500 }, "\(count) cards, each in its own place")
    }
    check(WakeMatcher([]) == nil && WakeMatcher([["hey"], []]) == nil, "empty phrases")

    var unpacker = Unpacker()
    let message = pack(.json, Data("{}".utf8)) + pack(.audio, Data([1, 2, 3]))
    var got: [(Kind, Data)] = []
    for byte in message { got += unpacker.feed(Data([byte]))! }
    check(got.count == 2 && got[0].0 == .json && got[1].1 == Data([1, 2, 3]), "byte by byte")
    var rude = Unpacker()
    check(rude.feed(Data([0xFF, 0, 0, 0, 0x4A])) == nil, "too long")
    var strange = Unpacker()
    check(strange.feed(Data([0, 0, 0, 1, 0x00])) == nil, "unknown kind")

    let now = Date()
    var stop = Stopping()
    check(stop.words(at: now) == nil && !stop.isOn, "nothing pressed")
    stop.pressed = now
    check(stop.words(at: now) == "Stopping" && stop.isOn, "just pressed")
    check(stop.words(at: now + 6) == "Still trying to save STOP", "nobody wrote it yet")
    stop.take(engaged: false, running: 1)
    check(stop.isOn, "an old report does not undo the click")
    stop.written = true
    check(stop.words(at: now + 6)!.contains("does not answer"), "written, but Voi is silent")
    stop.take(engaged: true, running: 2)
    check(stop.words(at: now)!.contains("2 not yet proved"), "still stopping")
    stop.take(engaged: true, running: 0)
    check(stop.words(at: now)!.hasPrefix("Stopped"), "proved")
    stop.take(engaged: false, running: 0)
    check(stop.words(at: now) == nil && !stop.isOn, "reset in the terminal")
    stop.pressed = now
    stop.written = false
    check(stop.words(at: now)!.contains("could not be saved"), "an honest failure")
    check(!stop.isOn, "a failed STOP can be pressed again")
    let started = ProcessInfo.processInfo.systemUptime
    check(!engageLatch(at: "/nonexistent/voi.sqlite3", patience: 30), "no database, no success")
    check(ProcessInfo.processInfo.systemUptime - started < 1, "a missing database is not waited for")

    let panel = DashboardModel()
    let minuteStart = Date(timeIntervalSince1970: 1_700_000_040)
    panel.now = minuteStart
    var reading = Vitals()
    reading.cores = [0.2]
    let baseShape = panel.layoutShape
    panel.take(reading, at: minuteStart.addingTimeInterval(2))
    check(panel.now == minuteStart, "clock stays still within the same minute when idle")
    check(panel.layoutShape == baseShape, "same row count keeps the same layout shape")
    panel.take(reading, at: minuteStart.addingTimeInterval(60))
    check(panel.now == minuteStart.addingTimeInterval(60), "clock advances on the next minute")
    reading.busiest = [("App1", 0.5), ("App2", 0.2)]
    reading.battery = 0.8
    panel.take(reading, at: minuteStart.addingTimeInterval(62))
    check(panel.layoutShape != baseShape, "more busiest rows or battery changes the layout shape")
    panel.jobs = [Job(title: "Fix", status: "running", since: minuteStart)]
    panel.take(reading, at: minuteStart.addingTimeInterval(64))
    check(panel.now == minuteStart.addingTimeInterval(64), "active jobs advance the clock every tick")
    let overviewShape = panel.layoutShape
    check(panel.tab == .overview && DashboardTab.allCases.count == 5, "dashboard opens on Overview with five interactive tabs")
    panel.tab = .processor
    check(panel.layoutShape != overviewShape, "switching tabs updates the dashboard layout shape")

    print("ok")
    exit(0)
}

@MainActor
func drawPictures(into folder: String) -> Never {
    for state in PillState.allCases {
        let model = PillModel()
        model.state = state
        model.level = 0.25
        let renderer = ImageRenderer(content: PillView(model: model).padding(12).background(Color.gray.opacity(0.3)))
        renderer.scale = 2
        guard let image = renderer.nsImage, let tiff = image.tiffRepresentation,
            let png = NSBitmapImageRep(data: tiff)?.representation(using: .png, properties: [:]),
            (try? png.write(to: URL(fileURLWithPath: folder + "/\(state.rawValue).png"))) != nil
        else { fail("could not draw \(state.rawValue)") }
    }
    let views: [(String, DashboardModel, ColorScheme)] = [
        ("panel-light", sampleDashboard(), .light), ("panel-dark", sampleDashboard(), .dark),
        ("panel-trouble", sampleDashboard(trouble: true), .light), ("panel-empty", DashboardModel(), .dark),
        ("panel-tab-processor", sampleDashboard(tab: .processor), .light),
        ("panel-tab-voice", sampleDashboard(tab: .voice), .light),
        ("panel-tab-network", sampleDashboard(tab: .network), .dark),
        ("panel-tab-guard", sampleDashboard(trouble: true, tab: .guardJobs), .light),
    ]
    for (name, model, scheme) in views {
        let renderer = ImageRenderer(
            content: DashboardView(model: model).padding(16).background(Color.gray).environment(\.colorScheme, scheme))
        renderer.scale = 2
        guard let image = renderer.nsImage, let tiff = image.tiffRepresentation,
            let png = NSBitmapImageRep(data: tiff)?.representation(using: .png, properties: [:]),
            (try? png.write(to: URL(fileURLWithPath: folder + "/\(name).png"))) != nil
        else { fail("could not draw \(name)") }
    }
    for (name, scheme, full, chosen) in [("map-light", ColorScheme.light, true, false), ("map-dark", .dark, true, false), ("map-detail", .light, true, true), ("map-empty", .dark, false, false)] {
        let model = full ? sampleMap() : MapModel()
        if chosen { model.chosen = "1" }
        let renderer = ImageRenderer(
            content: MapView(model: model).padding(16).background(Color.gray).environment(\.colorScheme, scheme))
        renderer.scale = 2
        guard let image = renderer.nsImage, let tiff = image.tiffRepresentation,
            let png = NSBitmapImageRep(data: tiff)?.representation(using: .png, properties: [:]),
            (try? png.write(to: URL(fileURLWithPath: folder + "/\(name).png"))) != nil
        else { fail("could not draw \(name)") }
    }
    for (name, scheme) in [("review-light", ColorScheme.light), ("review-dark", .dark)] {
        let renderer = ImageRenderer(
            content: ReviewView(model: sampleReview(), forPicture: true).padding(16).background(Color.gray)
                .environment(\.colorScheme, scheme))
        renderer.scale = 2
        guard let image = renderer.nsImage, let tiff = image.tiffRepresentation,
            let png = NSBitmapImageRep(data: tiff)?.representation(using: .png, properties: [:]),
            (try? png.write(to: URL(fileURLWithPath: folder + "/\(name).png"))) != nil
        else { fail("could not draw \(name)") }
    }
    let askModel = AskModel()
    askModel.title = "Answer the club: a step on club.example"
    askModel.detail = "Type into 'Message': I am coming on Friday and bringing a cake.\nClaude says it will: fill in the RSVP message."
    for (name, scheme) in [("ask-light", ColorScheme.light), ("ask-dark", .dark)] {
        let renderer = ImageRenderer(
            content: AskView(model: askModel, forPicture: true).padding(16).background(Color.gray).environment(\.colorScheme, scheme))
        renderer.scale = 2
        guard let image = renderer.nsImage, let tiff = image.tiffRepresentation,
            let png = NSBitmapImageRep(data: tiff)?.representation(using: .png, properties: [:]),
            (try? png.write(to: URL(fileURLWithPath: folder + "/\(name).png"))) != nil
        else { fail("could not draw \(name)") }
    }
    let darkPill = PillModel()
    darkPill.state = .listening
    darkPill.level = 0.25
    let darkPillRenderer = ImageRenderer(
        content: PillView(model: darkPill).padding(14).background(Ink.hex(0x1D2028)).environment(\.colorScheme, .dark))
    darkPillRenderer.scale = 2
    guard let image = darkPillRenderer.nsImage, let tiff = image.tiffRepresentation,
        let png = NSBitmapImageRep(data: tiff)?.representation(using: .png, properties: [:]),
        (try? png.write(to: URL(fileURLWithPath: folder + "/listening-dark.png"))) != nil
    else { fail("could not draw listening-dark") }
    print("ok")
    exit(0)
}

@MainActor
func sampleReview() -> ReviewModel {
    let model = ReviewModel()
    var review = Review()
    review.id = "1"
    review.digest = "d"
    review.title = "Fix the login after a password reset"
    review.folder = "/Users/someone/Projects/shop"
    review.state = "waiting"
    review.verdict = "The tests passed."
    review.passed = true
    review.warnings = ["Careful: existing tests were changed or deleted."]
    review.files = [
        ReviewFile(path: "src/login.py", kind: "modified", added: 3, removed: 1),
        ReviewFile(path: "tests/test_login.py", kind: "modified", added: 2, removed: 0),
    ]
    review.total = 2
    review.canHear = true
    model.review = review
    model.lines = """
        === src/login.py (modified) ===
        @@ -10,4 +10,6 @@
         def reset(user, password):
        -    user.password = password
        +    user.password = digest(password)
        +    user.sessions.clear()
        +    user.save()
             return user
        """.components(separatedBy: "\n")
    model.ready = true
    model.hears = true
    return model
}

/// Puts every window on the screen for a moment, in light and dark, and lets each one draw
/// itself into a file. That shows the real size, layout and colours, needs no permission and
/// sees nothing else on the screen.
@MainActor
func photographWindows(into folder: String) {
    func take(_ name: String, _ window: NSWindow) {
        guard let view = window.contentView, let image = view.bitmapImageRepForCachingDisplay(in: view.bounds) else {
            fail("no picture of \(name)")
        }
        view.cacheDisplay(in: view.bounds, to: image)
        let data = image.representation(using: .png, properties: [:])
        check((try? data?.write(to: URL(fileURLWithPath: folder + "/\(name).png"))) != nil, "a picture of \(name)")
    }
    Task { @MainActor in
        for (look, name) in [("light", NSAppearance.Name.aqua), ("dark", .darkAqua)] {
            let pill = Pill()
            let dashboard = Dashboard()
            let map = WorkMap()
            let window = ReviewWindow(send: { _ in })
            pill.setAppearance(name)
            dashboard.setAppearance(name)
            map.setAppearance(name)
            window.setAppearance(name)
            pill.show(.listening)
            dashboard.model.jobs = sampleDashboard().jobs
            dashboard.model.voice = .listening
            dashboard.model.microphone = sampleDashboard().microphone
            dashboard.show(true)
            try? await Task.sleep(for: .seconds(5))
            take("real-pill-\(look)", pill.shown)
            take("real-panel-\(look)", dashboard.shown)
            dashboard.press = { $0(true) }
            dashboard.stop()
            dashboard.model.stopping.take(engaged: true, running: 2)
            try? await Task.sleep(for: .seconds(0.5))
            take("real-panel-stopping-\(look)", dashboard.shown)
            dashboard.show(false)
            pill.show(nil)
            map.take(sampleMap().jobs)
            map.show(true)
            try? await Task.sleep(for: .seconds(1))
            take("real-map-\(look)", map.shown)
            map.model.chosen = "1"
            try? await Task.sleep(for: .seconds(0.5))
            take("real-map-detail-\(look)", map.shown)
            map.show(false)
            let question = AskWindow(send: { _ in })
            question.setAppearance(name)
            question.ask("1", title: "Answer the club: a step on club.example", detail: "Type into 'Message': I am coming on Friday and bring a cake.\nClaude says it will: fill in the answer.")
            try? await Task.sleep(for: .seconds(0.5))
            take("real-ask-\(look)", question.shown)
            question.end("1")
            let sample = sampleReview()
            window.begin(sample.review)
            window.add(sample.lines.joined(separator: "\n"))
            window.finish(sample.review.id)
            try? await Task.sleep(for: .seconds(1))
            take("real-review-\(look)", window.shown)
            window.click("close")
        }
        print("ok")
        exit(0)
    }
}

/// Made-up work, for pictures only.
@MainActor
func sampleMap() -> MapModel {
    let model = MapModel()
    let now = Date()
    func steps(_ list: [(String, String, Bool)]) -> [MapStep] {
        list.enumerated().map { MapStep(kind: $1.0, place: $1.1, reported: $1.2, at: now - Double((list.count - $0) * 7)) }
    }
    model.now = now
    model.jobs = [
        MapJob(id: "1", title: "Find out why totals are wrong", worker: "Claude reads", status: "running", since: now - 95, count: 14,
            steps: steps([("copy", "", false), ("think", "Haiku", false), ("search", "", true), ("read", "src/orders/totals.py", true), ("read", "a/very/long/path/that/does/not/fit/into/the/card/at/all.py", true)])),
        MapJob(id: "2", title: "Compare three note apps", worker: "Web research", status: "running", since: now - 40, count: 3,
            steps: steps([("web", "Google Search", false), ("web", "example.com", true)])),
        MapJob(id: "3", title: "Tests of shop", worker: "Tests", status: "failed", since: now - 12, count: 2,
            steps: steps([("copy", "", false), ("run", "pytest", false)])),
        MapJob(id: "4", title: "Tidy up the recipes", worker: "Claude edits", status: "queued", since: now - 5, count: 0, steps: []),
        MapJob(id: "5", title: "Translate the letter", worker: "Claude edits", status: "completed", since: now - 70, count: 22,
            steps: steps([("edit", "letter.md", true), ("compare", "", false)])),
    ]
    return model
}

/// Made-up numbers, for pictures only. The real panel never uses them.
@MainActor
func sampleDashboard(trouble: Bool = false, tab: DashboardTab = .overview) -> DashboardModel {
    let model = DashboardModel()
    model.tab = tab
    for step in 0..<60 {
        var vitals = Vitals()
        let wave = 0.35 + 0.2 * sin(Double(step) / 5)
        vitals.cores = (0..<12).map { trouble ? 0.97 : min(1, max(0.02, wave + 0.25 * sin(Double($0 * 3 + step)))) }
        vitals.memoryUsed = vitals.memoryTotal * (trouble ? 0.88 : 0.52)
        vitals.gpu = trouble ? nil : 0.2
        vitals.wifiSignal = trouble ? -82 : -51
        vitals.wifiSpeed = trouble ? nil : 1200
        vitals.download = 2_400_000 * wave
        vitals.upload = 90_000 * (1 - wave)
        vitals.battery = trouble ? 0.08 : nil
        vitals.heat = trouble ? .serious : .nominal
        vitals.diskFree = 412e9
        vitals.diskTotal = 994e9
        vitals.busiest = [("Code", 0.62), ("Google Chrome", 0.31), ("An app with a truly unreasonably long name for an app", 0.04)]
        model.take(vitals)
    }
    model.jobs = [
        Job(title: "Login bug after a password reset in the shop project", status: "running", since: Date() - 130, cost: "about $0.12"),
        Job(title: "Docs", status: "completed", since: Date() - 4000),
    ]
    model.voice = trouble ? nil : .listening
    model.microphone = Hearing(name: "MacBook Pro Microphone", level: trouble ? nil : 0.2, delay: trouble ? nil : 1.2, connected: !trouble, talking: !trouble)
    if trouble { model.stopping = Stopping(pressed: Date(), written: true, engaged: true, running: 1) }
    return model
}

@MainActor
func focusTest() {
    let before = NSWorkspace.shared.frontmostApplication?.processIdentifier
    let pill = Pill()
    pill.show(.listening)
    let dashboard = Dashboard()
    dashboard.show(true)
    var sent: [String] = []
    let map = WorkMap()
    var looking: [Bool] = []
    map.onVisible = { looking.append($0) }
    map.show(true)
    map.show(true)
    var clicks: [Bool] = []
    let question = AskWindow(send: { clicks.append($0["yes"] as! Bool) })
    question.ask("1", title: "A step", detail: "Press 'Send'")
    question.click(true)  // Too soon: this click was meant for something else.
    check(question.isVisible && clicks.isEmpty, "a hasty yes does not count")
    question.end("2")
    check(question.isVisible, "the end of another question changes nothing")
    question.click(false)
    question.click(false)
    check(!question.isVisible && clicks == [false], "a no counts at once, and once")
    question.ask("2", title: "A step", detail: "Press 'Send'")
    let window = ReviewWindow(send: { sent.append("\($0["action"]!) \($0["by"]!)") })
    let review = sampleReview().review
    window.begin(review)
    window.click("apply")  // Not everything has arrived yet, so this must do nothing.
    window.add("+a\n+b")
    window.finish("another")
    check(!window.isVisible && sent.isEmpty, "no review before it is complete")
    window.finish(review.id)
    window.hear(.undo, began: 1, ended: 0.5)  // Nothing has been applied, so nothing to undo.
    window.click("apply")  // Too soon: ignore an accidental click right after pop-up.
    window.click("always")
    check(sent.isEmpty, "a hasty apply does not count")
    window.hear(.discard, began: 1, ended: 0.5)
    check(sent == ["discard voice"], "spoken answers: \(sent)")
    window.begin(review)
    window.finish(review.id)
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.7) {
        pill.show(.speaking)
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.7) {
            let after = NSWorkspace.shared.frontmostApplication?.processIdentifier
            check(pill.isVisible, "the pill is visible")
            check(!pill.hasKeyboard, "the pill has no keyboard focus")
            check(dashboard.isVisible && !dashboard.hasKeyboard, "the panel is visible without focus")
            check(window.isVisible && !window.hasKeyboard, "the review is visible without focus")
            window.click("apply")
            window.click("apply")  // A double click is one answer.
            window.hear(.discard, began: 1, ended: 0.5)
            check(sent == ["discard voice", "apply button"], "considered apply counts once: \(sent)")
            check(question.isVisible && !question.hasKeyboard, "the question is visible without focus")
            question.click(true)
            check(clicks == [false, true] && !question.isVisible, "a considered yes counts")
            check(map.isVisible && !map.hasKeyboard, "the map is visible without focus")
            map.show(false)
            check(!map.isVisible && looking == [true, false], "the map says once whether it is seen")
            window.click("close")
            window.hear(.apply, began: 1, ended: 0.5)
            check(!window.isVisible && sent.last == "close button", "a closed review hears nothing")
            check(before == after, "the front app stayed in front")
            pill.show(nil)
            dashboard.show(false)
            check(!pill.isVisible && !dashboard.isVisible, "both can hide")
            print("ok")
            exit(0)
        }
    }
}
