import XCTest
@testable import OrionMedia

final class ReportStoreTests: XCTestCase {
    func testLatestReportPersistsAndCanBeDeleted() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let file = root.appendingPathComponent("latest.json")
        let word = SpokenSegment(start: 2, end: 2.5, text: "test")
        let input = LocalReport(duration: 5, width: 100, height: 100, frames: [],
                                transcript: [word], transcriptLanguage: "pl-PL")
        try ReportStore.save(input, at: file)
        let restored = try XCTUnwrap(ReportStore.load(at: file))
        XCTAssertEqual(restored.transcript?.first?.text, "test")
        XCTAssertEqual(restored.transcript?.first?.start, 2)
        try ReportStore.delete(at: file)
        XCTAssertNil(try ReportStore.load(at: file))
    }

    func testCorruptOrOversizedReportIsRejectedWithoutOverwrite() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: root) }
        let file = root.appendingPathComponent("latest.json")
        let invalid = Data("invalid".utf8)
        try invalid.write(to: file)
        XCTAssertThrowsError(try ReportStore.load(at: file))
        XCTAssertEqual(try Data(contentsOf: file), invalid)
        try Data(count: ReportStore.maximumBytes + 1).write(to: file)
        XCTAssertThrowsError(try ReportStore.load(at: file))
    }
}
