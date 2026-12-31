// The host probe inserts the production visibility function and the actual xmark handler.
final class UITextField {
    enum ViewMode { case never, always }
    enum Event { case editingChanged }
    var rightViewMode = ViewMode.never
    var isEnabled = true
    var text: String?
    var hasText: Bool { !(text ?? "").isEmpty }
    var changes = 0

    func sendActions(for event: Event) {
        changes += 1
        nxUpdateBrowserSearchClearButton(self)
    }
}

// SEARCH_VISIBILITY

private func checkSearchField() {
    let query = UITextField()
    // SEARCH_CLEAR
    nxUpdateBrowserSearchClearButton(query)
    precondition(query.rightViewMode == .never)
    for text in ["с", "сайт с рекламой", "", "https://example.org/путь", "🔎"] {
        query.text = text
        query.sendActions(for: .editingChanged)
        precondition(query.rightViewMode == (text.isEmpty ? .never : .always))
        precondition(query.text == text)
    }
    query.isEnabled = false
    nxUpdateBrowserSearchClearButton(query)
    pressClear(0)
    precondition(query.rightViewMode == .never && query.text == "🔎")
    query.isEnabled = true
    nxUpdateBrowserSearchClearButton(query)
    precondition(query.rightViewMode == .always)
    let changes = query.changes
    pressClear(0)
    precondition(query.text == "" && query.rightViewMode == .never && query.changes == changes + 1)
    print("Browser search: empty, typing, deletion, paste, bookmark editing and clear passed")
}

// Exercised against the production library in a private defaults suite. No network or application data.
private func checkBrowserStart() {
    checkSearchField()
    for screen: CGFloat in [320, 375, 390, 393, 414, 430, 768] {
        let width = screen - 32
        let cell = width / CGFloat(NXBrowserGrid.columns)
        let bar = width * NXBrowserGrid.barRatio + NXBrowserGrid.side
        let margin = (cell - NXBrowserGrid.side) / 2
        precondition(margin >= 8 && (width - bar) / 2 == margin)
        precondition(width - margin == (width + bar) / 2)
    }
    precondition(NXBrowserGrid.columns == 4)
    for font: CGFloat in [14, 15, 16, 17, 19] {
        precondition(NXBrowserGrid.barHeight(fontSize: font) == 42)
    }
    for font: CGFloat in [23, 26, 34, 48] {
        precondition(NXBrowserGrid.barHeight(fontSize: font) >= font * 1.25 + 12)
    }
    for count in 1...12 {
        precondition(NXBrowserGrid.count(sites: count, editing: false) == count)
        precondition(NXBrowserGrid.count(sites: count, editing: true) == min(count + 1, 12))
    }
    precondition(NXBrowserGrid.count(sites: 0, editing: false) == 1)
    precondition(NXBrowserGrid.count(sites: 0, editing: true) == 1)
    let suite = "NagramiX.Browser.Tests." + UUID().uuidString
    let defaults = UserDefaults(suiteName: suite)!
    defer { defaults.removePersistentDomain(forName: suite) }
    let library = NXBrowserLibrary(defaults: defaults)
    precondition(library.sites.map { $0.name } == ["Google", "Perplexity", "Startpage", "Wikipedia"])
    precondition(library.engines.map { $0.name } == ["DuckDuckGo", "Google", "Perplexity", "Startpage"])
    let text = "погода в Москве & C++ / ?#=🌦"
    let hosts = ["duckduckgo.com", "www.google.com", "www.perplexity.ai", "www.startpage.com"]
    for (index, engine) in library.engines.enumerated() {
        let url = NXBrowserInput.address(text, engine: engine)!
        let query = URLComponents(url: url, resolvingAgainstBaseURL: false)!.queryItems!
        precondition(url.host == hosts[index] && url.fragment == nil && !url.absoluteString.contains("+"))
        precondition(query == [URLQueryItem(name: index == 3 ? "query" : "q", value: text)])
        precondition(NXBrowserInput.address("example.org/path?x=3", engine: engine)?.absoluteString == "https://example.org/path?x=3")
        precondition(NXBrowserInput.address("https://user:pass@example.org", engine: engine) == nil)
    }

    let github = NXBrowserLink(id: "", name: "GitHub", address: "github.com")
    for address in ["", "file:///tmp/foo", "javascript:alert(1)", "https://u:p@site.org", "not a url",
                    "https://bad..example.com", "http://example.org:90000", "example.org/%s"] {
        precondition(NXBrowserLink.validatedAddress(address, engine: false) == nil, address)
    }
    precondition(library.save(github, replacing: nil, engine: false))
    let fifth = library.sites[4]
    precondition(fifth.name == "GitHub" && fifth.address == "https://github.com")
    precondition(library.engines == NXBrowserLink.engines)
    for n in 6...12 {
        let link = NXBrowserLink(id: "", name: " Site \(n) ", address: "https://test\(n).org/abc")
        precondition(library.save(link, replacing: nil, engine: false))
    }
    precondition(!library.save(github, replacing: nil, engine: false))
    let replacement = NXBrowserLink(id: "", name: " Home ", address: "example.com/private?q=secret")
    precondition(library.save(replacement, replacing: fifth.id, engine: false))
    precondition(library.sites[4].name == "Home" && library.sites[4].iconOrigin?.absoluteString == "https://example.com")
    precondition(library.sites[4].id == fifth.id && library.sites.count == 12 && library.sites[11].name == "Site 12")
    precondition(!library.save(github, replacing: "stale-id", engine: false))

    for bad in ["https://example.org/", "http://example.org/?q=%s", "https://a:b@example.org/?q=%s",
                "https://%s.example.org/", "https://ex.org:%s/foo", "https://example.org/?a=%s&b=%s", "file://x.org/%s"] {
        precondition(NXBrowserLink.validatedAddress(bad, engine: true) == nil, bad)
    }
    let engine = NXBrowserLink(id: "", name: "GitHub", address: "https://github.com/search?q=%s")
    precondition(!library.save(engine, replacing: "google", engine: true))
    precondition(library.save(engine, replacing: nil, engine: true))
    precondition(library.engines.last?.name == "GitHub" && library.selected.name == "DuckDuckGo")
    library.moveEngine(from: 4, to: 0)
    library.moveEngine(from: -1, to: 0)
    library.moveEngine(from: 1, to: 5)
    let restored = NXBrowserLibrary(defaults: defaults)
    precondition(library.sites == restored.sites && library.engines == restored.engines)
    precondition(restored.selected.name == "GitHub" && restored.engines[1].name == "DuckDuckGo")
    precondition(NXBrowserInput.address("C++ & #", engine: restored.selected)?.absoluteString == "https://github.com/search?q=C%2B%2B%20%26%20%23")
    let replacementEngine = NXBrowserLink(id: "", name: "Local", address: "example.org/find/%s?src=test")
    precondition(restored.save(replacementEngine, replacing: restored.selected.id, engine: true))
    precondition(restored.selected.search("a/b")?.absoluteString == "https://example.org/find/a%2Fb?src=test")
    restored.moveEngine(from: 0, to: 4)
    precondition(NXBrowserLibrary(defaults: defaults).selected.name == "DuckDuckGo")
    checkBookmarkRemoval()
    defaults.set(Data([0]), forKey: "NagramiX.Browser.Engines.v1")
    let recovered = NXBrowserLibrary(defaults: defaults)
    precondition(recovered.engines == NXBrowserLink.engines && recovered.sites == library.sites)
    print("browser start: 12 sites, default and custom search, URL encoding, order and persistence passed")
}

