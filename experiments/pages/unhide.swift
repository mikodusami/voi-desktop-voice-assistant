// Shows a hidden app's windows without bringing the app to the front.
//
// An app that was started in the background by a script stays hidden, with its windows
// too. ``unhide`` shows them again; unlike ``activate``, it leaves focus where it is.
// Needs no permission.
//
// Run: swift experiments/pages/unhide.swift com.apple.Pages

import AppKit

let bundle = CommandLine.arguments.dropFirst().first ?? "com.apple.Pages"
for app in NSRunningApplication.runningApplications(withBundleIdentifier: bundle) where app.isHidden {
    _ = app.unhide()
}
// Hiding and showing are finished by the app itself, a moment later.
RunLoop.current.run(until: Date().addingTimeInterval(0.5))
