public typealias PeerId = Int
public typealias MessageTextEntity = String
public typealias MessageHistoryThreadData = Int
public typealias PeerStoryStats = Int
public typealias PinnedItemId = Int
public typealias EngineRenderedPeer = Int

public enum EnginePeer: Equatable {
    public typealias Id = PeerId
    public typealias Presence = Int
}

public struct ChatListIndex: Comparable {
    let order: Int
    public static func < (lhs: Self, rhs: Self) -> Bool { lhs.order < rhs.order }
}

public final class EnginePeerReadCounters: Equatable {
    let count: Int
    let isMuted: Bool

    init(state: Int, isMuted: Bool) {
        self.count = state
        self.isMuted = isMuted
    }

    func _asReadCounters() -> Int { self.count }
    public static func == (lhs: EnginePeerReadCounters, rhs: EnginePeerReadCounters) -> Bool {
        lhs.count == rhs.count && lhs.isMuted == rhs.isMuted
    }
}

public struct EngineMessage: Equatable {
    public struct Id: Equatable {
        public typealias Namespace = Int
        public typealias Id = Int
        let value: Id
    }
    struct Author: Equatable { let id: PeerId }
    let index: Int
    let author: Author?
    let isIncoming: Bool
    let forwardedAuthor: PeerId?
    let stableVersion = 0

    init(_ index: Int, author: PeerId?, incoming: Bool = true, forwardedAuthor: PeerId? = nil) {
        self.index = index
        self.author = author.map { Author(id: $0) }
        self.isIncoming = incoming
        self.forwardedAuthor = forwardedAuthor
    }

    func _asMessage() -> Self { self }
}

public final class NagramiXBlockedMessageFilter {
    static var enabled = true
    private let revisions = ValuePromise<Int>(0)
    private var revision = 0
    private var blocked: Set<PeerId> = [2, 9]
    var updates: Signal<Int, NoError> { self.revisions.get() }

    func publish(blocked: Set<PeerId>? = nil, enabled: Bool? = nil) {
        self.blocked = blocked ?? self.blocked
        if let enabled {
            Self.enabled = enabled
        }
        self.revision += 1
        self.revisions.set(self.revision)
    }

    func shouldHide(_ message: EngineMessage, enabled: Bool) -> Bool {
        enabled && Self.shouldHide(authorId: message.author?.id, isIncoming: message.isIncoming,
                                  accountPeerId: 9, blockedAuthorIds: self.blocked)
    }

    // BLOCKED_AUTHOR_RULE
}

public struct ChatListFilter: Equatable { let id: Int }
public enum NagramiXDraftFolder { static let id = 100 }
public typealias ListViewScrollPosition = Int
public typealias ChatListNodeViewScrollPosition = Int
public enum ViewUpdateType: Equatable { case UpdateVisible, Generic }
public enum ChatListControllerLocation { case chatList, forum }

public final class Account {
    let nagramiXBlockedMessageFilter = NagramiXBlockedMessageFilter()
    let views: ValuePromise<EngineChatList>
    init(list: EngineChatList) { self.views = ValuePromise(list) }
}

struct TelegramEngine {
    let account: Account
    var messages: Self { self }
    func chatListDraftTimestamps() -> Signal<[PeerId: Int], NoError> {
        .single([1: 42])
    }
}

private func chatListViewForLocation(
    chatListLocation: ChatListControllerLocation, location: ChatListNodeLocation, account: Account,
    shouldLoadCanMessagePeer: Bool, unreadOnly: Bool, navigationCount: Int, draftPeerIds: Set<EnginePeer.Id>?
) -> Signal<ChatListNodeViewUpdate, NoError> {
    account.views.get()
    |> map { list in
        ChatListNodeViewUpdate(list: list, type: .UpdateVisible, scrollPosition: 15)
    }
}

