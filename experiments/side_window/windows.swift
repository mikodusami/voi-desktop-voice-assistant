// Prints the displays and the visible windows as JSON, in one coordinate system.
//
// Everything is in "top-left" coordinates: x grows to the right, y grows downwards, and
// (0, 0) is the top-left corner of the main display. That is what window positions use.
// Needs no permission: window titles are not read, only owners and frames.
//
// Run: swift experiments/side_window/windows.swift

import AppKit
import CoreGraphics

let mainHeight = NSScreen.screens.first?.frame.height ?? 0

/// Turns AppKit's bottom-left rectangle into a top-left one.
func flipped(_ rect: NSRect) -> [String: Double] {
    ["x": rect.origin.x, "y": mainHeight - rect.origin.y - rect.height, "width": rect.width, "height": rect.height]
}

let screens = NSScreen.screens.map { ["frame": flipped($0.frame), "visible": flipped($0.visibleFrame)] }
let listed = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
let windows: [[String: Any]] = listed.compactMap { info in
    guard (info[kCGWindowLayer as String] as? Int) == 0,
          let bounds = info[kCGWindowBounds as String] as? [String: Double] else { return nil }
    return [
        "owner": info[kCGWindowOwnerName as String] as? String ?? "",
        "pid": info[kCGWindowOwnerPID as String] as? Int ?? 0,
        "frame": ["x": bounds["X"] ?? 0, "y": bounds["Y"] ?? 0, "width": bounds["Width"] ?? 0, "height": bounds["Height"] ?? 0],
    ]
}
let front = NSWorkspace.shared.frontmostApplication
let answer: [String: Any] = [
    "front": ["name": front?.localizedName ?? "", "pid": Int(front?.processIdentifier ?? 0)],
    "screens": screens,
    "windows": windows,
]
let data = try JSONSerialization.data(withJSONObject: answer, options: [.sortedKeys])
print(String(decoding: data, as: UTF8.self))
