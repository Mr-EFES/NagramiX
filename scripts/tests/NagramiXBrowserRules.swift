// The production converter, transaction and startup path are compiled into this file by
// validate_telegram_13_5_browser.py. No live network, WebKit or user data.
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

public enum NoError: Error {}
public struct Signal<V, E: Error> {}
private final class ValuePromise<T> {
    init(_ initial: T, ignoreRepeated: Bool) {}
    func get() -> Signal<T, NoError> { Signal() }
    func set(_ value: T) {}
}
#if os(Linux)
private final class NSHashTable<T: AnyObject> {
    static func weakObjects() -> NSHashTable<T> { NSHashTable<T>() }
    var allObjects = [T]()
    func add(_ value: T) { allObjects.append(value) }
}
#endif
final class WKWebView: NSObject {
    var configuration: WKWebView { self }
    var userContentController: WKWebView { self }
    var url: URL?
    var rules = [String]()
    var loadedWith: [String]?
    var reloadCount = 0
    fileprivate func add(_ list: WKContentRuleList) { rules.append(list.identifier) }
    fileprivate func remove(_ list: WKContentRuleList) { rules.removeAll { $0 == list.identifier } }
    func load(_ request: URLRequest) {
        precondition(loadedWith == nil)
        url = request.url
        loadedWith = rules
    }
    func reload() { reloadCount += 1 }
}

private var expectedRequests = [String]()
private var simulateNetworkError = false
private func fetchList(_ address: String, wifi: Bool, completion: @escaping (Data?) -> Void) {
    precondition(expectedRequests.first == address, "Unexpected network request")
    expectedRequests.removeFirst()
    completion(simulateNetworkError ? nil : Data("||ad.example.org^".utf8))
}
private final class WKContentRuleList {
    let identifier: String
    init(_ identifier: String) { self.identifier = identifier }
}

private final class WKContentRuleListStore {
    static let store = WKContentRuleListStore()
    static func `default`() -> WKContentRuleListStore { store }
    var remaining = 1
    var compiled = [String: WKContentRuleList]()
    var evicted = Set<String>()

    func lookUpContentRuleList(forIdentifier name: String, completionHandler: (WKContentRuleList?, Error?) -> Void) {
        completionHandler(compiled[name], nil)
    }

    func removeContentRuleList(forIdentifier name: String, completionHandler: (Error?) -> Void) {
        precondition(compiled.removeValue(forKey: name) != nil || evicted.remove(name) != nil)
        completionHandler(nil)
    }

    func compileContentRuleList(forIdentifier name: String, encodedContentRuleList json: String,
                                completionHandler: (WKContentRuleList?, Error?) -> Void) {
        guard remaining > 0 else { completionHandler(nil, nil); return }
        remaining -= 1
        let parsed = try! JSONSerialization.jsonObject(with: Data(json.utf8)) as! [Any]
        precondition(!parsed.isEmpty && compiled[name] == nil)
        let list = WKContentRuleList(name)
        compiled[name] = list
        completionHandler(list, nil)
    }
}

