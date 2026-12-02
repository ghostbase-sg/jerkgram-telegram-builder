import Foundation

// The host opens no SQLite database. Transaction boundaries keep only the bytes
// written by the production PreferencesEntry codec, then reopen them for reads.
public final class Transaction {
    private var preferences: [ValueBoxKey: Data]

    public init(preferences: [ValueBoxKey: Data]) {
        self.preferences = preferences
    }

    public func getPreferencesEntry(key: ValueBoxKey) -> PreferencesEntry? {
        return self.preferences[key].map(PreferencesEntry.init(data:))
    }

    public func updatePreferencesEntry(key: ValueBoxKey, _ update: (PreferencesEntry?) -> PreferencesEntry?) {
        self.preferences[key] = update(self.getPreferencesEntry(key: key))?.data
    }

    public func hostSnapshot() -> [ValueBoxKey: Data] {
        return self.preferences
    }
}

public struct MediaResourceId {}

func postboxLog(_ message: String) {
    print(message)
}
