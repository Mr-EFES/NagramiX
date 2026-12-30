// Exercised against the production library in a private defaults suite. No network or application data.
private func checkBrowserStart() {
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
        precondition(NXBrowserGrid.barHeight(fontSize: font) == 36)
    }
    for font: CGFloat in [23, 26] {
        precondition(NXBrowserGrid.barHeight(fontSize: font) >= font * 1.25 + 12)
    }
    for count in 4...12 {
        precondition(NXBrowserGrid.count(sites: count, editing: false) == count)
        precondition(NXBrowserGrid.count(sites: count, editing: true) == min(count + 1, 12))
    }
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
    defaults.set(Data([0]), forKey: "NagramiX.Browser.Engines.v1")
    let recovered = NXBrowserLibrary(defaults: defaults)
    precondition(recovered.engines == NXBrowserLink.engines && recovered.sites == library.sites)
    print("browser start: 12 sites, default and custom search, URL encoding, order and persistence passed")
}
