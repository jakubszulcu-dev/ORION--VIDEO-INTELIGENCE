import XCTest
@testable import OrionMedia

final class TranscriptFormatterTests: XCTestCase {
    func testGroupsAdjacentWordsButPreservesPauseAndTimes() {
        let words = [
            SpokenSegment(start: 1, end: 1.2, text: "Cześć"),
            SpokenSegment(start: 1.3, end: 1.8, text: "Jakubie."),
            SpokenSegment(start: 4, end: 4.5, text: "Dalej")
        ]
        XCTAssertEqual(TranscriptFormatter.phrases(words), [
            SpokenPhrase(start: 1, end: 1.8, text: "Cześć Jakubie."),
            SpokenPhrase(start: 4, end: 4.5, text: "Dalej")
        ])
    }

    func testLongTextIsSplitWithoutDroppingWords() {
        let words = (0..<40).map { SpokenSegment(start: Double($0), end: Double($0) + 0.1, text: "word\($0)") }
        let phrases = TranscriptFormatter.phrases(words)
        XCTAssertGreaterThan(phrases.count, 1)
        XCTAssertEqual(phrases.map(\.text).joined(separator: " "),
                       words.map(\.text).joined(separator: " "))
    }
}
