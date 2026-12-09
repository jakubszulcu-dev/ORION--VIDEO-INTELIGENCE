import Foundation

public struct SpokenPhrase: Sendable, Equatable {
    public let start: Double
    public let end: Double
    public let text: String
}

public enum TranscriptFormatter {
    /// Groups adjacent recognized words without inventing timestamps or speakers.
    public static func phrases(_ words: [SpokenSegment]) -> [SpokenPhrase] {
        var result: [SpokenPhrase] = []
        var current = ""
        var start = 0.0
        var end = 0.0

        for word in words {
            let text = word.text.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !text.isEmpty else { continue }
            let shouldBreak = !current.isEmpty && (
                word.start < start ||
                word.start - end > 1.5 ||
                word.end - start > 15 ||
                current.count + text.count + 1 > 200
            )
            if shouldBreak {
                result.append(SpokenPhrase(start: start, end: end, text: current))
                current = ""
            }
            if current.isEmpty {
                start = word.start
                end = word.end
                current = text
            } else {
                current += " " + text
                end = max(end, word.end)
            }
        }
        if !current.isEmpty {
            result.append(SpokenPhrase(start: start, end: end, text: current))
        }
        return result
    }
}
