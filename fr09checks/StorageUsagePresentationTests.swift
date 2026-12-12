import XCTest
@testable import StorageUsageScreen

final class StorageUsagePresentationTests: XCTestCase {
    func testFractionBoundariesAndSeparators() {
        for separator in [".", ",", "٫"] {
            XCTAssertEqual(StorageUsagePresentation.percentage(0, decimalSeparator: separator), "")
            XCTAssertEqual(StorageUsagePresentation.percentage(0.0009, decimalSeparator: separator), "<0\(separator)1%")
            XCTAssertEqual(StorageUsagePresentation.percentage(0.001, decimalSeparator: separator), "0\(separator)1%")
            XCTAssertEqual(StorageUsagePresentation.percentage(0.1259, decimalSeparator: separator), "12\(separator)5%")
            XCTAssertEqual(StorageUsagePresentation.percentage(0.25, decimalSeparator: separator), "25%")
            XCTAssertEqual(StorageUsagePresentation.percentage(1, decimalSeparator: separator), "100%")
        }
    }

    func testUnexpectedInputsCannotOverflowOrReportCompletion() {
        for share in [Double.nan, .infinity, -.infinity, -1.0] {
            XCTAssertEqual(StorageUsagePresentation.percentage(share, decimalSeparator: ","), "")
        }
        for progress in [Float.nan, .infinity, -.infinity, -1.0] {
            XCTAssertEqual(StorageUsagePresentation.progress(progress), 0.0)
        }
        XCTAssertEqual(StorageUsagePresentation.progress(0.125), 0.125)
        XCTAssertEqual(StorageUsagePresentation.progress(1.05), 1.0)
    }
}

extension StorageUsagePresentationTests {
    func testProgressUntilReadbackAndIndependentRetry() {
        let operation = StorageClearProgress()
        XCTAssertEqual(operation.percent, 0)
        XCTAssertTrue(operation.receive(0.5))
        for value in [Float.nan, .infinity, -1, 0, 0.1, 0.5, 0.509] {
            XCTAssertFalse(operation.receive(value))
        }
        XCTAssertEqual(operation.percent, 50)
        XCTAssertTrue(operation.receive(1))
        XCTAssertEqual(operation.percent, 99)
        XCTAssertTrue(operation.finishEngineWork())
        XCTAssertFalse(operation.finishEngineWork())
        let retry = StorageClearProgress()
        XCTAssertTrue(retry.receive(0.25))
        XCTAssertTrue(retry.finishEngineWork())
        XCTAssertFalse(retry.receive(0.99))
        XCTAssertEqual(retry.percent, 100)
    }

    func testEngineCompletionDoesNotRequireByteEvidence() {
        let operation = StorageClearProgress()
        XCTAssertTrue(operation.finishEngineWork())
        XCTAssertEqual(operation.percent, 100)
        XCTAssertFalse(operation.receive(0.7))
        XCTAssertFalse(operation.finishEngineWork())
        for russian in [true, false] {
            let refreshed = StorageClearProgress.notice(russian: russian, statsUpdated: true)
            let unavailable = StorageClearProgress.notice(russian: russian, statsUpdated: false)
            XCTAssertNotEqual(refreshed, unavailable)
            XCTAssertFalse(refreshed.contains(where: { $0.isNumber }))
        }
    }
}
