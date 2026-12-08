import Foundation
import AVFoundation
import Speech

public struct SpokenSegment: Codable, Sendable, Equatable {
    public let start: Double
    public let end: Double
    public let text: String
}

public enum OfflineSpeechError: LocalizedError {
    case permissionDenied, unavailable, noAudio, exportFailed, recognitionTimedOut
    case invalidAudioRange, tooManySegments

    public var errorDescription: String? {
        switch self {
        case .permissionDenied: return "Brak zgody na rozpoznawanie mowy."
        case .unavailable: return "Rozpoznawanie mowy na urządzeniu nie jest dostępne dla wybranego języka."
        case .noAudio: return "Film nie zawiera obsługiwanej ścieżki audio."
        case .exportFailed: return "Nie udało się przygotować pełnego fragmentu audio."
        case .recognitionTimedOut: return "Przekroczono czas rozpoznawania mowy."
        case .invalidAudioRange: return "Nieprawidłowy zakres czasowy ścieżki audio."
        case .tooManySegments: return "Przekroczono limit segmentów transkrypcji."
        }
    }
}

struct SpeechChunk: Equatable {
    let start: Double
    let duration: Double
}

enum SpeechChunkPlan {
    static func make(start: Double, duration: Double) throws -> [SpeechChunk] {
        guard start.isFinite, start >= 0, duration.isFinite, duration > 0,
              duration <= 21600 else { throw OfflineSpeechError.invalidAudioRange }
        var result: [SpeechChunk] = []
        var offset = 0.0
        while offset < duration {
            let length = min(45, duration - offset)
            result.append(SpeechChunk(start: start + offset, duration: length))
            offset += length
        }
        return result
    }
}

// One operation owns its task and continuation. Cancellation and callbacks race
// through the same lock so the continuation is resumed exactly once.
private final class SpeechRecognitionOperation: @unchecked Sendable {
    private let lock = NSLock()
    private var continuation: CheckedContinuation<[SpokenSegment], Error>?
    private var recognitionTask: SFSpeechRecognitionTask?
    private var finished = false

    func run(recognizer: SFSpeechRecognizer, request: SFSpeechURLRecognitionRequest,
             chunk: SpeechChunk) async throws -> [SpokenSegment] {
        try await withTaskCancellationHandler {
            try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<[SpokenSegment], Error>) in
                lock.lock()
                if finished {
                    lock.unlock()
                    continuation.resume(throwing: CancellationError())
                    return
                }
                self.continuation = continuation
                lock.unlock()

                let task = recognizer.recognitionTask(with: request) { [self] result, error in
                    if let result, result.isFinal {
                        let words = result.bestTranscription.segments.compactMap { segment -> SpokenSegment? in
                            let timestamp = segment.timestamp
                            let length = segment.duration
                            guard timestamp.isFinite, length.isFinite, timestamp >= 0,
                                  timestamp <= chunk.duration, length >= 0 else { return nil }
                            let text = String(segment.substring.prefix(1000))
                            guard !text.isEmpty else { return nil }
                            return SpokenSegment(start: chunk.start + timestamp,
                                end: chunk.start + min(chunk.duration, timestamp + length), text: text)
                        }
                        finish(.success(words))
                    } else if let error {
                        finish(.failure(error))
                    }
                }
                lock.lock()
                if finished {
                    lock.unlock()
                    task.cancel()
                } else {
                    recognitionTask = task
                    lock.unlock()
                }
            }
        } onCancel: {
            self.cancel()
        }
    }

    private func finish(_ result: Result<[SpokenSegment], Error>) {
        lock.lock()
        guard !finished else { lock.unlock(); return }
        finished = true
        let waiting = continuation
        continuation = nil
        recognitionTask = nil
        lock.unlock()
        waiting?.resume(with: result)
    }

    private func cancel() {
        lock.lock()
        guard !finished else { lock.unlock(); return }
        finished = true
        let waiting = continuation
        let running = recognitionTask
        continuation = nil
        recognitionTask = nil
        lock.unlock()
        running?.cancel()
        waiting?.resume(throwing: CancellationError())
    }
}

