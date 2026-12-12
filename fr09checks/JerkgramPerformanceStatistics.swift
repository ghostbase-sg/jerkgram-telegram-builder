#if DEBUG || JERKGRAM_PERF_AUDIT
import Foundation

/// A fixed-size aggregate. No frame history, route names or operation payloads.
struct JerkgramPerformanceStatistics: Equatable {
    static let limit: Double = 600
    private var previousCPU: Double?
    private var previousTime: Double?
    private var previousFrame: Double?
    private(set) var maxCPUPercent: Double?
    private(set) var peakRSSBytes: Int64?
    private(set) var maxWait: Double?
    private(set) var maxFrameInterval: Double?
    private(set) var intervals = 0

    mutating func recordSample(time: Double, cpuSeconds: Double?, peakRSS: Int64?, delivered: Double) {
        if let cpuSeconds, cpuSeconds.isFinite, cpuSeconds >= 0 {
            if let previousCPU, let previousTime, time > previousTime, cpuSeconds >= previousCPU {
                let percent = (cpuSeconds - previousCPU) * 100.0 / (time - previousTime)
                if percent.isFinite {
                    self.maxCPUPercent = max(self.maxCPUPercent ?? 0, percent)
                }
            }
            self.previousCPU = cpuSeconds
            self.previousTime = time
        }
        if let peakRSS, peakRSS > 0 {
            self.peakRSSBytes = max(self.peakRSSBytes ?? 0, peakRSS)
        }
        if delivered >= time {
            self.maxWait = max(self.maxWait ?? 0, delivered - time)
        }
    }

    mutating func recordFrame(_ timestamp: Double) {
        guard timestamp.isFinite else { return }
        if let previousFrame {
            guard timestamp > previousFrame else { return }
            self.maxFrameInterval = max(self.maxFrameInterval ?? 0, timestamp - previousFrame)
            self.intervals += 1
        }
        self.previousFrame = timestamp
    }
}
#endif
