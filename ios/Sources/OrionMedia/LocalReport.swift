import Foundation

public struct LocalReport: Codable, Sendable {
    public let duration: Double
    public let width: Int
    public let height: Int
    public let frames: [FrameText]
    public static func analyze(_ url: URL) async throws -> LocalReport {
        let info = try await MediaEngine.inspect(url)
        var evidence: [FrameText] = []
        try await MediaEngine.frames(url, interval: 10, limit: 60) { frame in
            try Task.checkCancellation()
            evidence.append(try LocalAnalysis.recognize(frame))
        }
        return LocalReport(duration: info.duration, width: info.width,
                           height: info.height, frames: evidence)
    }
}
