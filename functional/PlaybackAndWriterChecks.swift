import Foundation
import Camera
import SwiftSignalKit

@main
struct PlaybackAndWriterChecks {
    static func main() {
        let suite = "JGGlassTests." + UUID().uuidString
        let defaults = UserDefaults(suiteName: suite)!
        defer { defaults.removePersistentDomain(forName: suite) }
        let a = JerkgramGlassPreference(accountPeerId: 1, defaults: defaults)
        var received: [Bool] = []
        let token = a.changes.start(next: {
            precondition(a.current == $0)
            received.append($0)
        })
        defaults.set(false, forKey: "jerkgram.Glass.Enabled")
        a.refresh()
        precondition(!a.current)
        defaults.set(1, forKey: "jerkgram.Settings.ActiveProjectionAccount.V176")
        a.refresh()
        precondition(a.current)
        a.setEnabled(false)
        a.setEnabled(false)
        let b = JerkgramGlassPreference(accountPeerId: 2, defaults: defaults)
        precondition(b.current && !JerkgramGlassPreference(accountPeerId: 1, defaults: defaults).current)
        defaults.set(true, forKey: "jerkgram.account.1.setting.jerkgram.Glass.Enabled")
        a.setEnabled(true)
        token.dispose()
        a.setEnabled(false)
        precondition(received == [true, false, true, false, true])
        precondition(!defaults.bool(forKey: "jerkgram.Glass.Enabled"))
        print("PASS profile preference restore, isolation, equality and disposal")

        for (rate, channels) in [(8000.0, 1), (16000, 1), (48000, 1), (96000, 2), (96000, 6), (Double.nan, 0)] {
            let format = CameraAudioWriterFormat(inputSampleRate: rate, inputChannelCount: channels)
            let first = CameraAudioEncoding(format: format, bitRate: 64000)
            precondition(first.startupRetries(hasBluetoothHFPInput: false).isEmpty)
            let retries = first.startupRetries(hasBluetoothHFPInput: true)
            precondition(retries.count == (format == .fallback ? 1 : 2))
            precondition(!retries.contains(first))
            precondition(retries.allSatisfy { $0.format?.channelCount == 1 && $0.format?.isInputFormat == false })
            precondition(retries[0].format?.sampleRate == format.sampleRate && retries[0].bitRate == 32000)
            if retries.count == 2 {
                precondition(retries[1] == CameraAudioEncoding(format: .fallback, bitRate: 64000))
            }
        }
        let unspecified = CameraAudioEncoding(format: nil, bitRate: 64000)
        precondition(unspecified.startupRetries(hasBluetoothHFPInput: true).first?.format == .fallback)
        print("PASS HFP bounded startup candidates and no retry on other routes")
    }
}