extension NagramiXBrowserProtection {
    fileprivate static func downloadChecks(folder: URL) {
        let store = WKContentRuleListStore.store
        store.remaining = 0
        let filter = NXFilter(filterId: 4, groupId: 3, name: "Social", description: "", deprecated: nil)
        var prefs = NXBrowserPreferences()
        prefs.catalog = [filter]
        prefs.ids = []
        prefs.disabledGroups = [3]
        prefs.automatic = false
        prefs.compiledFormat = NXRuleSet.format
        try! FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let file = folder.appendingPathComponent("settings.json")
        let before = try! JSONEncoder().encode(prefs)
        try! before.write(to: file)
        let service = NagramiXBrowserProtection(folder: folder)
        service.prepare {
            service.select(filter, on: true) { precondition(!$0 && !service.busy) }
            precondition(service.settings.active.isEmpty && service.pendingFilter == nil)
            func verifyFailure(network: Bool, then next: @escaping () -> Void) {
                expectedRequests = [filter.url]
                simulateNetworkError = network
                service.select(filter, on: true, confirmed: true) { ok in
                    precondition(!ok && service.failed && service.pendingFilter == nil && expectedRequests.isEmpty)
                    precondition(!service.settings.group(3).enabled && service.settings.installed.isEmpty)
                    precondition((try? Data(contentsOf: file)) == before)
                    next()
                }
                precondition(service.busy && service.pendingFilter == 4 && !service.settings.group(3).enabled)
                service.select(filter, on: true, confirmed: true) { precondition(!$0 && service.busy) }
            }
            func retry() {
                store.remaining = 2
                expectedRequests = [filter.url]
                service.select(filter, on: true, confirmed: true) { success in
                    precondition(success && service.settings.active == ["4"] && expectedRequests.isEmpty)
                    let local = service.settings.installed["4"]!
                    precondition(service.settings.group(3).enabled && service.settings.group(3).count == 1)
                    service.select(filter, on: false) { removed in
                        precondition(removed && !service.settings.group(3).enabled && service.settings.active.isEmpty)
                        let cold = NagramiXBrowserProtection(folder: folder)
                        cold.prepare {
                            precondition(cold.settings.selection(filter, on: true) == .apply)
                            cold.select(filter, on: true) { restored in
                                precondition(restored && cold.settings.installed["4"] == local && cold.settings.group(3).enabled)
                                try! FileManager.default.removeItem(at: folder)
                                print("Confirmation, network error, failed compilation, first download, group activation and offline reactivation passed")
                                missingSourceChecks(folder: folder, evict: false)
                            }
                        }
                    }
                }
            }
            verifyFailure(network: true) { verifyFailure(network: false, then: retry) }
        }
    }

    fileprivate static func missingSourceChecks(folder: URL, evict: Bool) {
        let store = WKContentRuleListStore.store
        store.remaining = 8
        store.compiled.removeAll()
        simulateNetworkError = true
        precondition(expectedRequests.isEmpty)
        let lost = NXFilter(filterId: 4, groupId: 3, name: "Social", description: "", deprecated: nil)
        let saved = NXFilter(filterId: 6, groupId: 7, name: "German", description: "", deprecated: nil)
        let file = folder.appendingPathComponent("settings.json")
        let source = folder.appendingPathComponent("good.txt")
        try! FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        try! Data("||good.example.org^".utf8).write(to: source)
        var prefs = NXBrowserPreferences()
        prefs.automatic = false
        prefs.catalog = [lost, saved]
        prefs.ids = evict ? [4, 6] : [4]
        prefs.installed = ["6": "good.txt", "local": "missing.txt"]
        // A previous launch may have saved the preferences after dropping only the filename.
        if !evict { prefs.installed["4"] = "missing-social.txt" }
        prefs.subscriptions = [
            NXSubscription(id: "local", name: "List", url: nil, enabled: true, automatic: false, filename: "list.txt"),
            NXSubscription(id: "remote", name: "Feed", url: "https://example.org/feed", enabled: true, automatic: false)
        ]
        let stale = "nx.browser.stale"
        prefs.compiledFormat = NXRuleSet.format
        prefs.compiled = [stale]
        if evict { store.evicted.insert(stale) } else { store.compiled[stale] = WKContentRuleList(stale) }
        try! JSONEncoder().encode(prefs).write(to: file)
        let service = NagramiXBrowserProtection(folder: folder)
        let view = WKWebView()
        service.attach(view, request: URLRequest(url: URL(string: "https://example.org/")!))
        service.prepare {
            let state = service.settings
            precondition(!service.failed && !state.group(3).enabled && state.group(3).count == 0)
            precondition(state.selection(lost, on: true) == .confirmDownload)
            precondition(state.selection(saved, on: true) == .apply && state.group(7).count == (evict ? 1 : 0))
            precondition(state.active == (evict ? ["6"] : []) && state.installed == ["6": "good.txt"])
            precondition(state.subscriptions.map(\.name) == ["List", "Feed"] && !state.subscriptions.contains(where: \.enabled))
            precondition(state.subscriptions.first?.filename == "list.txt" && state.subscriptions.last?.url == "https://example.org/feed")
            precondition(view.loadedWith == state.compiled && view.rules.count == (evict ? 1 : 0))
            precondition(!view.rules.contains(stale) && store.compiled[stale] == nil && !store.evicted.contains(stale))
            service.select(saved, on: true) { activated in
                precondition(activated && service.settings.active == ["6"] && view.rules.count == 1)
                service.update(completion: { success in
                    let persisted = try! JSONDecoder().decode(NXBrowserPreferences.self, from: Data(contentsOf: file))
                    precondition(success && persisted.active == ["6"] && persisted.exceptions.contains("example.org"))
                    try! FileManager.default.removeItem(at: source)
                    service.update(completion: { updated in
                        precondition(updated && service.settings.active.isEmpty && view.rules.isEmpty)
                        precondition(service.settings.selection(saved, on: true) == .confirmDownload)
                        precondition(expectedRequests.isEmpty && service.settings.exceptions.count == 2)
                        try! FileManager.default.removeItem(at: folder)
                        if evict {
                            simulateNetworkError = false
                            print("Missing sources, stale/evicted WebKit lists, offline edits and subscription metadata passed")
                            startupChecks(folder: folder)
                        } else {
                            missingSourceChecks(folder: folder, evict: true)
                        }
                    }) { $0.exceptions.insert("example.net") }
                }) { $0.exceptions.insert("example.org") }
            }
        }
    }

