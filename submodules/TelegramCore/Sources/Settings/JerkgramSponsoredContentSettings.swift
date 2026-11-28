import Postbox
import SwiftSignalKit

struct JerkgramSponsoredContentSettings: Codable, Equatable {
    static let key = applicationSpecificPreferencesKey(0x4a47)
    static let defaults = Self(hideSponsoredContent: false)

    let hideSponsoredContent: Bool

    static func decode(_ entry: PreferencesEntry?) -> Self {
        return entry?.get(Self.self) ?? self.defaults
    }

    static func read(transaction: Transaction) -> Self {
        return self.decode(transaction.getPreferencesEntry(key: self.key))
    }

    func includes(isSponsored: Bool) -> Bool {
        return !self.hideSponsoredContent || !isSponsored
    }
}

public func jerkgramHideSponsoredContent(account: Account) -> Signal<Bool, NoError> {
    guard !account.supplementary else {
        return .single(false)
    }
    let key = JerkgramSponsoredContentSettings.key
    return account.postbox.preferencesView(keys: [key])
    |> map { view in
        JerkgramSponsoredContentSettings.decode(view.values[key]).hideSponsoredContent
    }
    |> distinctUntilChanged
}

public func setJerkgramHideSponsoredContent(account: Account, enabled: Bool) -> Signal<Never, NoError> {
    guard !account.supplementary else {
        return .complete()
    }
    return account.postbox.transaction { transaction -> Void in
        guard let state = transaction.getState() as? AuthorizedAccountState,
              state.peerId == account.peerId,
              state.isTestingEnvironment == account.testingEnvironment else {
            return
        }
        transaction.updatePreferencesEntry(key: JerkgramSponsoredContentSettings.key, { _ in
            return enabled ? PreferencesEntry(JerkgramSponsoredContentSettings(hideSponsoredContent: true)) : nil
        })
    }
    |> ignoreValues
}
