// What is in front of you: the app, its window's title and document, or one picture of it.
//
// Only when Python asks, and Python asks only when you mention something on the screen.
// Nothing is watched, recorded or saved. Without permission, the answer is just shorter.

import AppKit
import ApplicationServices
import ScreenCaptureKit

/// Who is in front. Only the main thread gets a true answer to that.
struct FrontApp: Sendable {
    let name, bundle: String
    let process: pid_t

    @MainActor
    static var now: FrontApp? {
        NSWorkspace.shared.frontmostApplication.map {
            FrontApp(name: $0.localizedName ?? "Unknown", bundle: $0.bundleIdentifier ?? "", process: $0.processIdentifier)
        }
    }
}

/// The front app, and what Accessibility lets us read about its window. Reading only: this
/// file never presses, types or moves anything, although macOS would allow it.
///
/// A password manager's window title can be the name of an account. So refused apps, and apps
/// that do not say who they are, give their name and nothing else.
func context(of app: FrontApp?, refusing prefixes: [String]) -> [String: Any] {
    guard let app else { return [:] }
    var facts: [String: Any] = ["app": app.name, "bundle": app.bundle]
    facts["titles_allowed"] = AXIsProcessTrusted()
    guard AXIsProcessTrusted(), !app.bundle.isEmpty, !isRefused(app.bundle, prefixes) else { return facts }
    let element = AXUIElementCreateApplication(app.process)
    AXUIElementSetMessagingTimeout(element, 1)  // A frozen app must not freeze us.
    guard let window = read(element, kAXFocusedWindowAttribute), CFGetTypeID(window) == AXUIElementGetTypeID()
    else { return facts }
    let focused = window as! AXUIElement
    AXUIElementSetMessagingTimeout(focused, 1)
    facts["title"] = read(focused, kAXTitleAttribute) as? String
    if let text = read(focused, kAXDocumentAttribute) as? String, let url = URL(string: text), url.isFileURL {
        facts["document"] = url.path
    }
    return facts
}

private func read(_ element: AXUIElement, _ name: String) -> CFTypeRef? {
    var value: CFTypeRef?
    return AXUIElementCopyAttributeValue(element, name as CFString, &value) == .success ? value : nil
}

/// Whether an app is on the list of those nobody may photograph, such as password managers.
func isRefused(_ bundle: String, _ prefixes: [String]) -> Bool {
    prefixes.contains { bundle.lowercased().hasPrefix($0.lowercased()) }
}

/// One JPEG of the front app's main window, at most 1600 pixels on its longer side.
func frontPicture(refusing prefixes: [String]) async throws -> (app: String, data: Data) {
    guard let app = await FrontApp.now else { throw Problem(text: "No app is in front.") }
    guard !app.bundle.isEmpty, !isRefused(app.bundle, prefixes) else {
        throw Problem(text: "Voi does not take pictures of this app.")
    }
    guard CGPreflightScreenCaptureAccess() else {
        throw Problem(text: "Window pictures are not allowed. The menu bar icon can ask for it.")
    }
    let content = try await SCShareableContent.excludingDesktopWindows(true, onScreenWindowsOnly: true)
    let windows = content.windows.filter {
        $0.owningApplication?.processID == app.process && $0.windowLayer == 0 && $0.frame.width > 100 && $0.frame.height > 100
    }
    // Front to back, so the first one is the one you are looking at.
    guard let window = windows.first else { throw Problem(text: "The app has no visible window.") }
    let shape = SCStreamConfiguration()
    let scale = min(1600 / max(window.frame.width, window.frame.height), 2)
    shape.width = max(1, Int(window.frame.width * scale))
    shape.height = max(1, Int(window.frame.height * scale))
    shape.showsCursor = false
    let image = try await SCScreenshotManager.captureImage(
        contentFilter: SCContentFilter(desktopIndependentWindow: window), configuration: shape)
    guard let data = NSBitmapImageRep(cgImage: image).representation(using: .jpeg, properties: [.compressionFactor: 0.7])
    else { throw Problem(text: "The picture could not be made.") }
    return (app.name, data)
}
