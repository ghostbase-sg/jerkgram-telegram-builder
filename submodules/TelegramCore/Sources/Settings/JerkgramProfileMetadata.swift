import Postbox

// This snapshot only affects profile presentation. Telegram user data and RPCs are unchanged.
public struct JerkgramProfileDisplaySettings: Equatable {
    public let showInformation: Bool
    public let showIdentifiers: Bool
    public let showDatacenter: Bool
    public let showRegistration: Bool
    public let hideOwnPhone: Bool

    public init(_ settings: JerkgramPrivacySettings?, hidePhoneWhileInactive: Bool = false) {
        self.showInformation = settings?[.showProfileInformation] == true
        self.showIdentifiers = self.showInformation && settings?[.showProfileIdentifiers] == true
        self.showDatacenter = self.showInformation && settings?[.showProfileDatacenter] == true
        self.showRegistration = self.showInformation && settings?[.showProfileRegistration] == true
        self.hideOwnPhone = settings?[.hideOwnPhone] ?? hidePhoneWhileInactive
    }
}

public enum JerkgramProfileMetadata {
    // Match Build 183's displayed and copied identifier for public peer kinds.
    // Secret chat, community and unsupported namespaces have local/internal IDs here.
    public static func displayIdentifier(_ peerId: PeerId) -> String? {
        let id = peerId.id._internalGetInt64Value()
        guard id > 0 else { return nil }
        switch peerId.namespace {
        case Namespaces.Peer.CloudUser, Namespaces.Peer.CloudGroup:
            return String(id)
        case Namespaces.Peer.CloudChannel:
            return "-100" + String(id)
        default:
            return nil
        }
    }

    // These are Build 183's empirical samples from lastochkin-group/telegram-account-age-estimator.
    // The reported interval is an estimate within the observations' range.
    private static let anchors: [(peerId: Int64, year: Int)] = [
        (2_768_409, 2013), (7_679_610, 2013), (11_538_514, 2014),
        (15_835_244, 2014), (23_646_077, 2014), (38_015_510, 2014),
        (44_634_663, 2014), (46_145_305, 2014), (54_845_238, 2014),
        (63_263_518, 2014), (101_260_938, 2015), (101_323_197, 2015),
        (103_151_531, 2015), (103_258_382, 2015), (109_393_468, 2015),
        (111_220_210, 2015), (112_594_714, 2015), (116_812_045, 2015),
        (122_600_695, 2015), (124_872_445, 2015), (125_828_524, 2015),
        (130_029_930, 2015), (133_909_606, 2015), (143_445_125, 2015),
        (148_670_295, 2016), (152_079_341, 2016), (157_242_073, 2015),
        (171_295_414, 2016), (181_783_990, 2016), (222_021_233, 2016),
        (225_034_354, 2016), (278_941_742, 2016), (285_253_072, 2016),
        (294_851_037, 2016), (297_621_225, 2016), (328_594_461, 2016),
        (337_808_429, 2017), (341_546_272, 2017), (352_940_995, 2017),
        (369_669_043, 2017), (400_169_472, 2017), (805_158_066, 2019),
        (1_974_255_900, 2021), (5_520_018_289, 2024)
    ]

    public static func estimatedYears(peerId: Int64) -> ClosedRange<Int>? {
        guard let first = self.anchors.first, let last = self.anchors.last,
              peerId >= first.peerId, peerId <= last.peerId else {
            return nil
        }
        var lower = 0
        var upper = self.anchors.count - 1
        while lower < upper {
            let middle = lower + (upper - lower) / 2
            if self.anchors[middle].peerId < peerId {
                lower = middle + 1
            } else {
                upper = middle
            }
        }
        let next = self.anchors[lower]
        if next.peerId == peerId { return next.year...next.year }
        let previous = self.anchors[lower - 1]
        return min(previous.year, next.year)...max(previous.year, next.year)
    }

    public static func reportedMonth(_ value: String, currentYear: Int) -> (month: Int, year: Int)? {
        let parts = value.split(separator: ".", maxSplits: 2, omittingEmptySubsequences: false)
        guard parts.count == 2, let month = Int(parts[0]), let year = Int(parts[1]),
              (1...12).contains(month), year >= 2013, year <= currentYear else {
            return nil
        }
        return (month, year)
    }
}

public enum JerkgramProfileMaterialMode: Equatable {
    case live
    case preblurred
}

public struct JerkgramMaterialEnvironment: Equatable {
    public let lowPower: Bool
    public let reduceTransparency: Bool

    public init(lowPower: Bool, reduceTransparency: Bool) {
        self.lowPower = lowPower
        self.reduceTransparency = reduceTransparency
    }
}

public struct JerkgramProfileBackdropPolicy: Equatable {
    public let wantsAvatarMaterial: Bool

    public init(_ settings: JerkgramPrivacySettings?) {
        self.wantsAvatarMaterial = settings?[.mediaGlass] == true && settings?[.profileAvatarBackdrop] == true
    }

    public func materialMode(screenActive: Bool, environment: JerkgramMaterialEnvironment?, nativeCover: Bool) -> JerkgramProfileMaterialMode? {
        guard self.wantsAvatarMaterial, screenActive, !nativeCover, let environment, !environment.reduceTransparency else { return nil }
        return environment.lowPower ? .preblurred : .live
    }
}
