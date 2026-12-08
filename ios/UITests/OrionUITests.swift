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
        XCTAssertTrue(before == "0" || before == "1", "Expected a binary switch value")
        let changed = before == "1" ? "0" : "1"

        // A SwiftUI switch accessibility element may cover the entire row;
        // tap the control at the trailing edge rather than the row's label.
        speech.coordinate(withNormalizedOffset: CGVector(dx: 0.9, dy: 0.5)).tap()
        let switched = expectation(for: NSPredicate(format: "value == %@", changed),
                                   evaluatedWith: speech)
        wait(for: [switched], timeout: 15)

        speech.coordinate(withNormalizedOffset: CGVector(dx: 0.9, dy: 0.5)).tap()
        let restored = expectation(for: NSPredicate(format: "value == %@", before),
                                   evaluatedWith: speech)
        wait(for: [restored], timeout: 15)
    }
}