@main struct BlockedChatListPreviewsTests {
    static func main() {
        let blocked = EngineMessage(70, author: 2)
        let outgoing = EngineMessage(40, author: 2, incoming: false)
        let own = EngineMessage(41, author: 9)
        let unattributed = EngineMessage(42, author: nil)
        let forwarded = EngineMessage(43, author: 4, forwardedAuthor: 2)
        let visible = [outgoing, own, unattributed, forwarded]
        let read = EnginePeerReadCounters(state: 3, isMuted: false)

        func item(_ peer: Int, _ messages: [EngineMessage]) -> EngineChatList.Item {
            EngineChatList.Item(
                id: .chatList(peer), index: .chatList(ChatListIndex(order: peer)),
                messages: messages, readCounters: read, isMuted: true,
                draft: .init(text: "Draft", entities: [], timestamp: 30),
                threadData: nil, renderedPeer: peer, presence: nil, hasUnseenMentions: true,
                hasUnseenReactions: true, hasUnseenPollVotes: false, forumTopicData: nil,
                topForumTopicItems: [], hasFailed: false, isContact: true, autoremoveTimeout: nil,
                storyStats: nil, displayAsTopicList: false, isPremiumRequiredToMessage: false,
                mediaDraftContentType: .audio, mediaDraftTimestamp: 42, isSpam: true
            )
        }

        let replies = item(1, [blocked])
        let mixed = item(3, visible + [blocked])
        let unchanged = item(4, [forwarded])
        let archive = EngineChatList.GroupItem(id: .archive, topMessage: blocked, items: [.init(peer: 1, isUnread: true)], unreadCount: 6)
        let promo = EngineChatList.AdditionalItem(item: replies, promoInfo: .init(content: .proxy))
        let list = EngineChatList(items: [replies, mixed, unchanged], groupItems: [archive], additionalItems: [promo],
                                  hasEarlier: true, hasLater: false, isLoading: false)
        let account = Account(list: list)
        let filter = account.nagramiXBlockedMessageFilter
        let updates = Atomic(value: [ChatListNodeViewUpdate]())
        let nextUpdate = DispatchSemaphore(value: 0)
        func received(_ count: Int) -> ChatListNodeViewUpdate {
            precondition(nextUpdate.wait(timeout: .now() + 5.0) == .success)
            return updates.with { values in
                precondition(values.count == count)
                return values[count - 1]
            }
        }
        let disposable = chatListViewForLocation(chatListLocation: .chatList, location: .initial(count: 4, filter: nil),
                                                account: account, shouldLoadCanMessagePeer: false).start(next: { update in
            _ = updates.modify { $0 + [update] }
            nextUpdate.signal()
        })
        let initial = received(1)
        precondition(initial.type == .UpdateVisible && initial.scrollPosition == 15)
        let filtered = initial.list
        let row = filtered.items[0]
        precondition(row.messages.isEmpty && row.id == replies.id && row.index == replies.index)
        precondition(row.readCounters === read && row.isMuted && row.hasUnseenMentions && row.hasUnseenReactions && row.isSpam)
        precondition(row.draft == replies.draft && row.mediaDraftContentType == .audio && row.mediaDraftTimestamp == 42)
        precondition(filtered.items[1].messages == visible && filtered.items[2] === unchanged)
        precondition(filtered.groupItems[0].topMessage == nil && filtered.groupItems[0].items == archive.items && filtered.groupItems[0].unreadCount == 6)
        precondition(filtered.additionalItems[0].item.messages.isEmpty && filtered.additionalItems[0].promoInfo === promo.promoInfo)
        precondition(filtered.hasEarlier && !filtered.hasLater && !filtered.isLoading)
        precondition(list.items[0].messages == [blocked] && list.groupItems[0].topMessage == blocked)

        filter.publish(enabled: false)
        let disabled = received(2)
        precondition(disabled.list === list && disabled.type == .Generic && disabled.scrollPosition == nil)
        filter.publish(enabled: false)
        precondition(nextUpdate.wait(timeout: .now() + 0.05) == .timedOut)
        filter.publish(enabled: true)
        let enabled = received(3)
        precondition(enabled.list.items[0].messages.isEmpty && enabled.scrollPosition == nil)
        filter.publish(blocked: [])
        precondition(received(4).list.items[0].messages == [blocked])
        filter.publish(blocked: [2, 9])
        precondition(received(5).list.items[0].messages.isEmpty)
        account.views.set(EngineChatList(items: [replies], groupItems: [], additionalItems: [],
                                        hasEarlier: false, hasLater: false, isLoading: false))
        let window = received(6)
        precondition(window.type == .UpdateVisible && window.list.items[0].messages.isEmpty)

        let draft = chatListViewForLocation(chatListLocation: .chatList, location: .initial(count: 4, filter: .init(id: NagramiXDraftFolder.id)),
                                            account: account, shouldLoadCanMessagePeer: false)
        let draftReady = DispatchSemaphore(value: 0)
        let draftSubscription = draft.start(next: {
            precondition($0.list.items[0].messages.isEmpty && $0.list.items[0].mediaDraftTimestamp == 42)
            draftReady.signal()
        })
        let forum = chatListViewForLocation(chatListLocation: .forum, location: .initial(count: 4, filter: nil),
                                            account: account, shouldLoadCanMessagePeer: false)
        var forumUpdates = 0
        let forumSubscription = forum.start(next: {
            forumUpdates += 1
            precondition($0.list.items[0].messages == [blocked])
        })
        precondition(draftReady.wait(timeout: .now() + 5.0) == .success && forumUpdates == 1)
        disposable.dispose()
        draftSubscription.dispose()
        forumSubscription.dispose()
        filter.publish(enabled: false)
        precondition(nextUpdate.wait(timeout: .now() + 0.05) == .timedOut)
        print("PASS Replies preview, mixed authors, archive, counts, drafts, native scroll and live setting/block updates")
    }
}
