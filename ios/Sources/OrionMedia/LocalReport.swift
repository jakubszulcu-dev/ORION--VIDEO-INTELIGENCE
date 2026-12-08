import Foundation

public struct LocalReport: Codable, Sendable {
    public let duration: Double
    public let width: Int
    public let height: Int
    public let frames: [FrameText]
    // Spread a fixed frame budget across the complete video, including long inputs.
    static func samplingInterval(for duration: Double) -> Double {
        max(10, duration / 60)
    }

    public static func analyze(_ url: URL) async throws -> LocalReport {
        let info = try await MediaEngine.inspect(url)
        var evidence: [FrameText] = []
        try await MediaEngine.frames(url, interval: samplingInterval(for: info.duration), limit: 60) { frame in
            try Task.checkCancellation()
            evidence.append(try LocalAnalysis.recognize(frame))
        }
        return LocalReport(duration: info.duration, width: info.width,
                           height: info.height, frames: evidence)
    }
}

public extension LocalReport {
    /// A user-initiated export of the local OCR evidence, not a full video analysis.
    var shareText: String {
        var lines = [
            "ORION — tekst rozpoznany na klatkach",
            "Zakres: OCR z wybranych klatek; brak transkrypcji i pełnej analizy filmu.",
            String(format: "Długość: %.1f s", duration),
            "Rozdzielczość: \(width) × \(height)",
            ""
        ]
        for frame in frames {
            let time = String(format: "%.1f s", frame.timestamp)
            lines.append("[\(time)]")
            lines.append(frame.text.isEmpty ? "Nie wykryto tekstu" : frame.text)
            lines.append("")
        }
        return lines.joined(separator: "\n")
    }
}
