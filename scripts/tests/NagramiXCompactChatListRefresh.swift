import Foundation

// The UI and preference store are outside this fixture. Notification delivery,
// SignalKit subscriptions, row refresh keys and row content equality are real.
private enum NagramiXTabSettings {
    static var compactChatListEnabled = false
    // NOTIFICATION_NAME
}

private typealias ChatListFilter = Int
private typealias ChatListNodeEntry = Int

// SIGNAL_KIT
// COMPACT_SIGNAL
// ROW_REFRESH
// ROW_INPUTS
// ROW_CONTENT

private final class Page {
    let refresh = ChatListV2RowRefresh<ChatListV2RowRefreshInputs>()
    var rows: [ChatListV2RowContent] = []
    var values: [Bool] = []
    var subscription: Disposable?

    init() {
        subscription = nagramiXCompactChatListSignal().start(next: { [weak self] compact in
            guard let self else { return }
            self.values.append(compact)
            let key = ChatListV2RowRefreshInputs(chatListFilters: nil, isPremium: false, compactChatList: compact)
            let revision = self.refresh.revision(for: key)
            self.rows = [7, 42].map { ChatListV2RowContent(entry: $0, refreshRevision: revision) }
        })
    }

    deinit {
        subscription?.dispose()
    }
}

@main
private enum CompactChatListRefreshTests {
    static func toggle(_ value: Bool) {
        NagramiXTabSettings.compactChatListEnabled = value
        NotificationCenter.default.post(name: NagramiXTabSettings.compactChatListChangedNotification, object: nil)
    }

    static func main() {
        let visible = Page()
        let cached = Page()
        precondition(visible.values == [false] && cached.values == [false])
        let original = visible.rows
        toggle(true)
        let compact = visible.rows
        precondition(zip(original, compact).allSatisfy { $0.entry == $1.entry && $0 != $1 })
        precondition(cached.rows == compact)
        let openedWhileCompact = Page()
        precondition(openedWhileCompact.values == [true])
        let newlyOpenedRows = openedWhileCompact.rows
        toggle(true)
        precondition(visible.rows == compact && openedWhileCompact.rows == newlyOpenedRows)
        cached.subscription?.dispose()
        toggle(false)
        precondition(zip(visible.rows, compact).allSatisfy { $0.entry == $1.entry && $0 != $1 })
        precondition(openedWhileCompact.rows != newlyOpenedRows && cached.rows == compact)
        toggle(true)
        toggle(false)
        precondition(visible.values.suffix(3) == [false, true, false])
        precondition(openedWhileCompact.values.suffix(3) == [false, true, false])
        print("Compact chat list refresh passed for visible, cached, newly opened and disposed pages")
    }
}
