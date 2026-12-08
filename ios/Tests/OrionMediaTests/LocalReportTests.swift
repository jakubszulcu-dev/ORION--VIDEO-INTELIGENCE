import XCTest
@testable import OrionMedia

final class LocalReportTests: XCTestCase {
    func testFrameBudgetCoversLongVideos() {
        XCTAssertEqual(LocalReport.samplingInterval(for: 60), 10)
        XCTAssertEqual(LocalReport.samplingInterval(for: 1200), 20)
        XCTAssertEqual(LocalReport.samplingInterval(for: 21600), 360)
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
