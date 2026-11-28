import Postbox
import SwiftSignalKit

extension JerkgramSponsoredContentSettings {
    static let key = applicationSpecificPreferencesKey(0x4a47)

    static func decode(_ entry: PreferencesEntry?) -> Self {
        return entry?.get(Self.self) ?? self.defaults
    }

    static func read(transaction: Transaction) -> Self {
        return self.decode(transaction.getPreferencesEntry(key: self.key))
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
