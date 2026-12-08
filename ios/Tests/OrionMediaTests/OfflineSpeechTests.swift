import XCTest
@testable import OrionMedia

final class OfflineSpeechTests: XCTestCase {
    func testChunksCoverWholeAudioWithoutGapsIncludingNonzeroStart() throws {
        let chunks = try SpeechChunkPlan.make(start: 2, duration: 91)
        XCTAssertEqual(chunks, [SpeechChunk(start: 2, duration: 45),
                                SpeechChunk(start: 47, duration: 45),
                                SpeechChunk(start: 92, duration: 1)])
    }

    func testInvalidAudioRangesAreRejected() {
        XCTAssertThrowsError(try SpeechChunkPlan.make(start: 0, duration: 0))
        XCTAssertThrowsError(try SpeechChunkPlan.make(start: -1, duration: 1))
        XCTAssertThrowsError(try SpeechChunkPlan.make(start: 0, duration: .infinity))
        XCTAssertThrowsError(try SpeechChunkPlan.make(start: 0, duration: 21601))
    }
}
