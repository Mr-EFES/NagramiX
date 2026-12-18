@main
struct HiddenChatsTests {
    static func main() throws {
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: directory) }
        let first = NagramiXHiddenChatScope(accountId: 1, containerPath: directory.path)
        let second = NagramiXHiddenChatScope(accountId: 2, containerPath: directory.path)
        let code = "Северный ветер"
        let otherCode = "Лунная ночь"

        try require(first.read().isEmpty)
        try NagramiXHiddenChats.hide(100, code: code, in: first)
        try NagramiXHiddenChats.hide(200, code: otherCode, in: first)
        try NagramiXHiddenChats.hide(100, code: code, in: second)
        try require(first.read() == [100, 200])
        try require(second.read() == [100])
        try require(NagramiXHiddenChats.hiddenPeers(in: first) == [100, 200])
        try expect(.duplicateCode) { try NagramiXHiddenChats.hide(300, code: "  \(code)  ", in: first) }
        try expect(.invalidCode) { try NagramiXHiddenChats.hide(300, code: "abc", in: first) }
        try require(NagramiXHiddenChats.unlockFromSearch("Северный", in: first) == nil)
        try require(NagramiXHiddenChats.unlockFromSearch(code.lowercased(), in: first) == nil)
        try require(NagramiXHiddenChats.unlockFromSearch(otherCode, in: second) == nil)
        try require(NagramiXHiddenChats.normalizedCode("  Cafe\u{301}  ") == "Café")
        try searchInputRouting(in: first, code: code)
        try hideFormAndMenu()

        let open = try unwrap(NagramiXHiddenChats.unlockFromSearch(code, in: first))
        try require(open.peer == 100)
        try require(NagramiXHiddenChats.consumeTicket(open.ticket, for: 100, in: first))
        try require(!NagramiXHiddenChats.consumeTicket(open.ticket, for: 100, in: first))
        try require(NagramiXHiddenChats.isHidden(100, in: first))
        let openAgain = try unwrap(NagramiXHiddenChats.unlockFromSearch(code, in: first))
        try require(openAgain.peer == 100)
        try require(NagramiXHiddenChats.consumeTicket(openAgain.ticket, for: 100, in: first))

        let other = try unwrap(NagramiXHiddenChats.unlockFromSearch(otherCode, in: first))
        try require(other.peer == 200)
        try require(!NagramiXHiddenChats.consumeTicket(other.ticket, for: 200, in: second))
        try require(!NagramiXHiddenChats.consumeTicket(other.ticket, for: 100, in: first))
        var tickets = NagramiXHiddenChatTickets()
        let wrongPeer = tickets.issue(in: first, peer: 200, now: 0)
        try require(!tickets.consume(wrongPeer, in: first, peer: 100, now: 1))
        let expired = tickets.issue(in: first, peer: 100, now: 0)
        try require(!tickets.consume(expired, in: first, peer: 100, now: 5))

        let ageTicket = try unwrap(NagramiXHiddenChats.unlockFromSearch(code, in: first))
        let ageChallenge = try unwrap(NagramiXHiddenChats.beginAgeVerification(ageTicket.ticket, for: 100, in: first))
        try require(!NagramiXHiddenChats.consumeTicket(ageTicket.ticket, for: 100, in: first))
        try require(!NagramiXHiddenChats.consumeTicket(ageChallenge, for: 100, in: first))
        try require(NagramiXHiddenChats.completeAgeVerification(ageChallenge, for: 100, in: second) == nil)
        try require(NagramiXHiddenChats.completeAgeVerification(ageChallenge, for: 200, in: first) == nil)
        let verifiedTicket = try unwrap(NagramiXHiddenChats.completeAgeVerification(ageChallenge, for: 100, in: first))
        try require(NagramiXHiddenChats.completeAgeVerification(ageChallenge, for: 100, in: first) == nil)
        try require(NagramiXHiddenChats.consumeTicket(verifiedTicket, for: 100, in: first))
        try require(!NagramiXHiddenChats.consumeTicket(verifiedTicket, for: 100, in: first))

        let beforeAge = tickets.issue(in: first, peer: 100, now: 10)
        let whileVerifying = try unwrap(tickets.beginAgeVerification(beforeAge, in: first, peer: 100, now: 11))
        try require(!tickets.consume(whileVerifying, in: first, peer: 100, now: 120))
        let afterAge = try unwrap(tickets.completeAgeVerification(whileVerifying, in: first, peer: 100, now: 120))
        try require(tickets.consume(afterAge, in: first, peer: 100, now: 121))
        let stale = tickets.issue(in: first, peer: 100, now: 130)
        try require(tickets.beginAgeVerification(stale, in: first, peer: 100, now: 135) == nil)
        let initial = tickets.issue(in: first, peer: 100, now: 140)
        let superseded = try unwrap(tickets.beginAgeVerification(initial, in: first, peer: 100, now: 141))
        _ = tickets.issue(in: first, peer: 200, now: 142)
        try require(tickets.completeAgeVerification(superseded, in: first, peer: 100, now: 143) == nil)

        let pending = try unwrap(NagramiXHiddenChats.unlockFromSearch(code, in: first))
        let revoked = try unwrap(NagramiXHiddenChats.beginAgeVerification(pending.ticket, for: 100, in: first))
        try NagramiXHiddenChats.restoreToList(100, in: first)
        try require(NagramiXHiddenChats.completeAgeVerification(revoked, for: 100, in: first) == nil)
        try require(!NagramiXHiddenChats.consumeTicket(pending.ticket, for: 100, in: first))
        try require(!NagramiXHiddenChats.isHidden(100, in: first))
        try require(NagramiXHiddenChats.unlockFromSearch(code, in: first) == nil)
        try require(first.read() == [200])
        try require(second.read() == [100])
        try require(NagramiXHiddenChats.unlockFromSearch(otherCode, in: first)?.peer == 200)
        try NagramiXHiddenChats.restoreToList(200, in: first)
        try require(first.read().isEmpty)
        try changeCode(in: first, isolatedFrom: second)
        print("Hidden chats passed: form input, menu order, every search pane, local typo handling, explicit Telegram search, code changes and failure recovery, age verification continuation, single use, exit, restore, account isolation")
    }
}

