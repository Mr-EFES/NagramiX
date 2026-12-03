// FILTER

enum EngineMessage { typealias Id = MessageId }

extension EnqueueMessage {
    // ENQUEUE_METHODS
}

extension FolderContainer {
    func activate(_ itemNode: Folder) {
        // HANDOFF
        self.currentItemNodeValue = itemNode
    }
}

enum TreeMode { case peers(ChatListNodePeersFilter, Bool, Int, Int, Int, Int, Int) }
enum TreeLocation { case chatList(Int) }
struct RankedRow {
    var nagramiXCopyRank: Int?
    var nagramiXInlineOrder = 0
}

enum ChatListNodeEntry {
    case PeerEntry(RankedRow)

    static func < (lhs: Self, rhs: Self) -> Bool {
        // COMPARE
        preconditionFailure("Expected ranked rows")
    }
}

// TOPIC_HOST
extension TopicHost {
    func tap(_ peer: EnginePeer, _ threadId: Int64?) {
        let strongSelf = self
        // TOPIC_TAP
    }
}

func editsInsertedRow(filter: ChatListNodePeersFilter, editing: Bool, isSelecting: Bool,
                     isForum: Bool, isCommunity: Bool, threadId: Int64?) -> Bool {
    // INSERT_ROW
}

func editsUpdatedRow(filter: ChatListNodePeersFilter, editing: Bool, isSelecting: Bool,
                     isForum: Bool, isCommunity: Bool, threadId: Int64?) -> Bool {
    // UPDATE_ROW
}

func address(_ messages: [EnqueueMessage], to peer: EnginePeer, threads destinationThreadIds: [Int: Int64]) -> [EnqueueMessage] {
    var peerMessages = messages
    let transferMode = Mode(copiesAsNew: true)
    // ADDRESS
    return peerMessages
}

@main enum BroadcastForumChecks {
    static func main() {
        let picker: ChatListNodePeersFilter = [.nagramiXCopyDestinations, .displayChatListRows]
        for edits in [editsInsertedRow, editsUpdatedRow] {
            precondition(!edits(picker, true, false, true, false, nil), "Forum checked as a recipient before topic selection")
            precondition(!edits(picker, true, false, false, true, nil))
            precondition(!edits(picker, false, false, true, false, nil))
            precondition(edits(picker, true, false, false, false, nil))
            precondition(edits(.displayChatListRows, true, false, true, false, nil))
            precondition(edits(picker, true, true, true, false, nil))
        }

        let first = EnginePeer.user(10)
        let second = EnginePeer.user(20)
        let forum = EnginePeer.channel(Channel(id: 30, isForum: true))
        let otherForum = EnginePeer.channel(Channel(id: 40, isForum: true))
        let host = TopicHost()
        host.currentState.selectedPeerIds = [first.id, second.id]
        host.currentState.nagramiXCopyMode = 2
        host.currentState.nagramiXCopySearchAnchors = [forum.id: [first.id]]
        host.tap(forum, 51)
        host.tap(otherForum, 51)
        host.tap(forum, 74)
        precondition(host.currentState.nagramiXCopyThreadIds == [30: 74, 40: 51])
        host.tap(otherForum, 51)
        precondition(host.currentState.selectedPeerIds == [10, 20, 30])
        let folders = FolderContainer()
        folders.nagramiXPreserveCopyRecipients = true
        folders.currentItemNodeValue!.listNode.currentState = host.currentState
        let work = Folder()
        folders.activate(work)
        let state = work.listNode.currentState
        precondition(state.selectedPeerIds == [10, 20, 30] && state.nagramiXCopyThreadIds == [30: 74])
        precondition(state.nagramiXCopyMode == 2 && state.nagramiXCopySearchAnchors == [30: [10]])

        let attachment = EnqueueMessage.message(text: "caption", attributes: [], inlineStickers: [:],
            mediaReference: 42, threadId: nil, replyToMessageId: nil, replyToStoryId: nil, localGroupingKey: nil,
            correlationId: nil, bubbleUpEmojiOrStickersets: [])
        for peer in [first, second, forum] {
            let message = address([attachment], to: peer, threads: state.nagramiXCopyThreadIds)[0]
            if peer == forum {
                precondition(message.topic == 74 && message.reply?.messageId == MessageId(peerId: 30, namespace: Namespaces.Message.Cloud, id: 74))
            } else {
                precondition(message == attachment)
            }
        }

        let rows: [ChatListNodeEntry] = [(2, -2), (2, -1), (2, 0), (3, -1), (3, 0)].map {
            .PeerEntry(RankedRow(nagramiXCopyRank: $0.0, nagramiXInlineOrder: $0.1))
        }
        for i in rows.indices {
            for j in rows.indices {
                precondition((rows[i] < rows[j]) == (i < j))
            }
        }
        print("Verified rich picker navigation, topic selection, folder handoff, topic order and outgoing reply targets")
    }
}
