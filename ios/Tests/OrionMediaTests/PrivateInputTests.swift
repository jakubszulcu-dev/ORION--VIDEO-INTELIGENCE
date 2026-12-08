import XCTest
@testable import OrionMedia

final class PrivateInputTests: XCTestCase {
    func testCleanupRemovesOnlyOrionDirectoriesAndDoesNotFollowSymlinks() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let outside = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: false)
        try FileManager.default.createDirectory(at: outside, withIntermediateDirectories: false)
        defer {
            try? FileManager.default.removeItem(at: root)
            try? FileManager.default.removeItem(at: outside)
        }
        let abandoned = root.appendingPathComponent("orion-" + UUID().uuidString)
        let unrelated = root.appendingPathComponent("keep-this")
        let similar = root.appendingPathComponent("orion-not-a-uuid")
        let link = root.appendingPathComponent("orion-" + UUID().uuidString)
        try FileManager.default.createDirectory(at: abandoned, withIntermediateDirectories: false)
        try FileManager.default.createDirectory(at: unrelated, withIntermediateDirectories: false)
        try FileManager.default.createDirectory(at: similar, withIntermediateDirectories: false)
        try FileManager.default.createSymbolicLink(at: link, withDestinationURL: outside)
        try Data("private".utf8).write(to: abandoned.appendingPathComponent("staged.mov"))
        let removed = try PrivateInput.removeAbandonedDirectories(in: root)
        XCTAssertEqual(removed, 1)
        XCTAssertFalse(FileManager.default.fileExists(atPath: abandoned.path))
        XCTAssertTrue(FileManager.default.fileExists(atPath: unrelated.path))
        XCTAssertTrue(FileManager.default.fileExists(atPath: similar.path))
        XCTAssertTrue(FileManager.default.fileExists(atPath: outside.path))
        XCTAssertTrue(FileManager.default.fileExists(atPath: link.path))
    }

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
