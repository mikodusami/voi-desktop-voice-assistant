// Voi's ears and face. Python is the brain.
//
//   Voi --socket PATH                 normal use, started by `voi start`
//   Voi --socket PATH --file AUDIO    hears a file instead of the microphone (tests)
//   Voi --self-test                   checks the parts that need no hardware
//   Voi --pictures FOLDER             draws every pill state into PNG files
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
    } else if let folder = value(after: "--pictures") {
        drawPictures(into: folder)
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
    let file = value(after: "--file")
    let ears = Ears(
        send: wire.send, sendAudio: wire.send(audio:),
        onLevel: { level in DispatchQueue.main.async { pill.model.level = CGFloat(level) } },
        makeSource: { name in
            if let file { return FileSource(path: file) }
            return Microphone(name: name)
        })

    func listen() {
        wire.listen { message in
            switch message["type"] as? String {
            case "standby":
                ears.setStandby(words: message["words"] as? [[String]], device: message["device"] as? String ?? "default")
            case "capture":
                ears.setCapture(message["on"] as? Bool ?? false, id: message["id"] as? Int ?? 0)
            case "state":
                let state = (message["name"] as? String).flatMap(PillState.init)
                DispatchQueue.main.async { pill.show(state) }
            default:
                break  // "ping" only proves that Python is alive.
            }
        }
        wire.send(["type": "hello", "version": 1])
    }

    if file != nil {
        listen()
        return
    }
    AVCaptureDevice.requestAccess(for: .audio) { allowed in
        if !allowed {
            wire.send(["type": "hello", "version": 1])
            wire.send([
                "type": "problem",
                "text": "Allow Voi in System Settings > Privacy & Security > Microphone.",
            ])
            DispatchQueue.main.asyncAfter(deadline: .now() + 1) { exit(1) }
            return
        }
        DispatchQueue.main.async { listen() }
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
    print("ok")
    exit(0)
}

@MainActor
func focusTest() {
    let before = NSWorkspace.shared.frontmostApplication?.processIdentifier
    let pill = Pill()
    pill.show(.listening)
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.7) {
        pill.show(.speaking)
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.7) {
            let after = NSWorkspace.shared.frontmostApplication?.processIdentifier
            check(pill.isVisible, "the pill is visible")
            check(!pill.hasKeyboard, "the pill has no keyboard focus")
            check(before == after, "the front app stayed in front")
            pill.show(nil)
            check(!pill.isVisible, "the pill can hide")
            print("ok")
            exit(0)
        }
    }
}
