import Foundation
#if canImport(CoreGraphics)
import CoreGraphics
#endif

public struct NagramiXTabSettings {
    static let changedNotification = Notification.Name("TabOrderFixture")
    var hideContacts: Bool
    var hideCalls: Bool
    var hideNews: Bool
    var browser = false
}

// ACTUAL_STATE
// ROW_LAYOUT

private final class Counter: @unchecked Sendable {
    private let lock = NSLock()
    private var count = 0

    func increment() {
        self.lock.lock()
        self.count += 1
        self.lock.unlock()
    }

    var value: Int {
        self.lock.lock()
        defer { self.lock.unlock() }
        return self.count
    }
}

@main private struct Probe {
    static func main() {
        typealias Row = TabOrderRowLayout
        precondition(Row.leadingInset == 22 && Row.iconSize == CGSize(width: 26, height: 26))
        precondition(Row.textInset == 60 && Row.textInset - Row.leadingInset - Row.iconSize.width == Row.iconSpacing)
        for width: CGFloat in [284, 339, 354, 394, 404, 732] {
            let textEnd = Row.textInset + Row.textWidth(in: width)
            precondition(textEnd > Row.textInset && textEnd + Row.trailingInset + 64 == width)
        }
        precondition(Row.textWidth(in: 1) == 1)

        let suite = "NagramiXTabOrderProbe." + UUID().uuidString
        let defaults = UserDefaults(suiteName: suite)!
        defer { defaults.removePersistentDomain(forName: suite) }
        let notifications = NotificationCenter()
        let count = Counter()
        let observer = notifications.addObserver(forName: NagramiXTabSettings.changedNotification, object: nil, queue: nil) { _ in
            count.increment()
        }
        defer { notifications.removeObserver(observer) }

        let original: [NagramiXRootTab] = [.contacts, .calls, .chats, .news, .settings]
        precondition(NagramiXTabOrder.current(in: defaults) == original)
        let key = "nagramix.tabs.order"
        var draft = NagramiXTabOrderDraft(order: original)
        precondition(!draft.canApply && !draft.canReset)
        draft.move(from: 2, to: 0)
        let moved: [NagramiXRootTab] = [.chats, .contacts, .calls, .news, .settings]
        precondition(draft.order == moved && draft.canApply && draft.canReset)
        precondition(NagramiXTabOrder.current(in: defaults) == original && count.value == 0)
        draft.move(from: -1, to: 3)
        draft.move(from: 1, to: 5)
        precondition(draft.order == moved)

        NagramiXTabOrder.apply(draft.order, in: defaults, notifications: notifications)
        draft.synchronize(NagramiXTabOrder.current(in: defaults))
        precondition(!draft.canApply && draft.canReset && count.value == 1)
        precondition(NagramiXTabOrder.current(in: UserDefaults(suiteName: suite)!) == moved)
        NagramiXTabOrder.apply(moved, in: defaults, notifications: notifications)
        precondition(count.value == 1)

        draft.reset()
        precondition(draft.order == original && draft.canApply && !draft.canReset)
        precondition(NagramiXTabOrder.current(in: defaults) == moved)
        NagramiXTabOrder.apply(draft.order, in: defaults, notifications: notifications)
        precondition(defaults.object(forKey: key) == nil && count.value == 2)

        defaults.set(["news", "legacySearch", "news", "settings"], forKey: key)
        precondition(NagramiXTabOrder.current(in: defaults) == [.news, .settings, .contacts, .calls, .chats])
        defaults.set(12, forKey: key)
        precondition(NagramiXTabOrder.current(in: defaults) == original)

        draft = NagramiXTabOrderDraft(order: original)
        draft.synchronize(moved)
        precondition(draft.order == moved && !draft.canApply)
        draft.move(from: 4, to: 0)
        let unsaved = draft.order
        draft.synchronize(original)
        precondition(draft.order == unsaved && draft.canApply)
        draft.synchronize(unsaved)
        precondition(!draft.canApply)

        let visibleKey = "nagramix.tabs.browser"
        defaults.set(true, forKey: visibleKey)
        let expanded: [NagramiXRootTab] = [.contacts, .calls, .chats, .browser, .news, .settings]
        precondition(NagramiXTabOrder.current(in: defaults) == expanded)
        var browserDraft = NagramiXTabOrderDraft(order: expanded)
        precondition(!browserDraft.canReset)
        browserDraft.move(from: 3, to: 0)
        NagramiXTabOrder.apply(browserDraft.order, in: defaults, notifications: notifications)
        defaults.set(false, forKey: visibleKey)
        precondition(NagramiXTabOrder.current(in: defaults) == original)
        NagramiXTabOrder.apply(moved, in: defaults, notifications: notifications)
        defaults.set(true, forKey: visibleKey)
        precondition(NagramiXTabOrder.current(in: defaults) == [.browser] + moved)
        browserDraft.reset()
        precondition(browserDraft.order == expanded)
        NagramiXTabOrder.apply(browserDraft.order, in: defaults, notifications: notifications)
        precondition(defaults.object(forKey: key) == nil)
        for position in expanded.indices {
            browserDraft.move(from: browserDraft.order.firstIndex(of: .browser)!, to: position)
            for visible in [false, true] {
                let settings = NagramiXTabSettings(hideContacts: true, hideCalls: true, hideNews: true, browser: visible)
                let preview = NagramiXTabOrder.visible(browserDraft.order, settings: settings, newsAvailable: true)
                precondition(preview == browserDraft.order.filter { $0 == .chats || $0 == .settings || ($0 == .browser && visible) })
            }
        }
        let orders: [[NagramiXRootTab]] = [
            // ALL_PERMUTATIONS
        ]
        for order in orders {
            var selection = NagramiXTabOrderDraft(order: order)
            for from in order.indices {
                for to in order.indices {
                    selection = NagramiXTabOrderDraft(order: order)
                    let tab = order[from]
                    selection.move(from: from, to: to)
                    precondition(selection.order[to] == tab)
                    precondition(selection.order.filter { $0 != tab } == order.filter { $0 != tab })
                }
            }
            for flags in 0 ..< 16 {
                let hideContacts = flags & 1 != 0
                let hideCalls = flags & 2 != 0
                let hideNews = flags & 4 != 0
                let newsAvailable = flags & 8 != 0
                let expected = order.filter { tab in
                    !(tab == .contacts && hideContacts || tab == .calls && hideCalls || tab == .news && (hideNews || !newsAvailable))
                }
                let settings = NagramiXTabSettings(hideContacts: hideContacts, hideCalls: hideCalls, hideNews: hideNews)
                let visible = NagramiXTabOrder.visible(order, settings: settings, newsAvailable: newsAvailable)
                precondition(visible == expected)
                precondition(visible.contains(.chats) && visible.contains(.settings))
            }
        }
        print("3,000 moves, 1,920 visibility combinations, draft/reset/persistence and notifications")
    }
}