public enum OfflineSpeech {
    /// Export a bounded audio interval without overwriting an existing file.
    /// Delete any partial output after failure or cancellation.
    static func exportChunk(from asset: AVAsset, chunk: SpeechChunk, to output: URL) async throws {
        try Task.checkCancellation()
        guard output.isFileURL, output.pathExtension == "m4a",
              !FileManager.default.fileExists(atPath: output.path) else {
            throw OfflineSpeechError.exportFailed
        }
        var completed = false
        defer { if !completed { try? FileManager.default.removeItem(at: output) } }
        guard let exporter = AVAssetExportSession(asset: asset, presetName: AVAssetExportPresetAppleM4A) else {
            throw OfflineSpeechError.exportFailed
        }
        exporter.outputURL = output
        exporter.outputFileType = .m4a
        exporter.fileLengthLimit = 100 * 1024 * 1024
        exporter.timeRange = CMTimeRange(start: CMTime(seconds: chunk.start, preferredTimescale: 600),
            duration: CMTime(seconds: chunk.duration, preferredTimescale: 600))
        await withTaskCancellationHandler {
            await exporter.export()
        } onCancel: {
            exporter.cancelExport()
        }
        try Task.checkCancellation()
        guard exporter.status == .completed else { throw OfflineSpeechError.exportFailed }
        let exportedDuration = try await MediaEngine.localAsset(output).load(.duration).seconds
        guard exportedDuration.isFinite, exportedDuration >= max(0, chunk.duration - 0.5) else {
            throw OfflineSpeechError.exportFailed
        }
        completed = true
    }

    /// Recognizes only on-device. Returns word timestamps relative to the original video.
    /// Temporary files must be inside the caller's private, per-run directory.
    public static func transcribe(_ url: URL, language: String, temporaryDirectory: URL,
                                  onProgress: (@Sendable (Int, Int) async -> Void)? = nil) async throws -> [SpokenSegment] {
        _ = try await MediaEngine.inspect(url)
        guard temporaryDirectory.isFileURL,
              let recognizer = SFSpeechRecognizer(locale: Locale(identifier: language)),
              recognizer.supportsOnDeviceRecognition else { throw OfflineSpeechError.unavailable }

        let asset = try MediaEngine.localAsset(url)
        guard let track = try await asset.loadTracks(withMediaType: .audio).first else {
            throw OfflineSpeechError.noAudio
        }
        let range = try await track.load(.timeRange)
        let videoDuration = try await asset.load(.duration).seconds
        let start = max(0, range.start.seconds)
        let end = min(videoDuration, CMTimeRangeGetEnd(range).seconds)
        let chunks = try SpeechChunkPlan.make(start: start, duration: end - start)

        let permission = await withCheckedContinuation { continuation in
            SFSpeechRecognizer.requestAuthorization { continuation.resume(returning: $0) }
        }
        try Task.checkCancellation()
        guard permission == .authorized else { throw OfflineSpeechError.permissionDenied }

        var words: [SpokenSegment] = []
        for (index, chunk) in chunks.enumerated() {
            try Task.checkCancellation()
            guard recognizer.supportsOnDeviceRecognition, recognizer.isAvailable else {
                throw OfflineSpeechError.unavailable
            }
            let audioFile = temporaryDirectory.appendingPathComponent(UUID().uuidString).appendingPathExtension("m4a")
            defer { try? FileManager.default.removeItem(at: audioFile) }
            try await exportChunk(from: asset, chunk: chunk, to: audioFile)
            let request = SFSpeechURLRecognitionRequest(url: audioFile)
            request.requiresOnDeviceRecognition = true
            request.shouldReportPartialResults = false
            let operation = SpeechRecognitionOperation()
            let recognized = try await withThrowingTaskGroup(of: [SpokenSegment].self) { group in
                group.addTask { try await operation.run(recognizer: recognizer, request: request, chunk: chunk) }
                group.addTask {
                    try await Task.sleep(nanoseconds: 90_000_000_000)
                    throw OfflineSpeechError.recognitionTimedOut
                }
                defer { group.cancelAll() }
                guard let first = try await group.next() else { throw OfflineSpeechError.recognitionTimedOut }
                return first
            }
            guard words.count + recognized.count <= 100_000 else { throw OfflineSpeechError.tooManySegments }
            words.append(contentsOf: recognized)
            try? FileManager.default.removeItem(at: audioFile)
            await onProgress?(index + 1, chunks.count)
        }
        return words
    }
}
