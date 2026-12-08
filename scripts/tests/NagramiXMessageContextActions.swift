// Host adapters for the long-press action list and its real title getters.
private struct MenuStrings {
    func nagramiXLocalized(_ key: String) -> String { key }
    // ACTION_TITLES
}
private struct MenuState { let strings = MenuStrings() }
private struct MenuAccount { let peerId = 1 }
private struct MenuContext { let account = MenuAccount() }
private enum Permission { case forward }
private struct MenuPermissions { let options: Set<Permission> }
private struct MenuData { let messageActions: MenuPermissions }
private enum TextColor { case primary, disabled }
private enum Finish { case dismissWithoutContent }
private struct MenuTheme {
    struct ActionSheet { let primaryTextColor = 0 }
    let actionSheet = ActionSheet()
}
private struct UIImage { let bundleImageName: String }
private func generateTintedImage(image: UIImage, color: Int, flipHorizontally: Bool = false) -> String {
    image.bundleImageName + (flipHorizontally ? " flipped" : "")
}
private struct ContextMenuActionItem {
    struct IconAnimation { let name: String }
    let text: String
    var textColor: TextColor = .primary
    let icon: (MenuTheme) -> String?
    var iconAnimation: IconAnimation? = nil
    let action: ((Int?, (Finish) -> Void) -> Void)?
}
private enum MenuItem { case action(ContextMenuActionItem) }
private struct MenuInteraction {
    let forwardMessages: ([Message]) -> Void
    let forwardMessagesWithoutSource: (([Message]) -> Void)?
    let copyMessagesWithoutSource: (([Message]) -> Void)?
}
private func nagramiXCanCopyMessagesAsNew(_ messages: [Message], accountPeerId: Int) -> Bool {
    !messages.isEmpty && messages.allSatisfy(nagramiXCanProcessOrdinaryMessage)
}

// TRANSFER_SELECTION

private func checkMessageContextActions(_ message: Message, sibling: Message, otherThread: Message) {
    var calls: [String] = []
    var sent: [[MessageId]] = []
    func receive(_ name: String) -> ([Message]) -> Void {
        { messages in calls.append(name); sent.append(messages.map(\.id)) }
    }
    func items(_ selected: Message, _ messages: [Message], permitted: Bool = true, protected: Bool = false,
               handlers: Bool = true, all: Bool = false, image: Bool = false) -> [ContextMenuActionItem] {
        let message = selected, selectAll = all, isImage = image, isCopyProtected = protected
        let context = MenuContext(), chatPresentationInterfaceState = MenuState()
        let data = MenuData(messageActions: .init(options: permitted ? [.forward] : []))
        let interfaceInteraction = MenuInteraction(forwardMessages: receive("repost"),
            forwardMessagesWithoutSource: handlers ? receive("single") : nil, copyMessagesWithoutSource: handlers ? receive("broadcast") : nil)
        var actions: [MenuItem] = []
        // TRANSFER_ACTIONS
        return actions.map { switch $0 { case let .action(item): return item } }
    }

    let keys = ["ForwardWithAuthor", "ForwardWithoutAuthor", "BroadcastMessages"].map { "NagramiX.Context." + $0 }
    let album = [message, otherThread, sibling]
    let menu = items(message, album)
    precondition(menu.map(\.text) == keys)
    precondition(menu.map { $0.icon(MenuTheme()) ?? $0.iconAnimation?.name } ==
        ["Chat/Context Menu/Forward", "message_preview_person_off", "Chat/Context Menu/Groups flipped"])
    var dismissals = 0
    for item in menu { item.action?(nil) { _ in dismissals += 1 } }
    precondition(calls == ["repost", "single", "broadcast"] && dismissals == 3)
    precondition(sent == Array(repeating: [message.id, sibling.id], count: 3))
    for (all, image) in [(true, false), (false, true)] {
        items(message, album, all: all, image: image)[0].action?(nil) { _ in }
        precondition(sent.last == album.map(\.id))
    }

    var text = message
    text.groupingKey = nil
    items(text, album)[1].action?(nil) { _ in }
    precondition(sent.last == [message.id])
    items(message, [sibling])[2].action?(nil) { _ in }
    precondition(sent.last == [message.id])
    var archived = sibling
    archived.attributes = [NagramiXArchivedMessageAttribute()]
    let copies = Array(keys.dropFirst())
    precondition(items(message, [message, archived]).map(\.text) == copies)
    precondition(items(text, [text], permitted: false).map(\.text) == copies)
    precondition(items(text, [text], protected: true).isEmpty)
    var restricted = sibling
    restricted.ordinary = false
    restricted.containsSecretMedia = true
    precondition(items(message, [message, restricted]).isEmpty)
    var nativeOnly = text
    nativeOnly.ordinary = false
    precondition(items(nativeOnly, [nativeOnly]).map(\.text) == [keys[0]])
    var localOnly = text
    localOnly.nagramiXRequiresFreeContentCopy = true
    precondition(items(localOnly, [localOnly]).map(\.text) == copies)
    let unavailable = items(text, [text], handlers: false)
    precondition(unavailable.map(\.text) == keys)
    precondition(unavailable.dropFirst().allSatisfy { $0.textColor == .disabled && $0.action == nil })
    NagramiXTabSettings.current.showForwardWithoutAuthor = false
    precondition(items(text, [text]).map(\.text) == [keys[0], keys[2]])
    NagramiXTabSettings.current.showForwardWithoutAuthor = true
    NagramiXTabSettings.current.showBroadcastMessages = false
    precondition(items(text, [text]).map(\.text) == Array(keys.prefix(2)))
    NagramiXTabSettings.current.showBroadcastMessages = true
    // CLOSED_CHANNEL_REPOST
    print("Message context menu: titles, icons, recipients, albums, settings and permissions passed")
}
