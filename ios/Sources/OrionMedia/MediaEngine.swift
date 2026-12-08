import Foundation
import AVFoundation
import CoreGraphics

public enum MediaError: Error {
    case invalidInput, invalidDuration, noVideo, invalidDimensions, invalidParameters
}
public struct MediaMetadata: Sendable {
    public let duration: Double
    public let width: Int
    public let height: Int
}
public struct MediaFrame {
    public let timestamp: Double
    public let image: CGImage
}
public enum MediaEngine {
    /// Restrict external media references for every asset created from local input.
    static func localAsset(_ url: URL) throws -> AVURLAsset {
        guard url.isFileURL else { throw MediaError.invalidInput }
        return AVURLAsset(url: url, options: [
            AVURLAssetReferenceRestrictionsKey: NSNumber(value: AVAssetReferenceRestrictions.forbidAll.rawValue)
        ])
    }

    public static func inspect(_ url: URL) async throws -> MediaMetadata {
        guard url.isFileURL else { throw MediaError.invalidInput }
        let values = try url.resourceValues(forKeys: [.isRegularFileKey, .fileSizeKey])
        guard values.isRegularFile == true, let size = values.fileSize,
              size > 0, size <= 2_147_483_648 else { throw MediaError.invalidInput }
        let asset = try localAsset(url)
        let duration = try await asset.load(.duration).seconds
        guard duration.isFinite, duration > 0, duration <= 21600 else {
            throw MediaError.invalidDuration
        }
        let tracks = try await asset.loadTracks(withMediaType: .video)
        guard let track = tracks.first else { throw MediaError.noVideo }
        for item in tracks {
            let dimensions = try await item.load(.naturalSize)
            guard dimensions.width.isFinite, dimensions.height.isFinite,
                  dimensions.width > 0, dimensions.height > 0,
                  dimensions.width * dimensions.height <= 33_177_600 else {
                throw MediaError.invalidDimensions
            }
        }
        let dimensions = try await track.load(.naturalSize)
        return MediaMetadata(duration: duration, width: Int(dimensions.width), height: Int(dimensions.height))
    }

    public static func frames(
        _ url: URL, interval: Double = 10, limit: Int = 120,
        onProgress: (@Sendable (Int, Int) async -> Void)? = nil,
        consume: (MediaFrame) async throws -> Void
    ) async throws {
        guard interval.isFinite, interval >= 0.1, interval <= 21600,
              (1...120).contains(limit) else { throw MediaError.invalidParameters }
        let metadata = try await inspect(url)
        let generator = AVAssetImageGenerator(asset: try localAsset(url))
        // Default tolerances may return the same distant keyframe for many
        // requests. Decode near the requested time and still record actualTime.
        generator.requestedTimeToleranceBefore = .zero
        generator.requestedTimeToleranceAfter = .zero
        generator.appliesPreferredTrackTransform = true
        generator.maximumSize = CGSize(width: 1280, height: 1280)
        defer { generator.cancelAllCGImageGeneration() }
        let count = min(limit, Int(ceil(metadata.duration / interval)))
        for index in 0..<count {
            try Task.checkCancellation()
            let requested = CMTime(seconds: Double(index) * interval, preferredTimescale: 600)
            let result = try await generator.image(at: requested)
            try Task.checkCancellation()
            try await consume(MediaFrame(timestamp: result.actualTime.seconds, image: result.image))
            await onProgress?(index + 1, count)
        }
    }
}
