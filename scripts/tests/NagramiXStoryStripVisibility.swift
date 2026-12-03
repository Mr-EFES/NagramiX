import Foundation

// UIKit, peer records and list scrolling are boundaries. The visibility projection,
// notification handler, ordering, pull rules and inset reset come from the app.
struct NagramiXTabSettings {
    static var current = Self(hideStories: true)
    static let changedNotification = Notification.Name("NagramiXSettingsChanged")
    var hideStories: Bool
}
public struct EngineStorySubscriptions: Equatable {
    struct Peer: Equatable { let id: Int }
    struct Item: Equatable { let peer: Peer }
    struct AccountItem: Equatable { let hasPending: Bool; let storyCount: Int }
    let accountItem: AccountItem?
    let items: [Item]
    let hasMoreToken: String?
}
enum Group { case root, archive }
enum Location: Equatable { case chatList(groupId: Group) }
enum Transition { case immediate, animated }

// RULES

final class Shared {
    // HEADER_STATE
    var fixedStoryOrder: [Int] = []
    var shouldFixStoryOrder = false
    var onStoriesUpdated: ((Transition) -> Void)?
}
final class List {
    var storiesInset: CGFloat = 96
    var offset = ChatListV2ScrollOffset.known(-96)
    func setStoriesInset(_ inset: CGFloat) { storiesInset = inset }
}
final class Page {
    let listView = List()
    var pendingTopScroll: (offset: CGFloat, transition: Transition)?
    func scroll(toOffsetNearTop offset: CGFloat, transition: Transition) { listView.offset = .known(offset) }
    // COLLAPSE_PAGE
}
final class Host {
    var allowsAvatarsExpansion = true
}
final class View {
    var storiesPull = ChatListV2StoriesPull()
    var headerHost: Host? = Host()
    let pages = [0: Page(), 1: Page()]
    var page: Page? { pages[0] }
    func applyStoriesPull(listView: List) { listView.setStoriesInset(storiesPull.inset) }
    // COLLAPSE_STRIP
}
final class Tip {
    var dismissed = false
    func dismiss() { dismissed = true }
}
final class Screen {
    let shared = Shared()
    let location: Location
    let componentView: View? = View()
    let storyTooltip: Tip? = Tip()
    var nagramiXStorySettingsObserver: NSObjectProtocol?
    init(_ group: Group) {
        location = .chatList(groupId: group)
        // OBSERVE
    }
    deinit {
        if let observer = nagramiXStorySettingsObserver { NotificationCenter.default.removeObserver(observer) }
    }
    // SUBSCRIPTIONS
}

@main
enum StoryStripTests {
    static func toggle(_ hidden: Bool) {
        NagramiXTabSettings.current.hideStories = hidden
        NotificationCenter.default.post(name: NagramiXTabSettings.changedNotification, object: nil)
    }
    static func main() {
        let root = Screen(.root), archive = Screen(.archive)
        let shared = root.shared
        var refreshes = 0
        shared.onStoriesUpdated = { _ in refreshes += 1 }
        let own = EngineStorySubscriptions(accountItem: .init(hasPending: true, storyCount: 0), items: [], hasMoreToken: nil)
        root.applyStorySubscriptions(own)
        archive.applyStorySubscriptions(own)
        precondition(shared.storySubscriptions == nil && !shared.storiesShown)
        toggle(false)
        precondition(shared.storySubscriptions == own && shared.storiesShown && refreshes == 1)
        precondition(!archive.shared.storiesShown && archive.shared.storySubscriptions?.accountItem == nil)
        let view = root.componentView!, top = view.pages[0]!, folder = view.pages[1]!
        view.storiesPull.expand(storiesShown: shared.storiesShown)
        folder.listView.offset = .known(350)
        folder.pendingTopScroll = (-96, .animated)
        toggle(true)
        precondition(shared.storySubscriptions == nil && !shared.storiesShown && refreshes == 2)
        precondition(view.storiesPull.inset == 0 && !view.storiesPull.startedAtTop && view.headerHost?.allowsAvatarsExpansion == false)
        precondition(top.listView.offset == .known(0) && top.listView.storiesInset == 0)
        precondition(folder.listView.offset == .known(350) && folder.listView.storiesInset == 0 && folder.pendingTopScroll?.offset == 0)
        precondition(root.storyTooltip?.dismissed == true)
        view.storiesPull.offsetChanged(.known(-100), isTracking: true, storiesShown: shared.storiesShown)
        precondition(view.storiesPull.inset == 0)
        let fresh = EngineStorySubscriptions(accountItem: nil, items: [.init(peer: .init(id: 42))], hasMoreToken: "next")
        for screen in [root, archive] {
            screen.applyStorySubscriptions(fresh)
            precondition(screen.shared.storySubscriptions == nil)
        }
        toggle(true)
        precondition(refreshes == 2)
        toggle(false)
        precondition(shared.storySubscriptions == fresh && archive.shared.storySubscriptions == fresh && refreshes == 3)
        view.storiesPull.offsetChanged(.known(-100), isTracking: true, storiesShown: shared.storiesShown)
        precondition(view.storiesPull.inset == ChatListV2HeaderMetrics.storiesHeight)
        let empty = EngineStorySubscriptions(accountItem: nil, items: [], hasMoreToken: nil)
        root.applyStorySubscriptions(empty)
        precondition(shared.storySubscriptions == empty && !shared.storiesShown)
        print("Story header passed for cold start, live toggles, root/archive, late updates, folder insets and pull-down")
    }
}
