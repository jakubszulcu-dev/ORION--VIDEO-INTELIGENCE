import XCTest
@testable import OrionMedia

final class PrivateInputTests: XCTestCase {
    func testStageCopiesBytesToPrivateFile() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: root) }
        let source = root.appendingPathComponent("source.mov")
        let bytes = Data("synthetic video bytes".utf8)
        try bytes.write(to: source)
        let staged = try PrivateInput.stage(source, into: root)
        XCTAssertNotEqual(source, staged)
        XCTAssertEqual(try Data(contentsOf: staged), bytes)
        let permissions = try FileManager.default.attributesOfItem(atPath: staged.path)[.posixPermissions] as? NSNumber
        XCTAssertEqual(permissions?.intValue, 0o600)
    }

    func testEmptyInputFailsAndRemovesPartialCopy() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: root) }
        let source = root.appendingPathComponent("empty.mov")
        try Data().write(to: source)
        XCTAssertThrowsError(try PrivateInput.stage(source, into: root))
        XCTAssertEqual(try FileManager.default.contentsOfDirectory(atPath: root.path), ["empty.mov"])
    }

    func testSymlinkRejected() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: root) }
        let source = root.appendingPathComponent("source.mov")
        try Data("data".utf8).write(to: source)
        let link = root.appendingPathComponent("link.mov")
        try FileManager.default.createSymbolicLink(at: link, withDestinationURL: source)
        XCTAssertThrowsError(try PrivateInput.stage(link, into: root))
    }
}
