import Foundation

public func jerkgramNumericMentionPeerId(_ value: String) -> Int64? {
    var id = value.trimmingCharacters(in: .whitespacesAndNewlines)[...]
    if id.first == "@" { id.removeFirst() }
    if id.prefix(2).lowercased() == "id" { id.removeFirst(2) }
    guard !id.isEmpty, id.utf8.allSatisfy({ (48 ... 57).contains($0) }),
          let peer = Int64(id), (1 ... 0x7fff_ffff_ff).contains(peer) else { return nil }
    return peer
}
