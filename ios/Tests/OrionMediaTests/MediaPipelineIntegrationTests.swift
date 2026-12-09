import XCTest
import AVFoundation
import CoreVideo
@testable import OrionMedia

final class MediaPipelineIntegrationTests: XCTestCase {
    func testGeneratedVideoCanBeInspectedAndSampled() async throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: root) }
        let video = root.appendingPathComponent("synthetic.mov")
        let writer = try AVAssetWriter(outputURL: video, fileType: .mov)
        let input = AVAssetWriterInput(mediaType: .video, outputSettings: [
            AVVideoCodecKey: AVVideoCodecType.h264,
            AVVideoWidthKey: 128,
            AVVideoHeightKey: 128
        ])
        input.expectsMediaDataInRealTime = false
        let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input,
            sourcePixelBufferAttributes: [
                kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32ARGB,
                kCVPixelBufferWidthKey as String: 128,
                kCVPixelBufferHeightKey as String: 128
            ])
        guard writer.canAdd(input) else { throw FixtureError.writerUnavailable }
        writer.add(input)
        guard writer.startWriting() else { throw (writer.error as Error?) ?? FixtureError.writerUnavailable }
        writer.startSession(atSourceTime: .zero)

        var buffer: CVPixelBuffer?
        let status = CVPixelBufferCreate(kCFAllocatorDefault, 128, 128,
                                         kCVPixelFormatType_32ARGB, nil, &buffer)
        guard status == kCVReturnSuccess, let buffer else { throw FixtureError.bufferUnavailable }
        CVPixelBufferLockBaseAddress(buffer, [])
        if let base = CVPixelBufferGetBaseAddress(buffer) {
            memset(base, 0x7f, CVPixelBufferGetBytesPerRow(buffer) * CVPixelBufferGetHeight(buffer))
        }
        CVPixelBufferUnlockBaseAddress(buffer, [])

        for second in 0..<3 {
            var attempts = 0
            while !input.isReadyForMoreMediaData && attempts < 500 {
                try await Task.sleep(nanoseconds: 10_000_000)
                attempts += 1
            }
            guard input.isReadyForMoreMediaData,
                  adaptor.append(buffer, withPresentationTime: CMTime(value: Int64(second), timescale: 1)) else {
                writer.cancelWriting()
                throw (writer.error as Error?) ?? FixtureError.writerUnavailable
            }
        }
        input.markAsFinished()
        writer.endSession(atSourceTime: CMTime(value: 3, timescale: 1))
        await withCheckedContinuation { (continuation: CheckedContinuation<Void, Never>) in
            writer.finishWriting { continuation.resume() }
        }
        guard writer.status == .completed else { throw (writer.error as Error?) ?? FixtureError.writerUnavailable }

        let metadata = try await MediaEngine.inspect(video)
        XCTAssertEqual(metadata.width, 128)
        XCTAssertEqual(metadata.height, 128)
        XCTAssertGreaterThan(metadata.duration, 2)
        var timestamps: [Double] = []
        let progress = ProgressRecorder()
        try await MediaEngine.frames(video, interval: 1, limit: 3, onProgress: { done, total in
            await progress.record(done, total)
        }) { frame in
            timestamps.append(frame.timestamp)
        }
        XCTAssertEqual(timestamps.count, 3)
        let progressValues = await progress.snapshot()
        XCTAssertEqual(progressValues, ["1/3", "2/3", "3/3"])
        for (index, time) in timestamps.enumerated() {
            XCTAssertEqual(time, Double(index), accuracy: 0.2)
        }
        let report = try await LocalReport.analyze(video)
        XCTAssertEqual(report.width, 128)
        XCTAssertEqual(report.height, 128)
        XCTAssertEqual(report.frames.count, 1)
        XCTAssertEqual(report.frames[0].timestamp, 0, accuracy: 0.2)
        XCTAssertNil(report.transcript)
        XCTAssertTrue(report.shareText.contains("brak transkrypcji"))

        do {
            try await LocalAnalysis.audio(video, destination: root.appendingPathComponent("audio.m4a"))
            XCTFail("Video without an audio track must not yield an audio file")
        } catch MediaError.invalidInput {
            XCTAssertFalse(FileManager.default.fileExists(atPath: root.appendingPathComponent("audio.m4a").path))
        }
    }

    private actor ProgressRecorder {
        private var values: [String] = []
        func record(_ done: Int, _ total: Int) { values.append("\(done)/\(total)") }
        func snapshot() -> [String] { values }
    }

    private enum FixtureError: Error { case writerUnavailable, bufferUnavailable }
}
