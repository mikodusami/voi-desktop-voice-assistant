// Where the displays are and where the window you work in is, so Voi can put its own
// windows beside it instead of on top of it.
//
// Needs no permission: only frames are read, never titles or contents. Everything is in
// top-left coordinates, the ones window positions use: x to the right, y downwards, and
// (0, 0) at the top-left corner of the main display.

import AppKit
import CoreGraphics

/// Windows narrower or lower than this, in points, are toolbars and panels, not work.
private let minimumSide = 200.0

/// The usable area of every display, main first, the front app's process number, and
/// its front window.
@MainActor
func layout() -> [String: Any] {
    let mainHeight = NSScreen.screens.first?.frame.height ?? 0
    let screens = NSScreen.screens.map { box(flipped($0.visibleFrame, mainHeight)) }
    var answer: [String: Any] = ["screens": screens]
    guard let app = NSWorkspace.shared.frontmostApplication else { return answer }
    answer["app"] = app.bundleIdentifier ?? ""
    // Lets Voi tell its own Chrome from yours: both have the same name and bundle.
    answer["pid"] = Int(app.processIdentifier)
    let listed = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID)
        as? [[String: Any]] ?? []
    // Front to back, so the first real window of the front app is the one in use. Small
    // ones are skipped: a browser in full screen draws its toolbar as thin windows of its
    // own on top of the page, and apps keep little panels around.
    let front = listed.lazy.compactMap { info -> [String: Double]? in
        guard (info[kCGWindowOwnerPID as String] as? Int32) == app.processIdentifier,
              (info[kCGWindowLayer as String] as? Int) == 0,
              let bounds = info[kCGWindowBounds as String] as? [String: Double],
              (bounds["Width"] ?? 0) >= minimumSide, (bounds["Height"] ?? 0) >= minimumSide
        else { return nil }
        return bounds
    }.first
    if let front {
        answer["front"] = [
            "x": front["X"] ?? 0, "y": front["Y"] ?? 0,
            "width": front["Width"] ?? 0, "height": front["Height"] ?? 0,
        ]
    }
    return answer
}

/// AppKit counts y upwards from the bottom of the main display; windows count downwards.
private func flipped(_ rect: NSRect, _ mainHeight: CGFloat) -> NSRect {
    NSRect(x: rect.origin.x, y: mainHeight - rect.origin.y - rect.height, width: rect.width, height: rect.height)
}

private func box(_ rect: NSRect) -> [String: Double] {
    ["x": rect.origin.x, "y": rect.origin.y, "width": rect.width, "height": rect.height]
}
