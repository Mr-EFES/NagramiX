// UIKit and ContextUI are hosted by NagramiXTabVisibilityBoundary. The test
// inserts the live tab menu, dispatch, selection, preferences and SignalKit code.
public let browserSuite = "NagramiXBrowserTab." + UUID().uuidString
public let browserDefaults = UserDefaults(suiteName: browserSuite)!

final class NagramiXBrowserHome: ViewController {
    init(context: Context, tab: Bool) {
        precondition(tab)
        super.init()
    }
}

@main
struct BrowserTabTests {
    static func main() {
        defer { browserDefaults.removePersistentDomain(forName: browserSuite) }
        let strings = Strings(// CATALOG
        )
        let root = Root(strings)
        let bar = root.bar
        let saved = "nagramix.tabs.browser"
        precondition(browserDefaults.object(forKey: saved) == nil)
        precondition(!NagramiXTabSettings.current.browser && bar.controllers.count == 2)

        var checkbox: Bool?
        let value = ValuePromise(NagramiXTabSettings.current, ignoreRepeated: false)
        let subscription = nagramiXLiveTabSettings(value).start(next: { checkbox = $0.browser })
        defer { subscription.dispose() }
        precondition(checkbox == false)

        func hold(_ item: ViewController) -> [ContextMenuItem] {
            let window = root.context.sharedContext.mainWindow!
            window.lastMenu = nil
            let index = bar.controllers.firstIndex { $0 === item }!
            bar.dispatchContext(index: index, view: ContextExtractedContentContainingView(), gesture: ContextGesture())
            return window.lastMenu?.items ?? []
        }

        func choose(_ item: ContextMenuItem) {
            if case let .action(command) = item {
                command.action(root.context.sharedContext.mainWindow!.lastMenu, 0)
            }
        }

        let chats = root.chatListController!
        let settings = root.accountSettingsController!
        func browser() -> NagramiXBrowserHome {
            let found = bar.controllers.compactMap { $0 as? NagramiXBrowserHome }
            precondition(found.count == 1)
            return found[0]
        }
        root.makeNewsVisible(true)
        for full in [false, true] {
            NagramiXTabSettings.update {
                $0.hideContacts = !full
                $0.hideCalls = !full
                $0.hideNews = !full
                $0.browser = true
            }
            precondition(checkbox == true && bar.controllers.count == (full ? 6 : 3))
            for otherTab in [settings, nil, chats] as [ViewController?] {
                let selected = otherTab ?? browser()
                bar.selectedIndex = bar.controllers.firstIndex { $0 === selected }!
                let items = hold(browser())
                precondition(items.map { $0.title } == ["Скрыть вкладку «Браузер»"])
                precondition(bar.currentController === selected && checkbox == true)
                choose(items[0])
                precondition(bar.currentController === (selected === settings ? settings : chats))
                precondition(bar.controllers.count == (full ? 5 : 2))
                precondition(checkbox == false && !NagramiXTabSettings.current.browser)
                precondition(UserDefaults(suiteName: browserSuite)!.object(forKey: saved) as? Bool == false)
                NagramiXTabSettings.update { $0.browser = true }
                precondition(checkbox == true && bar.controllers.count == (full ? 6 : 3))
            }
        }

        let moved: [NagramiXRootTab] = [.browser, .news, .settings, .chats, .contacts, .calls]
        NagramiXTabOrder.apply(moved)
        precondition(bar.controllers.first === browser())
        let old = browser()
        ContextController.holdDismissal = true
        choose(hold(old)[0])
        precondition(checkbox == true)
        ContextController.holdDismissal = false
        choose(hold(old)[0])
        precondition(checkbox == false)
        NagramiXTabSettings.update { $0.browser = true }
        ContextController.heldDismissal!()
        precondition(checkbox == true && old !== browser())
        precondition(NagramiXTabOrder.current() == moved && bar.controllers.first === browser())

        precondition(hold(chats).isEmpty && chats.nativeContexts == 1)
        let contacts = root.contactsController!
        let actions = hold(contacts)
        precondition(actions.map { $0.title } == ["Add Contact", "Скрыть вкладку «Контакты»"])
        choose(actions[0])
        precondition(contacts.addRequests == 1)
        choose(actions[1])
        precondition(!bar.controllers.contains { $0 === contacts } && checkbox == true)
        print("Browser tab: 3/6 tabs, active/inactive hide, live switch, saved order, stale menu, native fallback and contacts passed")
    }
}
