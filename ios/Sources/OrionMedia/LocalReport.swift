import Foundation

public struct LocalReport: Codable, Sendable {
    public let duration: Double
    public let width: Int
    public let height: Int
    public let frames: [FrameText]
    public let transcript: [SpokenSegment]?
    public let transcriptLanguage: String?
    public let transcriptionWarning: String?

    public init(duration: Double, width: Int, height: Int, frames: [FrameText],
                transcript: [SpokenSegment]? = nil, transcriptLanguage: String? = nil,
                transcriptionWarning: String? = nil) {
        self.duration = duration
        self.width = width
        self.height = height
        self.frames = frames
        self.transcript = transcript
        self.transcriptLanguage = transcriptLanguage
        self.transcriptionWarning = transcriptionWarning
    }

    // Spread a fixed frame budget across the complete video, including long inputs.
    static func samplingInterval(for duration: Double) -> Double {
        max(10, duration / 60)
    }

    public static func analyze(_ url: URL,
                               onProgress: (@Sendable (Int, Int) async -> Void)? = nil) async throws -> LocalReport {
        let info = try await MediaEngine.inspect(url)
        var evidence: [FrameText] = []
        try await MediaEngine.frames(url, interval: samplingInterval(for: info.duration), limit: 60, onProgress: onProgress) { frame in
            try Task.checkCancellation()
            evidence.append(try LocalAnalysis.recognize(frame))
        }
        return LocalReport(duration: info.duration, width: info.width,
                           height: info.height, frames: evidence)
    }

    public func withTranscript(_ transcript: [SpokenSegment], language: String) -> LocalReport {
        LocalReport(duration: duration, width: width, height: height, frames: frames,
                    transcript: transcript, transcriptLanguage: language)
    }

    public func withTranscriptionWarning(_ warning: String) -> LocalReport {
        LocalReport(duration: duration, width: width, height: height, frames: frames,
                    transcriptionWarning: warning)
    }

    /// User-initiated export; recognized text is evidence, not full scene interpretation.
    public var shareText: String {
        var lines = [
            "ORION — lokalne dane z filmu",
            "Zakres: OCR i sugerowane etykiety z wybranych klatek; etykiety mogą być błędne; brak pełnej interpretacji filmu.",
            String(format: "Długość: %.1f s", duration),
            "Rozdzielczość: \(width) × \(height)",
            ""
        ]
        if let transcript {
            lines.append("Transkrypcja lokalna (\(transcriptLanguage ?? "nieznany język")):")
            if transcript.isEmpty { lines.append("Nie otrzymano tekstu transkrypcji.") }
            for phrase in TranscriptFormatter.phrases(transcript) {
                lines.append(String(format: "[%.1f–%.1f s] ", phrase.start, phrase.end) + phrase.text)
            }
        } else {
            lines.append("brak transkrypcji")
            if let transcriptionWarning { lines.append("Powód: " + transcriptionWarning) }
        }
        lines.append("")
        lines.append("Tekst rozpoznany na wybranych klatkach:")
        for frame in frames {
            lines.append(String(format: "[%.1f s]", frame.timestamp))
            lines.append(frame.text.isEmpty ? "Nie wykryto tekstu" : frame.text)
            if !frame.sceneLabels.isEmpty {
                lines.append("Sugerowane etykiety obrazu (mogą być błędne):")
                for label in frame.sceneLabels {
                    lines.append(label.label + String(format: " — ocena %.2f", Double(label.score)))
                }
            }
            if let error = frame.sceneError { lines.append(error) }
            lines.append("")
        }
        return lines.joined(separator: "\n")
    }
}
