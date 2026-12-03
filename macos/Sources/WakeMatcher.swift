// Finds the wake phrase in what Apple's on-device recogniser wrote down.
//
// Python sends the phrase as a list of words, each with its accepted mishearings, such as
// [["hey"], ["voi", "voy", "boy"]]. Apple thinks "Voi" is "boy". Apple is wrong, but
// Apple is consistent, so we play along.

import Foundation

struct HeardWord {
    let text: String
    /// When the word ended, in seconds of audio, if the recogniser said so.
    let end: Double?
    var start: Double?
}

struct WakeMatcher {
    let words: [Set<String>]

    /// Returns nil for a phrase that would match everything, such as an empty one.
    init?(_ lists: [[String]]) {
        words = lists.map { Set($0.map { $0.lowercased() }) }
        if words.isEmpty || words.contains(where: \.isEmpty) { return nil }
    }

    static func clean(_ text: String) -> String {
        text.lowercased().trimmingCharacters(in: .punctuationCharacters.union(.whitespacesAndNewlines))
    }

    /// Returns the last word of the first complete phrase.
    func find(in heard: [HeardWord]) -> HeardWord? {
        let spoken = heard.filter { !Self.clean($0.text).isEmpty }
        guard spoken.count >= words.count else { return nil }
        for first in 0...(spoken.count - words.count) {
            let matches = words.indices.allSatisfy {
                words[$0].contains(Self.clean(spoken[first + $0].text))
            }
            if matches { return spoken[first + words.count - 1] }
        }
        return nil
    }
}
