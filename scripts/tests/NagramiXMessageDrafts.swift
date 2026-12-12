import Foundation

public typealias PeerId = Int64
enum EnginePeer { typealias Id = PeerId }
public enum PeerGroupId { case root, archive }
public enum MessageCounterKind { case mention }
public struct Peer {
    let id: PeerId
    let associatedPeerId: PeerId?
    var associatedPeerOverridesIdentity: Bool { return self.associatedPeerId != nil }
}
enum Namespaces {
    enum PeerGroup {
        static let archive = PeerGroupId.archive
    }
}
enum NagramiXDraftFolder {
    /* DRAFT ID */
}
enum TelegramEngine {
    enum Messages {
        /* DRAFT PREDICATE */
    }
}

/* PREDICATE */

/* KEY STORAGE */
struct ValueBoxKey {
    let memory: UnsafeMutableRawPointer
    let length: Int
    private let impl: ValueBoxKeyImpl
    /* KEY INIT */
    /* KEY SET */
    /* KEY GET */
}

protocol PostboxView {}
protocol MutablePostboxView {}
struct DraftRecord { let overrideChatTimestamp: Int32? }
final class DraftTable {
    var values: [PeerId: Int32] = [:]
    func draftTimestamps() -> [PeerId: Int32] { return self.values }
    func get(_ id: PeerId) -> DraftRecord? { return self.values[id].map { DraftRecord(overrideChatTimestamp: $0) } }
}
final class PeerTable {
    var ids: Set<PeerId> = []
    func get(_ id: PeerId) -> PeerId? { return self.ids.contains(id) ? id : nil }
}
final class PostboxImpl {
    let peerChatInterfaceStateTable = DraftTable()
    let peerTable = PeerTable()
}
struct PostboxTransaction {
    var currentUpdatedPeerChatListEmbeddedStates: Set<PeerId> = []
    var currentUpdatedPeers: [PeerId: Int] = [:]
}

/* VIEW */

enum ChatListV2FolderId: Hashable { case all, filter(Int32) }
enum ChatListFilterTabEntryId: Hashable { case all, filter(Int32) }
enum ChatListFilterTabEntry { case all, filter(Int32, String, Int) }
struct ChatListFilter {}

/* PAGE STATE */

private enum Settings {
    enum Key { static let messageDrafts = "nagramix.interface.messageDrafts" }
    static let suite = "NagramiXDraftTests." + UUID().uuidString
    static var draftDefaults = UserDefaults(suiteName: suite)!
    /* ENABLED */
}

@main struct MessageDraftChecks {
    static func main() {
        /* DRAFT RANGE */
        precondition(start.getInt64(0) == Int64.min)
        precondition(end.getInt64(0) == Int64.max)

        defer { Settings.draftDefaults.removePersistentDomain(forName: Settings.suite) }
        precondition(Settings.messageDraftsEnabled)
        Settings.draftDefaults.set(false, forKey: Settings.Key.messageDrafts)
        Settings.draftDefaults = UserDefaults(suiteName: Settings.suite)!
        precondition(!Settings.messageDraftsEnabled)

        let account = PostboxImpl()
        account.peerTable.ids = [1, 2, 3]
        account.peerChatInterfaceStateTable.values = [1: 10, 2: 20, 99: 99]
        let view = MutableChatListDraftsView(postbox: account)
        func snapshot() -> [PeerId: Int32] {
            return (view.immutableView() as! ChatListDraftsView).timestamps
        }
        precondition(snapshot() == [1: 10, 2: 20])
        precondition((MutableChatListDraftsView(postbox: PostboxImpl()).immutableView() as! ChatListDraftsView).timestamps.isEmpty)
        account.peerChatInterfaceStateTable.values = [2: 21, 3: 30, 99: 99]
        precondition(view.replay(postbox: account, transaction: PostboxTransaction(currentUpdatedPeerChatListEmbeddedStates: [1, 2, 3])))
        precondition(snapshot() == [2: 21, 3: 30])
        precondition(!view.replay(postbox: account, transaction: PostboxTransaction(currentUpdatedPeerChatListEmbeddedStates: [2])))
        account.peerTable.ids.insert(99)
        precondition(view.replay(postbox: account, transaction: PostboxTransaction(currentUpdatedPeers: [99: 0])))
        precondition(snapshot() == [2: 21, 3: 30, 99: 99])
        account.peerChatInterfaceStateTable.values = [:]
        precondition(view.refreshDueToExternalTransaction(postbox: account))
        precondition(snapshot().isEmpty)

        let predicate = TelegramEngine.Messages.chatListDraftPredicate(peerIds: [9])
        precondition(predicate.exactPeerIds == [9])
        precondition(predicate.includes(peer: Peer(id: 9, associatedPeerId: 1), groupId: .archive, isRemovedFromTotalUnreadCount: false, isUnread: false, isContact: true, messageCounterResult: nil))
        precondition(!predicate.includes(peer: Peer(id: 1, associatedPeerId: nil), groupId: .root, isRemovedFromTotalUnreadCount: false, isUnread: false, isContact: true, messageCounterResult: nil))
        let draftId = NagramiXDraftFolder.id
        let folders = ChatListV2FolderState(order: [.all, .filter(draftId), .filter(100), .filter(101)], filters: [:], tabEntries: [.all, .filter(draftId, "Drafts", 1), .filter(100, "Work", 0), .filter(101, "Family", 0)], limit: 1)
        precondition(folders.maxIndex == 2)
        precondition(!folders.isLocked(.filter(draftId), isPremium: false))
        precondition(!folders.isLocked(.filter(100), isPremium: false))
        precondition(folders.isLocked(.filter(101), isPremium: false))
        print("20 message draft checks")
    }
}
