// Writes into a new Pages document beside you, without taking focus.
//
// Python decides what is written; this file only knows four fixed steps: make a new
// document, add one paragraph, place its window, save it. They are AppleScript handlers
// that are written here and compiled once. The text arrives as an argument, never as
// part of a script, so nothing in it can become a command.
//
// Pages is never told to come to the front. A Pages started by a script is hidden, so
// its windows are shown with `unhide`, which leaves focus where it is.
//
// macOS asks once whether Voi may control Pages (Privacy & Security > Automation).

import AppKit
import Carbon
import Foundation

final class PagesDesk: @unchecked Sendable {
    static let bundle = "com.apple.Pages"
    /// One step at a time, all on this queue, which is the only one that uses the script.
    private let queue = DispatchQueue(label: "voi.pages")
    private var script: NSAppleScript?
    private static let fonts: Set<String> = ["HelveticaNeue", "HelveticaNeue-Bold", "HelveticaNeue-Italic"]

    private static let source = """
        on newdocument()
            with timeout of 30 seconds
                tell application id "com.apple.Pages"
                    set d to make new document
                    return id of d
                end tell
            end timeout
        end newdocument

        on addparagraph(docid, thetext, fontname, fontsize)
            with timeout of 20 seconds
                tell application id "com.apple.Pages"
                    set d to first document whose id is docid
                    if (body text of d) is "" then
                        set body text of d to thetext
                    else
                        -- Rewriting only the last paragraph leaves earlier ones as they are.
                        set p to last paragraph of body text of d
                        set last paragraph of body text of d to (p & return & thetext)
                    end if
                    set n to count of paragraphs of body text of d
                    set font of paragraph n of body text of d to fontname
                    set size of paragraph n of body text of d to fontsize
                    return n
                end tell
            end timeout
        end addparagraph

        on placewindow(docid, l, t, r, b)
            with timeout of 20 seconds
                tell application id "com.apple.Pages"
                    -- Windows cannot be found by their document, only by its name.
                    set called to name of (first document whose id is docid)
                    set bounds of (first window whose name is called) to {l, t, r, b}
                end tell
            end timeout
        end placewindow

        on savedocument(docid, posixpath)
            tell application id "com.apple.Pages"
                -- Pages may save without answering, so nobody waits; Python checks the file.
                ignoring application responses
                    save (first document whose id is docid) in POSIX file posixpath
                end ignoring
            end tell
        end savedocument
        """

    /// Answers one message from Python with `["type": "answer", ...]`.
    func handle(_ message: [String: Any], reply: @escaping @Sendable ([String: Any]) -> Void) {
        let id = message["id"] as? Int ?? 0
        let copy = Message(message)
        let kind = message["type"] as? String ?? ""
        queue.async {
            let answer = self.answer(kind, copy)
            if kind == "pages_show", answer["shown"] != nil {
                // Shown without bringing Pages to the front.
                DispatchQueue.main.async {
                    NSRunningApplication.runningApplications(withBundleIdentifier: Self.bundle).forEach { _ = $0.unhide() }
                }
            }
            reply(["type": "answer", "id": id, "answer": answer])
        }
    }

    private func answer(_ kind: String, _ message: Message) -> [String: Any] {
        guard NSWorkspace.shared.urlForApplication(withBundleIdentifier: Self.bundle) != nil else {
            return ["problem": "Pages is not installed."]
        }
        do {
            switch kind {
            case "pages_new":
                launchQuietly()
                return ["document": try call("newdocument", []).stringValue ?? ""]
            case "pages_add":
                guard let doc = message.text("document", limit: 100), let text = message.text("text", limit: 4000),
                      !text.isEmpty, !text.contains("\n"), !text.contains("\r"),
                      let font = message.text("font", limit: 40), Self.fonts.contains(font),
                      let size = message.number("size"), (6...48).contains(size)
                else { return ["problem": "The paragraph was not clear."] }
                let number = try call("addparagraph", [.init(string: doc), .init(string: text), .init(string: font), .init(int32: Int32(size))])
                return ["paragraph": Int(number.int32Value)]
            case "pages_show":
                guard let doc = message.text("document", limit: 100),
                      let x = message.number("x"), let y = message.number("y"),
                      let width = message.number("width"), let height = message.number("height"), width > 0, height > 0
                else { return ["problem": "The place for the window was not clear."] }
                _ = try call("placewindow", [.init(string: doc)] + [x, y, x + width, y + height].map { .init(int32: Int32($0)) })
                return ["shown": true]
            case "pages_save":
                guard let doc = message.text("document", limit: 100), let path = message.text("path", limit: 1000),
                      path.hasPrefix("/"), path.hasSuffix(".pages"), !path.contains("/../")
                else { return ["problem": "The place to save was not clear."] }
                _ = try call("savedocument", [.init(string: doc), .init(string: path)])
                return ["saving": true]
            default:
                return ["problem": "Unknown Pages question."]
            }
        } catch let problem as Problem {
            return ["problem": problem.text]
        } catch {
            return ["problem": "Pages did not do it."]
        }
    }

    /// Starts Pages hidden and in the background if it is not running. A script would
    /// start it too, but macOS might then bring it to the front; this way it cannot.
    private func launchQuietly() {
        guard NSRunningApplication.runningApplications(withBundleIdentifier: Self.bundle).isEmpty,
              let url = NSWorkspace.shared.urlForApplication(withBundleIdentifier: Self.bundle)
        else { return }
        let done = DispatchSemaphore(value: 0)
        let configuration = NSWorkspace.OpenConfiguration()
        configuration.activates = false
        configuration.hides = true
        NSWorkspace.shared.openApplication(at: url, configuration: configuration) { _, _ in done.signal() }
        _ = done.wait(timeout: .now() + 15)
    }

    /// Runs one handler of the fixed script with its arguments.
    private func call(_ name: String, _ arguments: [NSAppleEventDescriptor]) throws -> NSAppleEventDescriptor {
        if script == nil {
            let made = NSAppleScript(source: Self.source)
            var error: NSDictionary?
            guard let made, made.compileAndReturnError(&error) else { throw Problem(text: "Voi's Pages script did not compile.") }
            script = made
        }
        let event = NSAppleEventDescriptor(
            eventClass: AEEventClass(kASAppleScriptSuite), eventID: AEEventID(kASSubroutineEvent),
            targetDescriptor: .currentProcess(), returnID: AEReturnID(kAutoGenerateReturnID),
            transactionID: AETransactionID(kAnyTransactionID))
        event.setParam(NSAppleEventDescriptor(string: name), forKeyword: AEKeyword(keyASSubroutineName))
        let list = NSAppleEventDescriptor.list()
        for (place, argument) in arguments.enumerated() { list.insert(argument, at: place + 1) }
        event.setParam(list, forKeyword: AEKeyword(keyDirectObject))
        var error: NSDictionary?
        guard let result = script?.executeAppleEvent(event, error: &error) else {
            let number = error?[NSAppleScript.errorNumber] as? Int ?? 0
            throw Problem(text: Self.explain(number))
        }
        return result
    }

    private static func explain(_ number: Int) -> String {
        switch number {
        case -1743: "Voi may not control Pages. Allow it in System Settings > Privacy & Security > Automation."
        case -1712: "Pages did not answer in time."
        case -1728, -1719: "That Pages document is no longer open."
        default: "Pages did not do it (\(number))."
        }
    }
}

extension Message {
    /// A whole number given as a number, within what a screen or a font size can be.
    func number(_ key: String) -> Int? {
        guard let value = double(key), value.isFinite, abs(value) < 100_000 else { return nil }
        return Int(value.rounded())
    }
}