private struct CheckFailure: Error {
    let line: UInt
}

private func require(_ value: @autoclosure () throws -> Bool, line: UInt = #line) throws {
    guard try value() else { throw CheckFailure(line: line) }
}

private func unwrap<T>(_ value: T?, line: UInt = #line) throws -> T {
    guard let value else { throw CheckFailure(line: line) }
    return value
}

private func expect(_ error: NagramiXHiddenChats.Failure, line: UInt = #line, _ body: () throws -> Void) throws {
    do {
        try body()
    } catch let failure as NagramiXHiddenChats.Failure where failure == error {
        return
    }
    throw CheckFailure(line: line)
}


private func changeCode(in scope: NagramiXHiddenChatScope, isolatedFrom otherScope: NagramiXHiddenChatScope) throws {
    let original = "Старое слово"
    let updated = "Новое слово"
    try NagramiXHiddenChats.hide(200, code: original, in: scope)
    try NagramiXHiddenChats.hide(300, code: "Код другого чата", in: scope)
    let pending = try unwrap(NagramiXHiddenChats.unlockFromSearch(original, in: scope))
    try expect(.invalidCode) { try NagramiXHiddenChats.changeCode(200, code: "short", in: scope) }
    try expect(.duplicateCode) { try NagramiXHiddenChats.changeCode(200, code: "Код другого чата", in: scope) }
    try expect(.unavailable) { try NagramiXHiddenChats.changeCode(200, code: updated, in: otherScope) }
    NagramiXHiddenChats.testKeychainWriteFails = true
    defer { NagramiXHiddenChats.testKeychainWriteFails = false }
    try expect(.unavailable) { try NagramiXHiddenChats.changeCode(200, code: updated, in: scope) }
    NagramiXHiddenChats.testKeychainWriteFails = false
    try require(NagramiXHiddenChats.consumeTicket(pending.ticket, for: 200, in: scope))
    try require(NagramiXHiddenChats.unlockFromSearch(updated, in: scope) == nil)
    let stale = try unwrap(NagramiXHiddenChats.unlockFromSearch(original, in: scope))
    let challenge = try unwrap(NagramiXHiddenChats.beginAgeVerification(stale.ticket, for: 200, in: scope))
    try NagramiXHiddenChats.changeCode(200, code: "  \(updated)  ", in: scope)
    try require(scope.read() == [200, 300])
    try require(NagramiXHiddenChats.completeAgeVerification(challenge, for: 200, in: scope) == nil)
    try require(NagramiXHiddenChats.unlockFromSearch(original, in: scope) == nil)
    try require(NagramiXHiddenChats.unlockFromSearch(updated, in: otherScope) == nil)
    let fresh = try unwrap(NagramiXHiddenChats.unlockFromSearch(updated, in: scope))
    try require(fresh.peer == 200 && NagramiXHiddenChats.consumeTicket(fresh.ticket, for: 200, in: scope))
    try require(NagramiXHiddenChats.unlockFromSearch("Код другого чата", in: scope)?.peer == 300)
}

