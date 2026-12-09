import XCTest
@testable import OrionMedia

final class LocalReportTests: XCTestCase {
    func testFrameBudgetCoversLongVideos() {
        XCTAssertEqual(LocalReport.samplingInterval(for: 60), 10)
        XCTAssertEqual(LocalReport.samplingInterval(for: 1200), 20)
        XCTAssertEqual(LocalReport.samplingInterval(for: 21600), 360)
    }

    func testReportPreservesTranscriptTimesAndWarning() {
        let original = LocalReport(duration: 20, width: 100, height: 100, frames: [])
        let word = SpokenSegment(start: 3, end: 3.5, text: "Słowo")
        let withSpeech = original.withTranscript([word], language: "pl-PL")
        XCTAssertTrue(withSpeech.shareText.contains("[3.0–3.5 s] Słowo"))
        XCTAssertTrue(withSpeech.shareText.contains("pl-PL"))
        XCTAssertNil(withSpeech.transcriptionWarning)
        let failed = original.withTranscriptionWarning("Brak wsparcia")
        XCTAssertTrue(failed.shareText.contains("brak transkrypcji"))
        XCTAssertTrue(failed.shareText.contains("Brak wsparcia"))
        XCTAssertNil(failed.transcript)
    }

    func testImageLabelsAreMarkedAsUncertainEvidence() {
        let frame = FrameText(timestamp: 5, text: "", sceneLabels: [SceneLabel(label: "dog", score: 0.6)])
        let report = LocalReport(duration: 10, width: 100, height: 100, frames: [frame])
        XCTAssertTrue(report.shareText.contains("[5.0 s]"))
        XCTAssertTrue(report.shareText.contains("dog"))
        XCTAssertTrue(report.shareText.contains("mogą być błędne"))
    }

    func testSharedTextContainsEvidenceTimestampsAndScope() {
        let report = LocalReport(duration: 12.5, width: 1920, height: 1080,
                                 frames: [FrameText(timestamp: 4.0, text: "Przykładowy napis"),
                                          FrameText(timestamp: 8.0, text: "")])
        XCTAssertTrue(report.shareText.contains("Przykładowy napis"))
        XCTAssertTrue(report.shareText.contains("[4.0 s]"))
        XCTAssertTrue(report.shareText.contains("Nie wykryto tekstu"))
        XCTAssertTrue(report.shareText.contains("brak transkrypcji"))
    }
}
