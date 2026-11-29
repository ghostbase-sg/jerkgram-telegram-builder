import Foundation
import Postbox
import SwiftSignalKit

public enum JerkgramVisualCurrency: Equatable {
    case stars
    case gram

    var legacyDomain: String {
        switch self {
        case .stars: return "Stars"
        case .gram: return "Gram"
        }
    }
}

public struct JerkgramVisualBalances: Codable, Equatable {
    public struct Override: Codable, Equatable {
        public var enabled: Bool
        public var amount: String
    }

    fileprivate static let key = applicationSpecificPreferencesKey(0x4a4b)
    public var stars = Override(enabled: false, amount: "0")
    public var gram = Override(enabled: false, amount: "0")

    public subscript(currency: JerkgramVisualCurrency) -> Override {
        get { return currency == .stars ? self.stars : self.gram }
        set {
            switch currency {
            case .stars: self.stars = newValue
            case .gram: self.gram = newValue
            }
        }
    }

    public var displayedStars: StarsAmount? {
        guard self.stars.enabled, let amount = JerkgramVisualAmount.parse(self.stars.amount) else { return nil }
        return StarsAmount(value: amount.whole, nanos: amount.nanos)
    }

    public var displayedGram: Int64? {
        return self.gram.enabled ? JerkgramVisualAmount.parse(self.gram.amount)?.gramNanos : nil
    }

    fileprivate static func read(_ transaction: Transaction) -> Self {
        return transaction.getPreferencesEntry(key: Self.key)?.get(Self.self) ?? Self()
    }

    fileprivate static func write(_ transaction: Transaction, _ settings: Self) {
        transaction.updatePreferencesEntry(key: Self.key, { _ in PreferencesEntry(settings) })
    }

    static func bootstrap(transaction: Transaction, peerId: PeerId, testing: Bool, supplementary: Bool) {
        guard !supplementary, transaction.getPreferencesEntry(key: Self.key) == nil else { return }
        var settings = Self()
        if !testing {
            for currency in [JerkgramVisualCurrency.stars, .gram] {
                let prefix = "jerkgram.account.\(peerId.toInt64()).setting.jerkgram.\(currency.legacyDomain).LocalBalance."
                let raw = UserDefaults.standard.object(forKey: prefix + "Amount")
                let text = (raw as? String) ?? (raw as? NSNumber)?.stringValue ?? "0"
                let amount = JerkgramVisualAmount.parse(text)
                if let amount, currency != .gram || amount.gramNanos != nil {
                    settings[currency] = Override(enabled: UserDefaults.standard.bool(forKey: prefix + "Enabled"), amount: amount.canonical)
                }
            }
        }
        self.write(transaction, settings)
    }
}

public extension Account {
    var jerkgramVisualBalances: Signal<JerkgramVisualBalances, NoError> {
        guard !self.supplementary else { return .single(JerkgramVisualBalances()) }
        let view = self.postbox.preferencesView(keys: [JerkgramVisualBalances.key])
        let active = self.jerkgramPrivacySettings |> map { $0 != nil } |> distinctUntilChanged
        return active
        |> mapToSignal { enabled -> Signal<JerkgramVisualBalances, NoError> in
            guard enabled else { return .single(JerkgramVisualBalances()) }
            return view |> map { $0.values[JerkgramVisualBalances.key]?.get(JerkgramVisualBalances.self) ?? JerkgramVisualBalances() }
        }
        |> distinctUntilChanged
    }

    func setJerkgramVisualBalance(_ currency: JerkgramVisualCurrency, enabled: Bool, text: String) -> Signal<Never, NoError> {
        guard !self.supplementary, let amount = JerkgramVisualAmount.parse(text),
              currency != .gram || amount.gramNanos != nil else { return .complete() }
        return self.postbox.transaction { transaction -> Void in
            guard self.jerkgramPrivacy.snapshot != nil,
                  let state = transaction.getState() as? AuthorizedAccountState,
                  state.peerId == self.peerId, state.isTestingEnvironment == self.testingEnvironment else { return }
            var settings = JerkgramVisualBalances.read(transaction)
            let next = JerkgramVisualBalances.Override(enabled: enabled, amount: amount.canonical)
            guard settings[currency] != next else { return }
            settings[currency] = next
            JerkgramVisualBalances.write(transaction, settings)
        }
        |> ignoreValues
    }
}