/* SEARCH REQUEST */
/* SEARCH PANES */

private final class SearchBarNode {
    var text = "" {
        didSet { if text != oldValue { self.textUpdated?(text, nil) } }
    }
    var textUpdated: ((String, String?) -> Void)?
    var textReturned: ((String) -> Void)?
    var configured = false

    func nagramiXConfigureSearchInput() {
        self.configured = true
    }
}

private struct SearchStrings {
    let ChatImportActivity_ErrorGeneric = "generic error"
    let Common_OK = "OK"
}

private struct SearchPresentationData {
    let strings = SearchStrings()
    let dateTimeFormat = ""
}

private struct SearchSharedContext {
    var currentPresentationData: Self { self }
    func with<T>(_ f: (SearchPresentationData) -> T) -> T { f(SearchPresentationData()) }
}

private struct SearchAccount {
    let nagramiXHiddenChatsScope: NagramiXHiddenChatScope
    let sharedContext = SearchSharedContext()
}

private final class SearchPaneProbe {
    var currentPaneKey = ChatListSearchPaneKey.chats
    func requestSelectPane(_ key: ChatListSearchPaneKey) { self.currentPaneKey = key }
}

private enum SearchValue<T> { case single(T) }

private final class SearchValueProbe<T> {
    private(set) var updates: [T] = []
    func set(_ value: SearchValue<T>) {
        if case let .single(update) = value { self.updates.append(update) }
    }
}

private func suggestDates(for text: String, strings: SearchStrings, dateTimeFormat: String) -> [String] { [] }

private final class SearchContentProbe {
    var searchQueryValue: String? { self.searchRequestValue.text }
    var searchRequestValue = ChatListSearchRequest(text: nil, allowsRemote: false)
    let searchQuery = SearchValueProbe<ChatListSearchRequest>()
    let suggestedDates = SearchValueProbe<[String]>()
    let presentationData = SearchPresentationData()
    let paneContainerNode = SearchPaneProbe()
    var nagramiXSubmitTelegramSearch: ((String) -> Void)?
    var validLayout: (Int, Int)?
    enum Transition { case immediate }
    func containerLayoutUpdated(_ layout: Int, navigationBarHeight: Int, transition: Transition) {}
    func dismissInput() {}

    var remoteQueries: [String] {
        self.searchQuery.updates.filter(\.allowsRemote).compactMap(\.text)
    }

    /* SEARCH CONTENT ROUTING */
}

private final class UIApplication {
    static let willResignActiveNotification = Notification.Name("HiddenChatTests.ResignActive")
    static let shared = UIApplication()
    enum State { case active }
    let applicationState = State.active
}

private final class SearchDisplayController {
    private let searchBar: SearchBarNode?
    let contentNode = SearchContentProbe()
    private var nagramiXSearchPrivacyObserver: NSObjectProtocol?
    private var nagramiXSearchSubmission: ((String) -> Void)?
    var isDeactivating = false

