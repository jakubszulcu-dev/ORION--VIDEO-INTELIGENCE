import Foundation
import AVFoundation
import Vision
import CoreGraphics

public struct FrameText: Codable, Sendable {
    public let timestamp: Double
    public let text: String
}
public enum LocalAnalysis {
    public static func recognize(_ frame: MediaFrame) throws -> FrameText {
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        try VNImageRequestHandler(cgImage: frame.image, options: [:]).perform([request])
        let text = (request.results ?? []).prefix(200).compactMap {
            $0.topCandidates(1).first?.string
        }.joined(separator: "\n")
        return FrameText(timestamp: frame.timestamp, text: String(text.prefix(16000)))
    }
    public static func audio(_ source: URL, destination: URL) async throws {
        _ = try await MediaEngine.inspect(source)
        guard destination.isFileURL, !FileManager.default.fileExists(atPath: destination.path)
        else { throw MediaError.invalidInput }
        let asset = AVURLAsset(url: source)
        guard !(try await asset.loadTracks(withMediaType: .audio)).isEmpty,
              let session = AVAssetExportSession(asset: asset, presetName: AVAssetExportPresetAppleM4A)
        else { throw MediaError.invalidInput }
        session.outputURL = destination
        session.outputFileType = .m4a
        await withTaskCancellationHandler(operation: {
            await session.export()
        }, onCancel: { session.cancelExport() })
        guard session.status == .completed, !Task.isCancelled else {
            try? FileManager.default.removeItem(at: destination)
            throw session.error ?? MediaError.invalidInput
        }
    }
}
