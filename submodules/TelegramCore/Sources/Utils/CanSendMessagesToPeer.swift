import Foundation
import Postbox


// Incuding at least one Objective-C class in a swift file ensures that it doesn't get stripped by the linker
private final class LinkHelperClass: NSObject {
}

// Build 183 stored this bit in the flags of retained, read-only chats.
private func isLegacyRetainedExcludedChat(_ peer: EnginePeer) -> Bool {
    let retainedFlag: Int32 = 1 << 30
    switch peer {
    case let .channel(channel):
        return channel.participationStatus == .kicked && channel.flags.contains(TelegramChannelFlags(rawValue: retainedFlag))
    case let .legacyGroup(group):
        return group.membership == .Removed && group.flags.contains(TelegramGroupFlags(rawValue: retainedFlag))
    default:
        return false
    }
}

public func canSendMessagesToPeer(_ peer: EnginePeer, ignoreDefault: Bool = false) -> Bool {
    if isLegacyRetainedExcludedChat(peer) {
        return false
    }
    if case let .user(user) = peer, user.addressName == "replies" {
        return false
    }
    switch peer {
    case .user, .legacyGroup:
        return !peer.isDeleted
    case let .secretChat(secretChat):
        return secretChat.embeddedState == .active
    case let .channel(channel):
        return channel.hasPermission(.sendSomething, ignoreDefault: ignoreDefault)
    case .community:
        return false
    }
}

public func canSendReactionsToPeer(_ peer: EnginePeer, ignoreDefault: Bool = false) -> Bool {
    if isLegacyRetainedExcludedChat(peer) {
        return false
    }
    switch peer {
    case .user:
        return !peer.isDeleted
    case let .legacyGroup(group):
        switch group.role {
        case .creator, .admin:
            return !peer.isDeleted
        case .member:
            if let defaultBannedRights = group.defaultBannedRights, defaultBannedRights.flags.contains(.banSendReactions) && !ignoreDefault {
                return false
            }
            return !peer.isDeleted
        }
    case let .secretChat(secretChat):
        return secretChat.embeddedState == .active
    case let .channel(channel):
        return channel.hasBannedPermission(.banSendReactions, ignoreDefault: ignoreDefault) == nil
    case .community:
        return false
    }
}