    fileprivate static func startupChecks(folder: URL) {
        let store = WKContentRuleListStore.store
        store.remaining = 12
        store.compiled.removeAll()
        var defaults = NXBrowserPreferences()
        defaults.automatic = false
        try! FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let file = folder.appendingPathComponent("settings.json")
        try! JSONEncoder().encode(defaults).write(to: file)
        let initial = NagramiXBrowserProtection(folder: folder)
        initial.prepare {
            precondition(!initial.busy && !initial.failed && initial.settings.compiled.count == 1)
            initial.update(completion: { saved in
                let old = initial.settings.compiled
                precondition(saved && old.count == 2 && initial.settings.catalog.isEmpty)
                // iOS retained only one of the two compiled batches.
                store.compiled[old[0]] = nil
                store.evicted.insert(old[0])
                let restored = NagramiXBrowserProtection(folder: folder)
                let first = WKWebView()
                let second = WKWebView()
                restored.attach(first, request: URLRequest(url: URL(string: "https://example.org/")!))
                restored.attach(second, request: URLRequest(url: URL(string: "https://another.example.org/")!))
                precondition(first.loadedWith == nil && second.loadedWith == nil)
                restored.prepare {
                    let ids = restored.settings.compiled
                    precondition(!restored.failed && ids.count == 2 && Set(ids).isDisjoint(with: old))
                    precondition(first.loadedWith == ids && second.loadedWith == ids && store.evicted.isEmpty)
                    precondition(restored.settings.compiledFormat == NXRuleSet.format)
                    restored.update(completion: { success in
                        precondition(success && first.reloadCount == 1 && second.reloadCount == 0)
                        precondition(first.rules == restored.settings.compiled && first.rules == second.rules)
                        let cached = NagramiXBrowserProtection(folder: folder)
                        let remaining = store.remaining
                        cached.prepare {
                            precondition(cached.settings.compiled == restored.settings.compiled && store.remaining == remaining)
                            try! FileManager.default.removeItem(at: folder)
                            print("Offline startup, local edits, partial cache recovery, first loads, scoped reload and warm cache passed")
                            exit(0)
                        }
                    }) { $0.exceptions.insert("example.org") }
                }
            }) { $0.custom = String(repeating: "||ad.test^\n", count: 30000) }
        }
    }
}

