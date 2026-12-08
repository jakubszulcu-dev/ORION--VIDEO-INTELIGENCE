import XCTest
@testable import OrionMedia

final class MediaEngineTests: XCTestCase {
    func testRemoteInputRejected() async {
        do {
            _ = try await MediaEngine.inspect(URL(string: "https://example.com/video.mp4")!)
            XCTFail("Remote input must be rejected")
        } catch MediaError.invalidInput {
        } catch {
            XCTFail("Unexpected error: \(error)")
        }
    }

    func testInvalidIntervalRejected() async {
        do {
            try await MediaEngine.frames(URL(fileURLWithPath: "/missing"), interval: 0) { _ in }
            XCTFail("Invalid interval must be rejected")
        } catch MediaError.invalidParameters {
        } catch {
            XCTFail("Unexpected error: \(error)")
        }
    }
}
