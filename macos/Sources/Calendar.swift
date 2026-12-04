// The calendar: when you are busy, and adding or removing Voi's own events.
//
// Only when Python asks, and Python asks only when you ask for free time or a booking.
// Busy times leave this app as start and end, never as titles, places or people.
// Voi adds an event only after your click on its exact words and times (Python checks
// that), and marks it with a link starting with "voi:". It removes only events with that
// mark, so it can undo its own bookings and nothing else. It never changes your events.

import EventKit
import Foundation

final class CalendarDesk: @unchecked Sendable {
    private let store = EKEventStore()
    /// One question at a time, in order.
    private let queue = DispatchQueue(label: "voi.calendar")
    private static let mark = "voi"
    /// As many as Python accepts; a thousand pairs fit well inside one message.
    private static let mostBusy = 1000

    /// Answers one message from Python with `["type": "answer", ...]`.
    func handle(_ message: [String: Any], reply: @escaping @Sendable ([String: Any]) -> Void) {
        let id = message["id"] as? Int ?? 0
        let kind = message["type"] as? String ?? ""
        let copy = Message(message)
        Task {
            let answer: [String: Any]
            if let problem = await self.access() {
                answer = ["problem": problem]
            } else {
                answer = await withCheckedContinuation { done in
                    queue.async { done.resume(returning: self.answer(kind, copy)) }
                }
            }
            reply(["type": "answer", "id": id, "answer": answer])
        }
    }

    /// `nil` once Voi may read and write events; otherwise a reason to show.
    private func access() async -> String? {
        switch EKEventStore.authorizationStatus(for: .event) {
        case .fullAccess:
            return nil
        case .notDetermined:
            let granted = (try? await store.requestFullAccessToEvents()) ?? false
            return granted ? nil : Self.refused
        default:
            return Self.refused
        }
    }

    private static let refused =
        "Voi may not use the calendar. Allow it in System Settings > Privacy & Security > Calendars."

    private func answer(_ kind: String, _ message: Message) -> [String: Any] {
        switch kind {
        case "calendar_busy": return busy(message)
        case "calendar_add": return add(message)
        case "calendar_remove": return remove(message)
        default: return ["problem": "Unknown calendar question."]
        }
    }

    /// Start and end of everything that makes you unavailable, in seconds since 1970.
    private func busy(_ message: Message) -> [String: Any] {
        guard let from = message.date("from"), let until = message.date("until"), until > from else {
            return ["problem": "The calendar question was not clear."]
        }
        let found = store.events(matching: store.predicateForEvents(withStart: from, end: until, calendars: nil))
        let busy = found.filter(isBusy).map { [$0.startDate.timeIntervalSince1970, $0.endDate.timeIntervalSince1970] }
        // Too many is said, not cut: a cut list would look free where it is not.
        guard busy.count <= Self.mostBusy else { return ["problem": "The calendar has too many events in that time."] }
        return ["busy": busy]
    }

    /// Free time, cancelled events and invitations you declined do not count.
    private func isBusy(_ event: EKEvent) -> Bool {
        guard event.availability != .free, event.status != .canceled else { return false }
        let yours = event.attendees?.first { $0.isCurrentUser }
        return yours?.participantStatus != .declined
    }

    private func add(_ message: Message) -> [String: Any] {
        guard let title = message.text("title", limit: 200), !title.isEmpty,
              let start = message.date("start"), let end = message.date("end"), end > start,
              let notes = message.text("notes", limit: 2000)
        else { return ["problem": "The event was not clear."] }
        guard let calendar = store.defaultCalendarForNewEvents else {
            return ["problem": "There is no calendar for new events. Choose one in Calendar's settings."]
        }
        let event = EKEvent(eventStore: store)
        event.calendar = calendar
        event.title = title
        event.startDate = start
        event.endDate = end
        event.notes = notes.isEmpty ? nil : notes
        event.url = URL(string: "\(Self.mark)://event/\(UUID().uuidString)")
        do {
            try store.save(event, span: .thisEvent, commit: true)
        } catch {
            return ["problem": "The calendar did not take the event."]
        }
        return ["event": event.calendarItemIdentifier]
    }

    private func remove(_ message: Message) -> [String: Any] {
        guard let id = message.text("event", limit: 200), !id.isEmpty,
              let event = store.calendarItem(withIdentifier: id) as? EKEvent
        else { return ["problem": "That event is no longer in the calendar."] }
        guard event.url?.scheme == Self.mark else { return ["problem": "Voi did not make that event."] }
        do {
            try store.remove(event, span: .thisEvent, commit: true)
        } catch {
            return ["problem": "The calendar did not remove the event."]
        }
        return ["removed": true]
    }
}

/// The parts of a message the calendar reads, copied so that they can change threads.
struct Message: @unchecked Sendable {
    private let values: [String: Any]

    init(_ values: [String: Any]) { self.values = values }

    /// A number, or `nil` if the value is missing or not a number.
    func double(_ key: String) -> Double? {
        values[key] as? Double
    }

    /// A time given as seconds since 1970, within any real calendar.
    func date(_ key: String) -> Date? {
        guard let seconds = double(key), seconds.isFinite, abs(seconds) < 1e11 else { return nil }
        return Date(timeIntervalSince1970: seconds)
    }

    /// Text, at most `limit` characters, or `nil` if it is missing or too long.
    func text(_ key: String, limit: Int) -> String? {
        guard let text = values[key] as? String, text.count <= limit else { return nil }
        return text
    }
}
