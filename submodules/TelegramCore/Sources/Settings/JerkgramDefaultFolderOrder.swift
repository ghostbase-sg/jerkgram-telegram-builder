import Foundation
import Postbox

struct JerkgramDefaultFolderOrder: Encodable, Equatable {
    // Preserve the Build 183 preference key and Codable representation.
    static let key: ValueBoxKey = {
        let key = ValueBoxKey(length: 4)
        key.setInt32(0, value: 0x4A470001)
        return key
    }()

    let ids: [Int32]
    init(ids: [Int32]) { self.ids = JerkgramFolderOrder.bounded(ids) }
    private struct Payload: Decodable {
        let ids: [Int32]
    }

    static func read(_ entry: PreferencesEntry?) -> Self? {
        guard let entry, self.hasBoundedPayload(entry.data), let payload = entry.get(Payload.self) else {
            return nil
        }
        return Self(ids: payload.ids)
    }

    private static func hasBoundedPayload(_ data: Data) -> Bool {
        // Build 183 and Next write one Postbox object under "_" with one Int32 array "ids".
        // Check the whole envelope before Postbox copies the object or allocates its array.
        let headerSize = 20
        let expectedObjectKey: [UInt8] = [1, 0x5f, 5]
        let expectedArrayKey: [UInt8] = [3, 0x69, 0x64, 0x73, 6]
        guard data.count >= headerSize,
              data.count <= headerSize + JerkgramFolderOrder.maximumStoredIDs * MemoryLayout<Int32>.size else {
            return false
        }
        return data.withUnsafeBytes { bytes in
            guard bytes.prefix(3).elementsEqual(expectedObjectKey),
                  bytes[11..<16].elementsEqual(expectedArrayKey) else {
                return false
            }
            let length = Int(Int32(littleEndian: bytes.loadUnaligned(fromByteOffset: 7, as: Int32.self)))
            let count = Int(Int32(littleEndian: bytes.loadUnaligned(fromByteOffset: 16, as: Int32.self)))
            return length == bytes.count - 11 && count >= 0 && count <= JerkgramFolderOrder.maximumStoredIDs
                && bytes.count == headerSize + count * MemoryLayout<Int32>.size
        }
    }
}