@main private struct BrowserChecks {
    static func main() throws {
        checkBrowserStart()
        precondition(NXBrowserInput.address(" example.org/path ")?.absoluteString == "https://example.org/path")
        precondition(NXBrowserInput.address("http://example.org")?.scheme == "http")
        precondition(NXBrowserInput.address("file:///private") == nil)
        for invalid in ["alice:secret@example.org/path", "user:pass@localhost", "https://", "data:text/html,test",
                        "javascript:alert(1)", "https://a:b@example.org", "https://example.org/a b"] {
            precondition(NXBrowserInput.address(invalid) == nil)
        }
        precondition(NXBrowserInput.address("C++ language")?.absoluteString.hasSuffix("q=C%2B%2B%20language") == true)
        var history = NXBrowserHistory()
        precondition(history.move(forward: false) == nil && !history.canGoForward)
        history.record("a")
        history.record("b")
        history.record("b")
        precondition(history.move(forward: false) == "a" && !history.canGoBack && history.canGoForward)
        precondition(history.move(forward: true) == "b" && !history.canGoForward)
        precondition(history.move(forward: false) == "a")
        history.record("c")
        precondition(history.entries == ["a", "c"] && !history.canGoForward)
        for i in 1...21 { history.record(String(i)) }
        precondition(history.entries.count == 20 && history.entries.first == "2" && history.current == "21")
        let search = NXBrowserInput.address("кофе & чай")!
        let query = URLComponents(url: search, resolvingAgainstBaseURL: false)!.queryItems!
        precondition(query.count == 1 && query[0].value == "кофе & чай")
        precondition(NXBrowserInput.domain("https://WWW.Example.org/path") == "www.example.org")
        precondition(NXBrowserInput.domain("bad..example.org") == nil)
        precondition(NXBrowserInput.subscription("https://filters.example.org/path") != nil)
        for link in ["file:///tmp/list", "http://example.org", "https://a:b@example.org", "javascript:alert(1)"] {
            precondition(NXBrowserInput.subscription(link) == nil)
        }
        let item = #"{"filterId":2,"groupId":1,"name":"Base","description":"Example"}"#
        let old = #"{"filterId":1,"groupId":7,"name":"Old","description":"","deprecated":true}"#
        func catalog(_ other: String) -> Data { Data("{\"filters\":[\(item),\(other)]}".utf8) }
        let entries = try NXFilter.catalog(catalog(old))
        precondition(entries.count == 1 && entries[0].url == "https://filters.adtidy.org/ios/filters/2_optimized.txt")
        precondition((try? NXFilter.catalog(catalog(item))) == nil)
        var prefs = NXBrowserPreferences()
        precondition(prefs.enabled && prefs.automatic && prefs.active == ["1", "2", "3"])
        prefs.catalog = entries + [NXFilter(filterId: 101, groupId: 1, name: "EasyList", description: "", deprecated: nil)]
        prefs.installed["2"] = "base"
        prefs.ids.insert(101)
        precondition(prefs.selection(prefs.catalog[1], on: true) == .unavailable)
        prefs.setGroup(1, on: false)
        precondition(prefs.active == ["1", "3"] && prefs.ids.contains(2))
        prefs.setGroup(1, on: true)
        precondition(prefs.active == ["1", "2", "3"])
        prefs.setGroup(4, on: true)
        precondition(prefs.ids.isDisjoint(with: [18, 19]) && !prefs.group(4).enabled)
        for group in 1...7 {
            let item = NXFilter(filterId: 10 + group, groupId: group, name: "Test", description: "", deprecated: nil)
            var choice = NXBrowserPreferences()
            choice.ids = []
            choice.catalog = [item]
            choice.setGroup(group, on: true)
            precondition(choice.ids.isEmpty && !choice.group(group).enabled)
            precondition(choice.selection(item, on: true) == .confirmDownload)
            choice.setFilter(item, on: true)
            choice.installed[String(item.filterId)] = "file.txt"
            precondition(choice.group(group).count == 1 && choice.group(group).enabled)
            choice.setGroup(group, on: false)
            precondition(choice.group(group).paused && choice.group(group).count == 0 && choice.active.isEmpty)
            precondition(choice.selection(item, on: false) == .unavailable)
            choice.setGroup(group, on: true)
            precondition(choice.active == [String(item.filterId)])
            choice.setFilter(item, on: false)
            precondition(!choice.group(group).enabled && choice.selection(item, on: true) == .apply)
            choice.setGroup(group, on: true)
            precondition(choice.group(group).enabled && choice.active.isEmpty && choice.ids.isEmpty)
        }
        var invalid = NXRuleSet()
        try invalid.read("! comment\n\n||example.org^\n||")
        precondition(invalid.firstInvalidLine == 4)
        prefs.enabled = false
        let saved = try JSONDecoder().decode(NXBrowserPreferences.self, from: JSONEncoder().encode(prefs))
        precondition(saved.ids == prefs.ids && !saved.enabled)
        var initial = NXRuleSet()
        try initial.read(NXFilter.initialRules.values.flatMap { $0 }.joined(separator: "\n"))
        precondition(initial.skipped == 0 && initial.count == 12)
        var mixed = NXRuleSet()
        try mixed.read("""
        ||ad.example.org^$script,subdocument
        ||api.example.org^$xmlhttprequest
        ||ad.example.org^$third-party,~third-party
        ||ad.example.org^$domain=example.org,domain=~other.org
        example.org##.-1
        """)
        precondition(mixed.count == 2 && mixed.skipped == 3 && mixed.blocks.count == 3)
        let encoded = try mixed.batches(exceptions: [])
        let children = try JSONSerialization.jsonObject(with: Data(encoded[0].utf8)) as! [[String: [String: Any]]]
        let triggers = children.map { $0["trigger"]! }
        precondition(triggers[0]["resource-type"] as? [String] == ["script"] && triggers[0]["load-context"] == nil)
        precondition(triggers[1]["resource-type"] as? [String] == ["document"])
        precondition(triggers[1]["load-context"] as? [String] == ["child-frame"])
        precondition(triggers[2]["resource-type"] as? [String] == ["fetch"] && triggers[2]["load-context"] == nil)
        var rules = NXRuleSet()
        try rules.read("""
        [Adblock Plus 2.0]
        ! test list
        @@||safe.example.org^
        ||ad.example.org^$script,third-party,domain=example.org|site.org
        ~example.org##.banner
        example.org##+js(foo)
        example.org#%#alert(1)
        example.org##.bad{color:red}
        ||wrong.example^$redirect=foo
        ||wrong.example^$domain=example.org|~bad.org
        /unsupported.*/
        """)
        precondition(rules.count == 3 && rules.skipped == 6)
        let first = rules.blocks[0].trigger
        precondition(first.domains == ["*example.org", "*site.org"] && first.load == ["third-party"] && first.resources == ["script"])
        precondition(rules.blocks[1].trigger.excluded == ["*example.org"] && rules.blocks[1].action.selector == ".banner")
        for host in ["ad.example.org", "x.ad.example.org", "ad.example.org:80"] {
            precondition("https://\(host)/".range(of: first.pattern, options: .regularExpression) != nil)
        }
        for host in ["bad.example.org", "ad.example.org.site.org", "example.org/ad.example.org"] {
            precondition("https://\(host)/".range(of: first.pattern, options: .regularExpression) == nil)
        }
        let rule = "||example.org^\n"
        let large = String(repeating: rule, count: 30001)
        try rules.read(large)
        let batches = try rules.batches(exceptions: ["allowed.example.org"])
        precondition(batches.count == 2)
        for json in batches {
            let entries = try JSONSerialization.jsonObject(with: Data(json.utf8)) as! [[String: [String: Any]]]
            precondition(entries[0]["action"]?["type"] as? String == "block")
            precondition(entries.suffix(2).allSatisfy { $0["action"]?["type"] as? String == "ignore-previous-rules" })
            precondition(entries.last!["trigger"]?["if-domain"] as? [String] == ["allowed.example.org"])
        }
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let empty = NXBrowserPreferences()
        var state = empty
        state.ids = []
        state.catalog = entries
        state.subscriptions = [NXSubscription(id: "local", name: "test", url: nil, enabled: true, automatic: false)]
        func update(_ next: NXBrowserPreferences, previous: NXBrowserPreferences, text: String,
                    done: @escaping (NXBrowserPreferences?, [WKContentRuleList]) -> Void) {
            NXListUpdate(folder: folder, state: next, previous: previous, refresh: false, manual: nil,
                         staged: ["local": Data(text.utf8)], rebuild: false, completion: done).start()
        }
        update(state, previous: empty, text: rule) { installed, lists in
            let good = installed!
            precondition(lists.count == 1 && good.compiled == lists.map(\.identifier))
            let path = folder.appendingPathComponent("settings.json")
            let before = try! Data(contentsOf: path)
            // First batch succeeds, second is rejected. Only the replacement should be removed.
            WKContentRuleListStore.store.remaining = 1
            update(good, previous: good, text: large) { rejected, partial in
                precondition(rejected == nil && partial.isEmpty && Set(WKContentRuleListStore.store.compiled.keys) == Set(good.compiled))
                let files = try! FileManager.default.contentsOfDirectory(atPath: folder.path)
                precondition(Set(files) == Set(["settings.json", good.installed["local"]!]))
                precondition((try? Data(contentsOf: path)) == before)
                try! FileManager.default.removeItem(at: folder)
                print("Search, HTTPS, groups, rules, per-batch exceptions and rollback after partial compilation passed")
                NagramiXBrowserProtection.downloadChecks(folder: folder)
            }
        }
        dispatchMain()
    }
}
