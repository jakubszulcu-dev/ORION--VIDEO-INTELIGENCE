import XCTest
import AVFoundation
@testable import OrionMedia

final class OfflineSpeechTests: XCTestCase {
    func testChunksCoverWholeAudioWithoutGapsIncludingNonzeroStart() throws {
        let chunks = try SpeechChunkPlan.make(start: 2, duration: 91)
        XCTAssertEqual(chunks, [SpeechChunk(start: 2, duration: 45),
                                SpeechChunk(start: 47, duration: 45),
                                SpeechChunk(start: 92, duration: 1)])
    }

    func testRealAudioChunkExportAndExistingFileProtection() async throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: root) }
        let source = root.appendingPathComponent("synthetic.caf")
        let format = try XCTUnwrap(AVAudioFormat(standardFormatWithSampleRate: 16000, channels: 1))
        let buffer = try XCTUnwrap(AVAudioPCMBuffer(pcmFormat: format, frameCapacity: 32000))
        buffer.frameLength = 32000
        let samples = try XCTUnwrap(buffer.floatChannelData?[0])
        samples.initialize(repeating: 0, count: 32000)
        do {
            let writer = try AVAudioFile(forWriting: source, settings: format.settings)
            try writer.write(from: buffer)
        }
        let asset = AVURLAsset(url: source)
        let output = root.appendingPathComponent("clip.m4a")
        try await OfflineSpeech.exportChunk(from: asset, chunk: SpeechChunk(start: 0, duration: 1), to: output)
        let duration = try await AVURLAsset(url: output).load(.duration).seconds
        XCTAssertGreaterThan(duration, 0.8)
        XCTAssertLessThan(duration, 1.2)

        let existing = root.appendingPathComponent("existing.m4a")
        let sentinel = Data("keep".utf8)
        try sentinel.write(to: existing)
        do {
            try await OfflineSpeech.exportChunk(from: asset, chunk: SpeechChunk(start: 0, duration: 1), to: existing)
            XCTFail("An existing file must not be overwritten")
        } catch {
            XCTAssertEqual(try Data(contentsOf: existing), sentinel)
        }
    }

    func testInvalidAudioRangesAreRejected() {
        XCTAssertThrowsError(try SpeechChunkPlan.make(start: 0, duration: 0))
        XCTAssertThrowsError(try SpeechChunkPlan.make(start: -1, duration: 1))
        XCTAssertThrowsError(try SpeechChunkPlan.make(start: 0, duration: .infinity))
        XCTAssertThrowsError(try SpeechChunkPlan.make(start: 0, duration: 21601))
    }
}
