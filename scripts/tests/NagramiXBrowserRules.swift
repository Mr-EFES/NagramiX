// The production converter and transaction are compiled into this file by
// validate_telegram_13_5_browser.py. No live network, WebKit or user data.
private func fetchList(_ address: String, wifi: Bool, completion: @escaping (Data?) -> Void) {
    preconditionFailure("An offline edit tried to fetch a list")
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

    func removeContentRuleList(forIdentifier name: String, completionHandler: (Error?) -> Void) {
        precondition(compiled.removeValue(forKey: name) != nil)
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

@main private struct BrowserChecks {
    static func main() throws {
        precondition(NXBrowserInput.address(" example.org/path ")?.absoluteString == "https://example.org/path")
        precondition(NXBrowserInput.address("http://example.org")?.scheme == "http")
        precondition(NXBrowserInput.address("file:///private") == nil)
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
        prefs.ids.insert(101)
        prefs.setGroup(1, on: false)
        precondition(prefs.active == ["1", "3"] && prefs.ids.contains(2))
        prefs.setGroup(1, on: true)
        precondition(prefs.active == ["1", "2", "3"])
        prefs.setGroup(4, on: true)
        precondition(prefs.ids.isSuperset(of: [18, 19]))
        prefs.enabled = false
        let saved = try JSONDecoder().decode(NXBrowserPreferences.self, from: JSONEncoder().encode(prefs))
        precondition(saved.ids == prefs.ids && !saved.enabled)
        var initial = NXRuleSet()
        try initial.read(NXFilter.initialRules.values.flatMap { $0 }.joined(separator: "\n"))
        precondition(initial.skipped == 0 && initial.count == 12)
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
                exit(0)
            }
        }
        dispatchMain()
    }
}
