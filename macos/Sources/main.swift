// Voi's ears and face. Python is the brain.
//
//   Voi --socket PATH                 normal use, started by `voi start`
//   Voi --socket PATH --file AUDIO    hears a file instead of the microphone (tests), and
//                                     with --locked behaves as if the screen were locked
//   Voi --self-test                   checks the parts that need no hardware
//   Voi --context                     prints the front app's name, without title or document
//   Voi --menu-test                   clicks through the menu by program
//   Voi --pictures FOLDER             draws every pill state into PNG files
//   Voi --vitals                      prints one reading of the computer's vitals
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

MainActor.assumeIsolated {
    let app = NSApplication.shared
    app.setActivationPolicy(.accessory)  // No Dock icon, no menu, no stealing focus.

    if CommandLine.arguments.contains("--self-test") {
        selfTest()
    } else if CommandLine.arguments.contains("--context") {
        print(String(decoding: try! JSONSerialization.data(withJSONObject: frontContext().filter { $0.key != "title" && $0.key != "document" }), as: UTF8.self))
        exit(0)
    } else if CommandLine.arguments.contains("--menu-test") {
        menuTest()
    } else if let folder = value(after: "--pictures") {
        drawPictures(into: folder)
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
    let menu = MenuIcon(dashboard: dashboard, pill: pill, window: window) { action, on in
        wire.send(["type": "menu", "action": action, "on": on])
    }
    let file = value(after: "--file")
    let ears = Ears(
        send: wire.send, sendAudio: wire.send(audio:),
        onLevel: { level in DispatchQueue.main.async { pill.model.level = CGFloat(level) } },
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
        center.addObserver(forName: Notification.Name(name), object: nil, queue: .main) { _ in ears.setLocked(on) }
    }
    // Voi may also be started while the screen is already locked.
    let session = CGSessionCopyCurrentDictionary() as? [String: Any]
    let alreadyLocked = session?["CGSSessionScreenIsLocked"] as? Bool ?? false
    ears.setLocked(CommandLine.arguments.contains("--locked") || (file == nil && alreadyLocked))

    func listen() {
        wire.listen { message in
            switch message["type"] as? String {
            case "standby":
                if message["words"] is [[String]], !microphoneAllowed(file != nil, wire) { break }
                ears.setStandby(words: message["words"] as? [[String]], device: message["device"] as? String ?? "default")
            case "capture":
                if message["on"] as? Bool == true, !microphoneAllowed(file != nil, wire) { break }
                ears.setCapture(message["on"] as? Bool ?? false, id: message["id"] as? Int ?? 0)
            case "state":
                let state = (message["name"] as? String).flatMap(PillState.init)
                DispatchQueue.main.async {
                    pill.show(state)
                    dashboard.model.voice = state
                }
            case "panel":
                let visible = message["visible"] as? Bool ?? false
                DispatchQueue.main.async { dashboard.show(visible) }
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
            case "money":
                let money = Money(
                    known: message["known"] as? Double ?? 0, held: message["held"] as? Double ?? 0, limit: message["limit"] as? Double)
                DispatchQueue.main.async { dashboard.model.money = money }
            case "status":
                let talking = message["talking"] as? Bool ?? false
                let muted = message["muted"] as? Bool ?? false
                let wake = message["wake"] as? Bool ?? false
                DispatchQueue.main.async { menu.status = (talking, muted, wake) }
            case "context":
                let id = message["id"] as? Int ?? 0
                DispatchQueue.global(qos: .userInitiated).async {
                    wire.send(["type": "answer", "id": id, "answer": frontContext()])
                }
            case "picture":
                let id = message["id"] as? Int ?? 0
                let refused = message["refuse"] as? [String] ?? []
                Task {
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

/// Asks macOS the first time the microphone is really needed, and waits for your answer.
/// The panel alone never needs it.
func microphoneAllowed(_ isFile: Bool, _ wire: Wire) -> Bool {
    if isFile || AVCaptureDevice.authorizationStatus(for: .audio) == .authorized { return true }
    let answered = DispatchSemaphore(value: 0)
    var allowed = false
    AVCaptureDevice.requestAccess(for: .audio) {
        allowed = $0
        answered.signal()
    }
    answered.wait()
    if !allowed {
        wire.send([
            "type": "problem",
            "text": "Allow Voi in System Settings > Privacy & Security > Microphone.",
        ])
    }
    return allowed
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
    private var location: LocationPermission!
    private let wish: (String, Bool) -> Void
    var status = (talking: false, muted: false, wake: false) { didSet { refresh() } }

    init(dashboard: Dashboard, pill: Pill, window: ReviewWindow, wish: @escaping (String, Bool) -> Void) {
        self.wish = wish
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
        menu.addItem(changes)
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
        for entry in [talk, mute, wake, panel, changes, place, windowTitles, pictures] + lookItems { entry.target = self }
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
        panel.title = dashboard.isVisible ? "Hide Computer Panel" : "Show Computer Panel"
        place.title = location.label
        windowTitles.title = AXIsProcessTrusted() ? "Window Titles: Allowed" : "Allow Window Titles (Accessibility)..."
        pictures.title = CGPreflightScreenCaptureAccess() ? "Window Pictures: Allowed" : "Allow Window Pictures (Screen Recording)..."
        let chosen = UserDefaults.standard.string(forKey: "appearance") ?? "auto"
        let look = looks.firstIndex { $0.key == chosen } ?? 0
        for entry in lookItems { entry.state = entry.tag == look ? .on : .off }
        dashboard.setAppearance(looks[look].name)
        pill.setAppearance(looks[look].name)
        window.setAppearance(looks[look].name)
    }

    @objc private func toggleTalk() { wish("talk", !status.talking) }
    @objc private func toggleMute() { wish("mute", !status.muted) }
    @objc private func toggleWake() { wish("wake", !status.wake) }
    @objc private func reviewChanges() { wish("review", true) }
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
    return facts
}

func printVitals() -> Never {
    print(String(decoding: try! JSONSerialization.data(withJSONObject: measure()), as: UTF8.self))
    exit(0)
}

/// Clicks through the menu without a mouse and compares it with what was reported.
@MainActor
func menuTest() -> Never {
    var wishes: [String] = []
    let menu = MenuIcon(dashboard: Dashboard(), pill: Pill(), window: ReviewWindow(send: { _ in })) { wishes.append("\($0) \($1)") }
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
    print("ok")
    exit(0)
}

extension MenuIcon {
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
    check(Money(known: 5, held: 5, limit: 20).share == 0.5 && Money(known: 1, held: 0, limit: nil).share == nil, "money")
    check(Money(known: 0, held: 0, limit: 0).share == 1, "a limit of nothing")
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

/// Made-up numbers, for pictures only. The real panel never uses them.
@MainActor
func sampleDashboard(trouble: Bool = false) -> DashboardModel {
    let model = DashboardModel()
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
    model.money = Money(known: trouble ? 18.4 : 3.27, held: trouble ? 1 : 0, limit: 20)
    model.voice = trouble ? nil : .listening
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
    let window = ReviewWindow(send: { sent.append("\($0["action"]!) \($0["by"]!)") })
    let review = sampleReview().review
    window.begin(review)
    window.click("apply")  // Not everything has arrived yet, so this must do nothing.
    window.add("+a\n+b")
    window.finish("another")
    check(!window.isVisible && sent.isEmpty, "no review before it is complete")
    window.finish(review.id)
    window.click("apply")
    window.hear(.undo, began: 1, ended: 0.5)
    check(sent == ["apply button", "undo voice"], "answers: \(sent)")
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.7) {
        pill.show(.speaking)
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.7) {
            let after = NSWorkspace.shared.frontmostApplication?.processIdentifier
            check(pill.isVisible, "the pill is visible")
            check(!pill.hasKeyboard, "the pill has no keyboard focus")
            check(dashboard.isVisible && !dashboard.hasKeyboard, "the panel is visible without focus")
            check(window.isVisible && !window.hasKeyboard, "the review is visible without focus")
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
