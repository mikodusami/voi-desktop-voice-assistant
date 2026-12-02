// Location permission, only if you want it.
//
// What it is used for today: macOS hides the Wi-Fi network's name from apps without it. Voi
// never asks by itself, never asks macOS where you are, and stores and sends nothing.

import AppKit
import CoreLocation

@MainActor
final class LocationPermission: NSObject, @preconcurrency CLLocationManagerDelegate {
    private let manager = CLLocationManager()
    private let changed: () -> Void

    init(changed: @escaping () -> Void) {
        self.changed = changed
        super.init()
        manager.delegate = self
    }

    var label: String {
        switch manager.authorizationStatus {
        case .authorizedAlways, .authorizedWhenInUse: "Location: Allowed (shows Wi-Fi name)"
        case .denied, .restricted: "Location: Off. Open Settings..."
        default: "Allow Location to Show Wi-Fi Name..."
        }
    }

    /// Asks the first time. After that only System Settings can change the answer.
    func choose() {
        if manager.authorizationStatus == .notDetermined {
            manager.requestWhenInUseAuthorization()
        } else if let settings = URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_LocationServices") {
            NSWorkspace.shared.open(settings)
        }
    }

    func locationManagerDidChangeAuthorization(_ manager: CLLocationManager) { changed() }
}