    init(bar: SearchBarNode) {
        self.searchBar = bar
        bar.textUpdated = { [weak contentNode = self.contentNode] text, _ in
            contentNode?.searchTextUpdated(text: text)
        }
    }

    /* SEARCH ROUTING */
}

private final class SearchEntryProbe {
    let search: SearchDisplayController?
    struct Parent { let viewIfLoaded: View? = View() }
    struct View { let window: Bool? = true }
    let parent: Parent? = Parent()
    let context: SearchAccount
    var checking = false
    var opened: [Int64] = []
    var errors: [String] = []

    init(search: SearchDisplayController, scope: NagramiXHiddenChatScope) {
        self.search = search
        self.context = SearchAccount(nagramiXHiddenChatsScope: scope)
    }

    func isCurrent() -> Bool { true }

    func open(_ peer: Int64, ticket: UUID) {
        if NagramiXHiddenChats.consumeTicket(ticket, for: peer, in: self.context.nagramiXHiddenChatsScope) {
            self.opened.append(peer)
        }
        self.checking = false
    }

    func showError(_ message: String, ok: String) { self.errors.append(message) }

    /* SEARCH SUBMIT */
}

private func searchInputRouting(in scope: NagramiXHiddenChatScope, code: String) throws {
    let bar = SearchBarNode()
    let controller = SearchDisplayController(bar: bar)
    let entry = SearchEntryProbe(search: controller, scope: scope)
    let content = controller.contentNode
    content.nagramiXSubmitTelegramSearch = { text in
        entry.submit(text, searchInTelegram: { [weak content] in content?.nagramiXRunTelegramSearch(text) })
    }
    defer { content.nagramiXSubmitTelegramSearch = nil }
    controller.nagramiXSetSearchSubmission { [weak entry] text in entry?.submit(text) }
    try require(bar.configured)

    func finishSubmission() throws {
        let deadline = Date().addingTimeInterval(2)
        while entry.checking && Date() < deadline {
            RunLoop.current.run(until: Date().addingTimeInterval(0.005))
        }
        try require(!entry.checking)
    }

    var expected: [Int64] = []
    for key in ChatListSearchPaneKey.allCases {
        content.paneContainerNode.requestSelectPane(key)
        bar.text = "Севрный ветер"
        bar.textReturned?(bar.text)
        try finishSubmission()
        try require(content.paneContainerNode.currentPaneKey == key)
        try require(content.remoteQueries.isEmpty && entry.opened == expected && entry.errors.isEmpty)
        bar.text = code
        bar.textReturned?(bar.text)
        try finishSubmission()
        expected.append(100)
        try require(bar.text.isEmpty && entry.opened == expected && content.remoteQueries.isEmpty)
    }

    bar.text = code
    content.nagramiXSubmitTelegramSearch?(bar.text)
    try finishSubmission()
    expected.append(100)
    try require(entry.opened == expected && bar.text.isEmpty && content.remoteQueries.isEmpty)
    bar.text = "Обычный запрос"
    bar.textReturned?(bar.text)
    try finishSubmission()
    try require(content.remoteQueries.isEmpty)
    content.nagramiXSubmitTelegramSearch?(bar.text)
    try finishSubmission()
    try require(content.remoteQueries == ["Обычный запрос"])
    bar.text = "Обычный запрсо"
    bar.textReturned?(bar.text)
    try finishSubmission()
    try require(content.remoteQueries == ["Обычный запрос"] && entry.opened == expected)
    content.nagramiXSubmitTelegramSearch?(bar.text)
    bar.text = code
    try finishSubmission()
    try require(content.remoteQueries == ["Обычный запрос"] && entry.opened == expected)
    NotificationCenter.default.post(name: UIApplication.willResignActiveNotification, object: nil)
    try require(bar.text.isEmpty && content.searchRequestValue.text == nil && !content.searchRequestValue.allowsRemote)
}

