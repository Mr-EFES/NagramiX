import Foundation

private enum Namespaces {
    enum Peer { static let SecretChat = 5 }
    enum Message { static let Cloud = 0 }
}
private struct PeerId: Hashable { let namespace: Int; var isVerificationCodes = false }
private struct MessageId { let peerId: PeerId; var namespace = Namespaces.Message.Cloud }
private struct Peer { var isCopyProtectionEnabled = false }
private protocol MessageAttribute {}
private struct AutoremoveTimeoutMessageAttribute: MessageAttribute {}
private struct AutoclearTimeoutMessageAttribute: MessageAttribute {}
private struct EphemeralMessageAttribute: MessageAttribute {}
private struct EphemeralOutgoingMessageAttribute: MessageAttribute {}
private struct NagramiXArchivedMessageAttribute: MessageAttribute {}
private protocol Media {}
private struct Image: Media {}
private struct TelegramMediaExpiredContent: Media {}
private struct TelegramMediaAction: Media {}
private struct TelegramMediaPaidContent: Media {}
private struct StoreMessage {
    enum Flag { case CopyProtected }
    var flags: Set<Flag> = []
    var attributes: [MessageAttribute] = []
    var media: [Media] = [Image()]
}
private struct EngineRawMessage {
    let id: MessageId
    let peers: [PeerId: Peer]
    var flags: Set<StoreMessage.Flag> = []
    var attributes: [MessageAttribute] = []
    var media: [Media] = [Image()]
    var containsSecretMedia = false
    var isSelfExpiring = false
    var minAutoremoveOrClearTimeout: Int32?
}
private struct LegacyRecord: Decodable {
    let originalViewOnce: Bool?
    let sourceWasTemporary: Bool?
    let temporary: Bool?
    let viewOnceReplay: Bool?
    let mediaExpiredAt: Int?
    // PROVENANCE
}
private struct NagramiXArchivedResourceFile: Codable { let fileName: String }
private final class Index {
    private(set) var keys: Set<String> = []
    func swap(_ files: [String: NagramiXArchivedResourceFile]) -> Set<String> {
        let old = keys
        keys = Set(files.keys)
        return old
    }
}
private struct MediaStore {
    let directory: String
    let files = Index()
    func existingPath(_ file: NagramiXArchivedResourceFile) -> String? {
        let path = URL(fileURLWithPath: directory).appendingPathComponent(file.fileName).path
        return FileManager.default.fileExists(atPath: path) ? path : nil
    }
    // MEDIA_INDEX
}

@main private enum Checks {
    // IDENTIFIER
    // CONTENT
    // MESSAGE
    // PROCESSING

    static func main() throws {
        let peer = PeerId(namespace: 1)
        let id = MessageId(peerId: peer)
        let peers = [peer: Peer()]
        precondition(nagramiXCanProcessOrdinaryMessage(EngineRawMessage(id: id, peers: peers)))
        precondition(!nagramiXCanProcessOrdinaryMessage(EngineRawMessage(id: id, peers: [:])))
        precondition(!nagramiXCanProcessOrdinaryMessage(EngineRawMessage(id: id, peers: [peer: Peer(isCopyProtectionEnabled: true)])))
        precondition(!nagramiXCanProcessOrdinaryMessage(EngineRawMessage(id: id, peers: peers, flags: [.CopyProtected])))
        precondition(!nagramiXCanProcessOrdinaryMessage(EngineRawMessage(id: id, peers: peers, minAutoremoveOrClearTimeout: 1)))
        precondition(!nagramiXCanProcessOrdinaryMessage(EngineRawMessage(id: id, peers: peers, containsSecretMedia: true)))
        precondition(!nagramiXCanProcessOrdinaryMessage(EngineRawMessage(id: id, peers: peers, isSelfExpiring: true)))
        for attribute: MessageAttribute in [EphemeralMessageAttribute(), EphemeralOutgoingMessageAttribute()] {
            precondition(!nagramiXCanProcessOrdinaryMessage(EngineRawMessage(id: id, peers: peers, attributes: [attribute])))
        }
        for item: Media in [TelegramMediaExpiredContent(), TelegramMediaPaidContent()] {
            precondition(!nagramiXCanProcessOrdinaryMessage(EngineRawMessage(id: id, peers: peers, media: [item])))
        }
        precondition(accepts(StoreMessage(), id: id, peers: peers))
        precondition(!accepts(StoreMessage(), id: id, peers: [:]))
        precondition(!accepts(StoreMessage(), id: id, peers: [peer: Peer(isCopyProtectionEnabled: true)]))
        precondition(!accepts(StoreMessage(flags: [.CopyProtected]), id: id, peers: peers))
        for attr: MessageAttribute in [AutoremoveTimeoutMessageAttribute(), AutoclearTimeoutMessageAttribute(), EphemeralMessageAttribute(), EphemeralOutgoingMessageAttribute(), NagramiXArchivedMessageAttribute()] {
            precondition(!accepts(StoreMessage(attributes: [attr]), id: id, peers: peers))
        }
        for item: Media in [TelegramMediaExpiredContent(), TelegramMediaAction(), TelegramMediaPaidContent()] {
            precondition(!accepts(StoreMessage(media: [item]), id: id, peers: peers))
        }
        for restricted in [PeerId(namespace: Namespaces.Peer.SecretChat), PeerId(namespace: 1, isVerificationCodes: true)] {
            precondition(!accepts(StoreMessage(), id: MessageId(peerId: restricted), peers: [restricted: Peer()]))
        }
        precondition(!accepts(StoreMessage(), id: MessageId(peerId: peer, namespace: 1), peers: peers))
        for (json, allowed) in [
            (#"{"originalViewOnce":false,"sourceWasTemporary":false}"#, true),
            (#"{"originalViewOnce":true,"sourceWasTemporary":false}"#, false),
            (#"{"sourceWasTemporary":false}"#, false),
            (#"{"originalViewOnce":false}"#, false),
            (#"{"originalViewOnce":false,"sourceWasTemporary":true}"#, false),
            (#"{"originalViewOnce":false,"sourceWasTemporary":false,"viewOnceReplay":true}"#, false),
            (#"{"originalViewOnce":false,"sourceWasTemporary":false,"temporary":true}"#, false),
            (#"{"originalViewOnce":false,"sourceWasTemporary":false,"mediaExpiredAt":100}"#, false)
        ] {
            let item = try JSONDecoder().decode(LegacyRecord.self, from: Data(json.utf8))
            precondition(item.hasOrdinaryProvenance == allowed)
        }
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: root) }
        let oldIndex = root.appendingPathComponent("index.json")
        let currentIndex = root.appendingPathComponent("ordinary-index.json")
        let old = ["ordinary": NagramiXArchivedResourceFile(fileName: "photo"), "expired": NagramiXArchivedResourceFile(fileName: "old")]
        let bytes = try JSONEncoder().encode(old)
        try bytes.write(to: oldIndex)
        for file in old.values { try Data([1]).write(to: root.appendingPathComponent(file.fileName)) }
        let store = MediaStore(directory: root.path)
        store.load(owned: ["ordinary"])
        precondition(store.files.keys == ["ordinary"])
        try Data("{}".utf8).write(to: currentIndex)
        store.load(owned: ["ordinary"])
        precondition(store.files.keys.isEmpty)
        let saved = try Data(contentsOf: oldIndex)
        precondition(saved == bytes)
        print("Verified ordinary media intake, protected-message rejection, legacy provenance and resource-index ownership")
    }
}
