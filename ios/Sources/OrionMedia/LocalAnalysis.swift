import Foundation
import AVFoundation
import Vision
import CoreGraphics

public struct SceneLabel: Codable, Sendable {
    public let label: String
    public let score: Float
}

public struct FrameText: Codable, Sendable {
    public let timestamp: Double
    public let text: String
    public let sceneLabels: [SceneLabel]
    public let sceneError: String?

    public init(timestamp: Double, text: String, sceneLabels: [SceneLabel] = [], sceneError: String? = nil) {
        self.timestamp = timestamp
        self.text = text
        self.sceneLabels = sceneLabels
        self.sceneError = sceneError
    }
}
public enum LocalAnalysis {
    public static func recognize(_ frame: MediaFrame) throws -> FrameText {
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        try VNImageRequestHandler(cgImage: frame.image, options: [:]).perform([request])
        let text = (request.results ?? []).prefix(200).compactMap {
            $0.topCandidates(1).first?.string
        }.joined(separator: "\n")
        let classifier = VNClassifyImageRequest()
        do {
            try VNImageRequestHandler(cgImage: frame.image, options: [:]).perform([classifier])
            let labels = (classifier.results ?? [])
                .filter { $0.confidence.isFinite && $0.confidence >= 0 && $0.confidence <= 1 }
                .prefix(5)
                .map { SceneLabel(label: String($0.identifier.prefix(120)), score: $0.confidence) }
            return FrameText(timestamp: frame.timestamp, text: String(text.prefix(16000)),
                             sceneLabels: labels)
        } catch {
            return FrameText(timestamp: frame.timestamp, text: String(text.prefix(16000)),
                             sceneError: "Klasyfikacja obrazu nie powiodła się dla tej klatki.")
        }
    }
    public static func audio(_ source: URL, destination: URL) async throws {
        _ = try await MediaEngine.inspect(source)
        guard destination.isFileURL, !FileManager.default.fileExists(atPath: destination.path)
        else { throw MediaError.invalidInput }
        let asset = try MediaEngine.localAsset(source)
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