private final class UITextField {
    var text: String?
    var isSecureTextEntry = true {
        didSet { self.text = nil }
    }
    private(set) var hasFocus = false

    @discardableResult
    func becomeFirstResponder() -> Bool {
        self.hasFocus = true
        return true
    }
}

private struct UIImage {
    let systemName: String
}

private final class EyeButton {
    enum State { case normal }
    var isSelected = false
    func setImage(_ image: UIImage, for state: State) {}
}

private final class HideChatForm {
    struct Button { var isEnabled = false }
    struct Label { var text: String?; var isHidden = true }
    struct Strings { let Login_InvalidCodeError = "invalid" }
    struct Presentation { let strings = Strings() }

    let code = UITextField()
    let repeated = UITextField()
    var confirm = Button()
    var codeHint = Label()
    var validationHint = Label()
    let presentation = Presentation()
    var saving = false
    private(set) var saveCount = 0

    func localized(_ key: String) -> String { key }

    func save() {
        self.updateButton()
        if self.confirm.isEnabled { self.saveCount += 1 }
    }

    func toggleVisibility(_ field: UITextField) {
        let eye = EyeButton()
        let toggle: (Int) -> Void = { [weak self, weak eye, weak field] _ in
            /* VISIBILITY ACTION */
        }
        toggle(0)
    }

    /* FORM HANDLERS */
}

/* MENU ACTION ID */

private struct MenuAction: Equatable {
    let label: String
    let id: AnyHashable?
}

private enum ContextMenuItem: Equatable {
    case action(MenuAction)
    case separator
}

private func insertHideChatItem(_ hideItem: ContextMenuItem, into items: [ContextMenuItem]) -> [ContextMenuItem] {
    /* MENU INSERTION */
}

private func hideFormAndMenu() throws {
    let form = HideChatForm()
    form.textFieldDidChangeSelection(form.code)
    try require(!form.confirm.isEnabled && form.codeHint.text == "MinimumLength")
    form.code.text = "слово"
    form.repeated.text = "слово"
    form.textFieldDidChangeSelection(form.repeated)
    try require(!form.confirm.isEnabled && form.codeHint.text == "MinimumLength")
    try require(!form.textFieldShouldReturn(form.code) && form.repeated.hasFocus)

    form.code.text = "секрет"
    form.repeated.text = "пароли"
    form.textFieldDidChangeSelection(form.code)
    try require(!form.confirm.isEnabled && form.validationHint.text == "CodesDoNotMatch")
    _ = form.textFieldShouldReturn(form.repeated)
    try require(form.saveCount == 0)
    form.repeated.text = "  секрет  "
    form.textFieldDidChangeSelection(form.repeated)
    try require(form.confirm.isEnabled && form.validationHint.isHidden)

    form.toggleVisibility(form.code)
    try require(!form.code.isSecureTextEntry && form.code.text == "секрет" && form.confirm.isEnabled)
    form.toggleVisibility(form.code)
    try require(form.code.isSecureTextEntry && form.code.text == "секрет" && form.confirm.isEnabled)
    _ = form.textFieldShouldReturn(form.repeated)
    try require(form.saveCount == 1)

    form.saving = true
    form.textFieldDidChangeSelection(form.code)
    try require(!form.confirm.isEnabled)
    form.saving = false
    form.code.text = String(repeating: "я", count: 129)
    form.repeated.text = form.code.text
    form.textFieldDidChangeSelection(form.code)
    try require(!form.confirm.isEnabled && form.codeHint.text == "invalid")

    let hide = ContextMenuItem.action(MenuAction(label: "hide", id: nil))
    let delete = ContextMenuItem.action(MenuAction(label: "delete", id: AnyHashable(ChatListContextMenuActionId.deleteChat)))
    for label in ["mute", "unmute"] {
        let notifications = ContextMenuItem.action(MenuAction(label: label, id: nil))
        try require(insertHideChatItem(hide, into: [.separator, notifications, delete]) == [.separator, notifications, hide, delete])
        try require(insertHideChatItem(hide, into: [notifications]) == [notifications, hide])
    }
}
