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
        try searchInputRouting()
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
        print("Hidden chats passed: form input, menu order, independent codes, private and public input, age verification continuation, single use, exit, restore, account isolation")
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


private final class SearchBarNode {
    var text = "" {
        didSet { if text != oldValue { self.textUpdated?(text, nil) } }
    }
    var textUpdated: ((String, String?) -> Void)?
    var textReturned: ((String) -> Void)?
    var changed: ((Bool) -> Void)?
    var isPrivate = false

    func nagramiXInstallSearchInputSwitcher(codeTitle: String, searchTitle: String, changed: @escaping (Bool) -> Void) {
        self.changed = changed
    }

    func nagramiXSetPrivateSearchInput(_ isPrivate: Bool, codeTitle: String) {
        self.isPrivate = isPrivate
    }
}

private final class SearchContentProbe {
    var queries: [String] = []

    func searchTextUpdated(text: String) {
        if !text.isEmpty { self.queries.append(text) }
    }
}

private enum UIApplication {
    static let willResignActiveNotification = Notification.Name("HiddenChatTests.ResignActive")
}

private final class SearchDisplayController {
    private let searchBar: SearchBarNode?
    let contentNode = SearchContentProbe()
    private var nagramiXSearchPrivacyObserver: NSObjectProtocol?
    private var nagramiXIsPrivateSearch = false

    init(bar: SearchBarNode) {
        self.searchBar = bar
    }

    /* SEARCH ROUTING */
}

private func searchInputRouting() throws {
    let bar = SearchBarNode()
    let controller = SearchDisplayController(bar: bar)
    var localSubmissions: [String] = []
    controller.nagramiXSetSearchSubmission(codeTitle: "Code", searchTitle: "Search") {
        localSubmissions.append($0)
    }
    try require(bar.isPrivate)
    bar.text = "Сев"
    bar.text = "Севрный ветер"
    bar.textReturned?(bar.text)
    try require(localSubmissions == ["Севрный ветер"])
    try require(controller.contentNode.queries.isEmpty)

    bar.changed?(false)
    try require(!bar.isPrivate && bar.text.isEmpty)
    try require(!controller.nagramiXHasSearchText(""))
    try require(controller.contentNode.queries.isEmpty)
    bar.text = "Обычный запрос"
    bar.textReturned?(bar.text)
    try require(controller.contentNode.queries == ["Обычный запрос"])
    try require(localSubmissions == ["Севрный ветер"])

    bar.changed?(true)
    try require(bar.isPrivate && bar.text.isEmpty)
    bar.text = "Северный ветер"
    NotificationCenter.default.post(name: UIApplication.willResignActiveNotification, object: nil)
    try require(bar.text.isEmpty)
    try require(controller.contentNode.queries == ["Обычный запрос"])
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
    try require(!form.confirm.isEnabled && form.validationHint.text == "MinimumLength")
    form.code.text = "слово"
    form.repeated.text = "слово"
    form.textFieldDidChangeSelection(form.repeated)
    try require(!form.confirm.isEnabled && form.validationHint.text == "MinimumLength")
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
    try require(!form.confirm.isEnabled && form.validationHint.text == "invalid")

    let hide = ContextMenuItem.action(MenuAction(label: "hide", id: nil))
    let delete = ContextMenuItem.action(MenuAction(label: "delete", id: AnyHashable(ChatListContextMenuActionId.deleteChat)))
    for label in ["mute", "unmute"] {
        let notifications = ContextMenuItem.action(MenuAction(label: label, id: nil))
        try require(insertHideChatItem(hide, into: [.separator, notifications, delete]) == [.separator, notifications, hide, delete])
        try require(insertHideChatItem(hide, into: [notifications]) == [notifications, hide])
    }
}
