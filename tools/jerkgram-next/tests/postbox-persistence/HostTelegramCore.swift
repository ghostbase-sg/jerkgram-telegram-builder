import Postbox

// The production storage extension uses the owning type only as a namespace.
final class JerkgramAccountPrivacy {}

struct Account {
    let id: AccountRecordId
    let peerId: PeerId
    let testingEnvironment: Bool
}

public struct StarsAmount {
    let value: Int64
    let nanos: Int32
}