private func checkBookmarkRemoval() {
    let suite = "NagramiX.Bookmarks.Tests." + UUID().uuidString
    let defaults = UserDefaults(suiteName: suite)!
    defer { defaults.removePersistentDomain(forName: suite) }
    let library = NXBrowserLibrary(defaults: defaults)
    library.moveEngine(from: 1, to: 0)
    let engines = library.engines
    let copy = NXBrowserLink(id: "", name: "nagramix.ru", address: "https://nagramix.ru")
    for _ in 0..<8 { precondition(library.save(copy, replacing: nil, engine: false)) }
    let all = library.sites
    precondition(Set(all.map { $0.id }).count == 12)
    precondition(!library.removeSites([]))
    precondition(library.removeSites([all[5]]))
    precondition(library.sites == all.filter { $0.id != all[5].id })
    precondition(!library.removeSites([all[5], all[6]]) && library.sites.count == 11)

    var mode = NXSiteMode.editing
    precondition(!mode.toggle(all[7].id) && mode.selection == nil)
    mode = .selecting([])
    precondition(mode.toggle(all[7].id))
    precondition(!mode.toggle(all[7].id) && mode.selection?.isEmpty == true)
    precondition(mode.toggle(all[8].id))
    mode.finish()
    precondition(mode == .editing && library.sites.count == 11)
    mode.finish()
    precondition(mode == .browsing)

    let renamed = NXBrowserLink(id: "", name: "Custom", address: copy.address)
    precondition(library.save(renamed, replacing: all[6].id, engine: false))
    precondition(!library.removeSites([all[6]]) && library.sites[5].name == "Custom")
    mode = .selecting([])
    for site in all.suffix(3) { precondition(mode.toggle(site.id)) }
    mode.reconcile(library.sites)
    let ids = mode.selection!
    precondition(ids.count == 3)
    let remaining = Array(library.sites.dropLast(3))
    precondition(library.removeSites(library.sites.filter { ids.contains($0.id) }))
    precondition(library.sites == remaining && NXBrowserLibrary(defaults: defaults).sites == remaining)
    mode.reconcile(library.sites)
    precondition(mode == .selecting([]))
    precondition(library.removeSites(remaining))
    mode.reconcile(library.sites)
    precondition(mode == .editing)
    let empty = NXBrowserLibrary(defaults: defaults)
    precondition(empty.sites.isEmpty && empty.engines == engines)
    precondition(empty.save(copy, replacing: nil, engine: false))
    precondition(NXBrowserLibrary(defaults: defaults).sites == empty.sites && empty.sites.count == 1)
    defaults.set(Data([0]), forKey: "NagramiX.Browser.Sites.v1")
    precondition(NXBrowserLibrary(defaults: defaults).sites == NXBrowserLink.sites)
    print("Bookmark selection, duplicate URLs, cancellation, stale confirmations, empty restart and re-add passed")
}
