// The big red button, for when Voi should stop and may not be listening.
//
// Pressing it starts a second copy of this app that does one thing: write "STOP" into Voi's
// database, where Voi looks four times a second. It is a separate program because this app
// quits when Python falls silent, and STOP must not fall silent with it.
//
// It can only press the button. Letting work start again needs `voi emergency-reset` in the
// terminal, where somebody has to mean it.

import Foundation
import SQLite3

/// Writes the latch, and tears up every approval that is still open. Returns whether it is
/// really on the disk. If somebody holds the database, it keeps trying for `patience`.
func engageLatch(at path: String, patience: TimeInterval = 60) -> Bool {
    let deadline = Date().addingTimeInterval(patience)
    repeat {
        if writeLatch(at: path) { return true }
        Thread.sleep(forTimeInterval: 0.2)
    } while Date() < deadline
    return false
}

private func writeLatch(at path: String) -> Bool {
    var database: OpaquePointer?
    defer { sqlite3_close_v2(database) }
    // Never creates a database: a latch that Voi does not look at would be a lie.
    guard sqlite3_open_v2(path, &database, SQLITE_OPEN_READWRITE | SQLITE_OPEN_NOFOLLOW, nil) == SQLITE_OK else { return false }
    sqlite3_busy_timeout(database, 2000)
    let now = ISO8601DateFormatter().string(from: Date()).replacingOccurrences(of: "Z", with: "+00:00")
    // `now` is made here and holds only digits and signs, so it cannot break out.
    let orders = """
        PRAGMA synchronous = FULL;
        BEGIN IMMEDIATE;
        INSERT OR REPLACE INTO emergency_latch (id, engaged, changed_at) VALUES (1, 1, '\(now)');
        UPDATE confirmations SET open = 0 WHERE open = 1;
        INSERT INTO audit_log (occurred_at, action, decision, reason)
            VALUES ('\(now)', 'emergency.engaged', 'deny', 'local request');
        COMMIT;
        """
    return sqlite3_exec(database, orders, nil, nil, nil) == SQLITE_OK
}

/// What is known about stopping, and the words for it. Only Python can say that everything
/// has stopped, because only Python can prove it.
struct Stopping: Equatable {
    var pressed: Date?
    /// Whether the second copy managed to write. Nil while it is still trying.
    var written: Bool?
    /// Reported by Python.
    var engaged = false
    var running = 0

    static let patience = 5.0

    var isOn: Bool { pressed != nil || engaged }

    func words(at now: Date) -> String? {
        if engaged {
            return running > 0 ? "Stopping, \(running) not yet proved stopped" : "Stopped. New work is blocked"
        }
        guard let pressed else { return nil }
        if written == false { return "STOP could not be saved. In a terminal: voi emergency-stop" }
        if now.timeIntervalSince(pressed) < Self.patience { return "Stopping" }
        return written == true ? "New work is blocked, but Voi does not answer" : "Still trying to save STOP"
    }

    /// Takes over a report. "Not engaged" only counts as "it was reset" once Python has seen it on.
    mutating func take(engaged new: Bool, running count: Int) {
        if engaged && !new {
            pressed = nil
            written = nil
        }
        engaged = new
        running = count
    }
}

/// Starts the second copy, and says later whether it managed to write.
func pressStop(database: String, done: @escaping @Sendable (Bool) -> Void) {
    guard let program = Bundle.main.executableURL else { return done(false) }
    let helper = Process()
    helper.executableURL = program
    helper.arguments = ["--engage-stop", database]
    helper.terminationHandler = { done($0.terminationStatus == 0) }
    do { try helper.run() } catch { done(false) }
}
