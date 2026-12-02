import Foundation
import AccountContext
import TelegramCore
import TelegramPresentationData
import TelegramStringFormatting

private enum JerkgramProfileMetadataRow: Hashable {
    case mutualContact
    case identifier
    case datacenter
    case registration
}

func jerkgramProfileMetadataItems(peer: EnginePeer, cachedData: EngineCachedPeerData?, context: AccountContext,
                                  presentationData: PresentationData, interaction: PeerInfoInteraction,
                                  settings: JerkgramProfileDisplaySettings) -> [PeerInfoScreenItem] {
    let russian = presentationData.strings.baseLanguageCode.lowercased().hasPrefix("ru")
    var rows: [PeerInfoScreenItem] = []
    func append(_ id: JerkgramProfileMetadataRow, _ label: String, _ value: String, copy: Bool = true) {
        rows.append(PeerInfoScreenLabeledValueItem(id: id, label: label, text: value, textColor: .primary, action: nil,
            longTapAction: copy ? { sourceNode in
                interaction.openPeerInfoContextMenu(.copyValue(value), sourceNode, nil)
            } : nil,
            requestLayout: { _ in interaction.requestLayout(false) }))
    }

    if case let .user(user) = peer, user.id != context.account.peerId, user.botInfo == nil, user.flags.contains(.mutualContact) {
        append(.mutualContact, russian ? "Контакт" : "Contact", russian ? "Взаимный контакт" : "Mutual Contact", copy: false)
    }
    if settings.showIdentifiers {
        let id = String(peer.id.id._internalGetInt64Value())
        if case .channel = peer {
            append(.identifier, "Telegram ID", "-100" + id)
        } else {
            append(.identifier, "Telegram ID", id)
        }
    }
    if settings.showDatacenter, let photo = peer.smallProfileImage,
       let resource = photo.resource as? CloudPeerPhotoSizeMediaResource {
        let id = resource.datacenterId
        let country: String?
        switch id {
        case 1, 3: country = russian ? "США" : "USA"
        case 2, 4: country = russian ? "Нидерланды" : "Netherlands"
        case 5: country = russian ? "Сингапур" : "Singapore"
        default: country = nil
        }
        // This is the avatar storage region.
        append(.datacenter, "DC", country.map { "\(id) · \($0)" } ?? String(id))
    }
    if settings.showRegistration, case let .user(user) = peer, user.botInfo == nil, !user.isDeleted {
        if let raw = (cachedData as? CachedUserData)?.peerStatusSettings?.registrationDate,
           let reported = JerkgramProfileMetadata.reportedMonth(raw, currentYear: Calendar(identifier: .gregorian).component(.year, from: Date())) {
            let month = stringForMonth(strings: presentationData.strings, month: Int32(reported.month - 1), ofYear: Int32(reported.year - 1900))
            append(.registration, russian ? "Дата регистрации" : "Registration Date", month)
        } else if let estimate = JerkgramProfileMetadata.estimatedYears(peerId: user.id.id._internalGetInt64Value()) {
            let years = estimate.lowerBound == estimate.upperBound ? "≈ \(estimate.lowerBound)" : "≈ \(estimate.lowerBound)–\(estimate.upperBound)"
            append(.registration, russian ? "Регистрация (оценка по ID)" : "Registration (ID estimate)", years)
        }
    }
    return rows
}
