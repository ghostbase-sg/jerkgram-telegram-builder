import XCTest
@testable import StorageUsageScreen

final class StorageUsagePresentationTests: XCTestCase {
    func testPeerSelectionMirrorsIndividualExceptionsInsideOther() {
        var selection = StorageSelectionBytes<String>()
        selection.include("photos", bytes: 100)
        selection.exclude("photos", bytes: 70)
        selection.include("files", bytes: 10)
        XCTAssertEqual(selection.total, 40)
        var group = StorageCategoryGroup()
        group.add(bytes: 80, selectedBytes: selection["files"])
        group.add(bytes: 20, selectedBytes: selection["music"])
        let display = group.display(overview: false, chartBytes: selection.total)
        XCTAssertEqual(display.bytes, 10)
        XCTAssertEqual(display.fraction, 0.25)
        selection.exclude("photos", bytes: 80)
        XCTAssertEqual(selection.total, 10)
        XCTAssertEqual(selection["photos"], 0)
    }

    func testOnlyEngineCompletionCanReachOneHundred() {
        let operation = StorageClearProgress()
        XCTAssertTrue(operation.advance(to: StorageClearProgress.visiblePercent(0.55)))
        XCTAssertFalse(operation.advance(to: StorageClearProgress.visiblePercent(0.551)))
        XCTAssertFalse(operation.advance(to: 100))
        XCTAssertTrue(operation.advance(to: StorageClearProgress.visiblePercent(1)))
        XCTAssertEqual(operation.percent, 99)
        XCTAssertTrue(operation.finishEngineWork())
        XCTAssertFalse(operation.advance(to: 50))
    }

    func testOtherUsesVisibleBytesInsteadOfSummingFractions() {
        var group = StorageCategoryGroup()
        group.add(bytes: 1, selected: true)
        group.add(bytes: 7, selected: true)
        group.add(bytes: 9, selected: false)
        let partial = group.display(overview: false, chartBytes: 10)
        XCTAssertEqual(partial.bytes, 8)
        XCTAssertEqual(StorageUsagePresentation.percentage(partial.fraction, decimalSeparator: ","), "80%")
        let overview = group.display(overview: true, chartBytes: 20)
        XCTAssertEqual(overview.bytes, 17)
        XCTAssertEqual(overview.fraction, 0.85)
    }

    func testUncheckedGroupRetainsAvailableSizeWithoutContributingToSelection() {
        var group = StorageCategoryGroup()
        XCTAssertEqual(group.display(overview: true, chartBytes: 0).fraction, 0)
        group.add(bytes: 42, selected: false)
        let unchecked = group.display(overview: false, chartBytes: 2)
        XCTAssertEqual(unchecked.bytes, 42)
        XCTAssertEqual(unchecked.fraction, 0)
        XCTAssertEqual(group.display(overview: true, chartBytes: 42).fraction, 1)
    }

    func testLegendWrapsWithoutTruncatingPercentageToFitTheSize() {
        XCTAssertEqual(StorageUsagePresentation.legendLayout(width: 224, fraction: 50, size: 70), .inline)
        XCTAssertEqual(StorageUsagePresentation.legendLayout(width: 223, fraction: 50, size: 70), .detailsBelow)
        XCTAssertEqual(StorageUsagePresentation.legendLayout(width: 124, fraction: 50, size: 70), .detailsBelow)
        XCTAssertEqual(StorageUsagePresentation.legendLayout(width: 123, fraction: 50, size: 70), .separateLines)
        XCTAssertEqual(StorageUsagePresentation.legendLayout(width: 70, fraction: 0, size: 70), .detailsBelow)
    }

    func testFractionBoundariesAndSeparators() {
        for separator in [".", ",", "٫"] {
            XCTAssertEqual(StorageUsagePresentation.percentageNumber(0.125, decimalSeparator: separator), "12\(separator)5")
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
