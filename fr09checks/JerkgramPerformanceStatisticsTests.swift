#if DEBUG || JERKGRAM_PERF_AUDIT
import XCTest
@testable import SettingsUI

final class JerkgramPerformanceStatisticsTests: XCTestCase {
    func testProcessDeltaAndPeakMemory() {
        var stats = JerkgramPerformanceStatistics()
        XCTAssertNil(stats.maxCPUPercent)
        XCTAssertNil(stats.peakRSSBytes)
        stats.recordSample(time: 1.0, cpuSeconds: 100.0, peakRSS: 4096, delivered: 1.125)
        XCTAssertNil(stats.maxCPUPercent)
        stats.recordSample(time: 2.0, cpuSeconds: nil, peakRSS: nil, delivered: 2.5)
        stats.recordSample(time: 3.0, cpuSeconds: 103.0, peakRSS: 2048, delivered: 3.0)
        XCTAssertEqual(stats.maxCPUPercent, 150.0)
        XCTAssertEqual(stats.peakRSSBytes, 4096)
        XCTAssertEqual(stats.maxWait, 0.5)
    }

    func testRefreshIntervalsAreNotFrameCounts() {
        var stats = JerkgramPerformanceStatistics()
        stats.recordFrame(10)
        XCTAssertNil(stats.maxFrameInterval)
        for time in [10.125, 10.125, 10.0, 10.375, Double.nan] {
            stats.recordFrame(time)
        }
        XCTAssertEqual(stats.intervals, 2)
        XCTAssertEqual(stats.maxFrameInterval, 0.25)
        XCTAssertEqual(JerkgramPerformanceStatistics.limit, 600)
    }
}
#endif
