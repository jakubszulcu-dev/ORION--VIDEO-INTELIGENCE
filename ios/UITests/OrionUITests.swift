import XCTest

final class OrionUITests: XCTestCase {
    func testMainScreenAndSpeechToggle() throws {
        let app = XCUIApplication()
        app.launch()
        let choose = app.buttons["Wybierz film"]
        XCTAssertTrue(choose.waitForExistence(timeout: 30), "The file selection button should be visible")
        let speech = app.switches["Rozpoznawaj mowę na urządzeniu"]
        XCTAssertTrue(speech.waitForExistence(timeout: 10), "The offline speech switch should be visible")
        let before = try XCTUnwrap(speech.value as? String)
        speech.tap()
        let after = try XCTUnwrap(speech.value as? String)
        XCTAssertNotEqual(before, after, "The speech switch should respond to a tap")
    }
}
