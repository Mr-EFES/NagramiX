#!/usr/bin/env python3
"""Verify the final hidden chat routes and run the local storage and session logic."""
import argparse
from pathlib import Path
import tempfile

from validate_quick_format import block
from validate_local_copy_delivery import run


SOURCE = 'submodules/NagramiXCore/Sources/NagramiXHiddenChats.swift'
INDEX = 'submodules/NagramiXMediaSettings/Sources/NagramiXHiddenChatIndex.swift'
UI = 'submodules/TelegramUI/'
V2 = UI + 'Components/ChatList/ChatListV2Screen/Sources/'


def validate(source, swiftc):
    def read(name):
        return (source / name).read_text()

    core = read(SOURCE)
    search = read(V2 + 'ChatListV2ScreenSearch.swift')
    legacy = read('submodules/ChatListUI/Sources/ChatListControllerNode.swift')
    assert 'nagramiXInstallHiddenChatSearch' in search and 'guard !self.context.nagramiXIsChatHidden(peer.id)' in search
    assert 'nagramiXInstallHiddenChatSearch' in legacy
    shared = read('submodules/ChatListUI/Sources/NagramiXHiddenChatSearch.swift')
    submit = block(shared, 'func submit(_ text:')
    assert submit.index('unlockFromSearch(text, in: scope)') < submit.index('switch result')
    assert 'searchInTelegram?()' in submit.split('case .success(nil):', 1)[1].split('case let .success(match?):', 1)[0]
    match = submit.split('case let .success(match?):', 1)[1].split('case .failure:', 1)[0]
    assert match.index('search.nagramiXClearSearchText()') < match.index('self.open(match.peer, ticket: match.ticket)')
    assert 'searchTextUpdated' not in submit
    install = block(shared, 'public func nagramiXInstallHiddenChatSearch(')
    assert 'content.nagramiXSetTelegramSearch { [weak content] text in' in install
    assert 'entry.submit(text, searchInTelegram:' in install and 'content?.nagramiXRunTelegramSearch(text)' in install
    assert 'search.nagramiXSetSearchSubmission { text in\n        entry.submit(text)' in install
    opening = block(shared, 'private func open(')
    assert 'nagramiXHiddenChatTicket: ticket' in opening and 'requireAgeVerification(context: context, peer: peer)' in opening
    age_flow = block(opening, 'if requiresVerification {')
    assert age_flow.index('beginAgeVerification(ticket, for: peer, in: scope)') < age_flow.index('presentAgeVerification(')
    continuation = block(age_flow, 'completion: { [weak parent, weak navigation]')
    assert 'completeAgeVerification(challenge, for: peer, in: scope)' in continuation
    assert 'setViewControllers(Array(controllers.prefix(baseStack.count)) + [makeChat(freshTicket)]' in continuation
    assert 'unlockFromSearch' not in opening
    display = read('submodules/SearchUI/Sources/SearchDisplayController.swift')
    bar = read('submodules/SearchBarNode/Sources/SearchBarNode.swift')
    assert 'self.textField.autocorrectionType = .no' in block(bar, 'public func nagramiXConfigureSearchInput(')
    assert 'nagramiXInstallSearchInputSwitcher' not in bar and 'nagramiXIsPrivateSearch' not in display
    assert 'textReturned(textField.text ?? "")' in block(bar, 'func textFieldShouldReturn(')
    routing = '\n'.join(block(display, marker) for marker in (
        'private func nagramiXRouteSearchSubmission(', 'public func nagramiXSetSearchSubmission(',
        'public func nagramiXHasSearchText(', 'public func nagramiXClearSearchText(', 'deinit {',
    ))
    content = read('submodules/ChatListUI/Sources/ChatListSearchContainerNode.swift')
    panes = read('submodules/ChatListUI/Sources/ChatListSearchPaneContainerNode.swift')
    pane = read('submodules/ChatListUI/Sources/ChatListSearchListPaneNode.swift')
    assert 'searchQuery: self.searchQuery.get()' in content and panes.count('Signal<ChatListSearchRequest, NoError>') == 3
    assert 'searchQuery: Signal<ChatListSearchRequest, NoError>' in pane
    assert 'if !request.allowsRemote || communityId != nil' in pane
    assert 'if request.allowsRemote, key == .chats || key == .publicPosts' in pane
    assert 'if !request.allowsRemote || key == .publicPosts' in pane
    assert 'if !request.allowsRemote {\n                resolvedMessage = .single(nil)' in pane
    assert 'guard request.allowsRemote else { return .single(local) }' in pane
    assert 'if request.allowsRemote, case let .forum(peerId)' in pane
    assert 'if request.allowsRemote, case .chats = key, !peersFilter.contains(.excludeRecent), isViablePhoneNumber' in pane
    assert 'guard self.allowsRemoteSearch else { return }' in pane
    content_routing = '\n'.join(block(content, marker) for marker in (
        'func nagramiXRunTelegramSearch(', 'override public func searchTextUpdated(', 'private func updateSearchRequest(',
    )).replace('override public func', 'func')
    chat = read(UI + 'Sources/ChatController.swift')
    assert 'NagramiXHiddenChats.consumeTicket(ticket' in chat
    assert 'nagramiXEndHiddenChatSession()' in block(chat, 'override public func viewDidDisappear(')
    session = read(UI + 'Sources/Chat/NagramiXHiddenChatSession.swift')
    assert 'NagramiXHiddenChats.restoreToList' in session
    change = block(session, 'func nagramiXPromptChangeHiddenChatCode(')
    assert 'guard self.nagramiXHiddenChatSession' in change and 'field.isSecureTextEntry = true' in change
    assert 'NagramiXHiddenChats.changeCode(peerId.toInt64(), code: code, in: scope)' in change
    assert 'save?.isEnabled = isValid && code == repeated' in change
    assert 'self.context.nagramiXIsChatHidden(peerId)' in session
    assert 'nagramiXIsChatHidden' in read(UI + 'Sources/NavigateToChatController.swift')
    assert 'hiddenPeers.contains' in read('submodules/ChatListUI/Sources/Node/ChatListNodeEntries.swift')
    assert 'scope.read()' in read('Telegram/NotificationService/Sources/NotificationService.swift')
    assert 'scope.read()' in read('Telegram/WidgetKitWidget/TodayViewController.swift')

    form = read(V2 + 'NagramiXHideChatScreen.swift')
    field = block(form, 'private func field(')
    assert 'field.attributedPlaceholder = NSAttributedString(string: title' in field
    assert 'field.delegate = self' in field and 'field.returnKeyType = returnKeyType' in field
    assert 'field.addTarget(self, action: #selector(self.updateButton), for: .editingChanged)' in field
    assert 'let row = UIStackView(arrangedSubviews: [field, eye])' in field
    hide_menu = block(form, 'func nagramiXHiddenChatItems(')
    assert 'generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Lock"), color: theme.contextMenu.primaryColor)' in hide_menu
    row_actions = read(V2 + 'ChatListV2ScreenRowActions.swift')
    hide_calls = [line for line in row_actions.splitlines() if '.nagramiXHiddenChatItems(' in line]
    assert len(hide_calls) == 2 and all('renderedPeer: peer' in line for line in hide_calls)
    assert 'let displayPeer = renderedPeer.chatOrMonoforumMainPeer ?? peer' in hide_menu
    assert 'peerId: peer.id, displayPeer: displayPeer' in hide_menu
    layout = block(form, 'override func loadDisplayNode()')
    assert layout.index('self.avatar.frame = CGRect(origin: .zero, size: avatarSize)') < layout.index('self.avatar.setPeer(')
    assert 'peer: self.displayPeer, emptyColor: theme.list.mediaPlaceholderColor, displayDimensions: avatarSize' in layout
    assert 'avatarContainer.addSubview(self.avatar.view)' in layout and 'identity.addArrangedSubview(avatarContainer)' in layout
    assert 'self.displayPeer.displayTitle(' in layout
    assert layout.index('fields.addArrangedSubview(self.codeHint)') < layout.index('self.field(self.repeated,')
    assert 'self.localized("SearchHint")' in layout
    restore_menu = block(read(UI + 'Sources/Chat/ChatControllerOpenPeer.swift'), 'func nagramiXOpenHiddenChatMenu(')
    assert 'content: .list([changeCode, restore])' in restore_menu
    change_item, restore_item = restore_menu.split('let restore =', 1)
    assert 'nagramiXConfirmRestoreHiddenChat' in restore_item and 'nagramiXPromptChangeHiddenChatCode' in change_item
    assert 'generateTintedImage(image: UIImage(bundleImageName: "Item List/Icons/Key"), color: theme.contextMenu.primaryColor)' in change_item
    assert (source / (UI + 'Images.xcassets/Item List/Icons/Key.imageset/Contents.json')).is_file()
    restore_icon = block(restore_item, 'icon: { theme in')
    assert 'generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/List"), color: theme.contextMenu.primaryColor)' in restore_icon
    assert (source / (UI + 'Images.xcassets/Chat/Context Menu/List.imageset/Contents.json')).is_file()
    assert 'self?.nagramiXConfirmRestoreHiddenChat(peerId)' in restore_menu
    menus = read('submodules/ChatListUI/Sources/ChatContextMenus.swift')
    delete_menu = block(menus, 'let appendDeleteOrUngroupItem =')
    assert 'id: ChatListContextMenuActionId.deleteChat, text: strings.ChatList_Context_Delete' in delete_menu
    save = block(form, 'private func save()')
    assert 'self.updateButton()' in save and 'let peer = self.peerId.toInt64()' in save
    form_handlers = '\n'.join(block(form, marker) for marker in (
        'private func updateButton()', 'func textFieldDidChangeSelection(', 'func textFieldShouldReturn(',
    ))
    assert 'self?.toggleCodeVisibility(field, eye: eye)' in block(field, 'eye.addAction(UIAction')
    visibility_action = block(form, 'private func toggleCodeVisibility(').replace('UIButton?', 'EyeButton?')
    insertion = hide_menu[hide_menu.index('var updatedItems = items'):hide_menu.index('return updatedItems') + len('return updatedItems')]

    # Use the real store and files on the host. Substitute only platform services
    # because the Linux runner has neither the iOS Keychain nor CommonCrypto.
    assert 'kSecAttrAccessibleWhenUnlockedThisDeviceOnly' in core
    assert 'kCCPRFHmacAlgSHA256), 600_000' in core
    for module in ('Security', 'CommonCrypto', 'NagramiXMediaSettings'):
        core = core.replace(f'import {module}\n', '')
    platform = {
        'private static func query(': 'private static var testKeychain: [NagramiXHiddenChatScope: Data] = [:]\n    fileprivate static var testKeychainWriteFails = false',
        'private static func load(': '''private static func load(in scope: NagramiXHiddenChatScope) throws -> NagramiXHiddenChatCredentials? {
            guard let data = testKeychain[scope] else { return nil }
            return try JSONDecoder().decode(NagramiXHiddenChatCredentials.self, from: data)
        }''',
        'private static func save(': '''private static func save(_ credentials: NagramiXHiddenChatCredentials, in scope: NagramiXHiddenChatScope) throws {
            if testKeychainWriteFails { throw Failure.unavailable }
            testKeychain[scope] = try JSONEncoder().encode(credentials)
        }''',
        'private static func randomSalt(': 'private static func randomSalt() throws -> Data { Data(repeating: 3, count: 16) }',
        'private static func derive(': 'private static func derive(_ code: String, salt: Data) throws -> Data { salt + Data(normalizedCode(code).utf8) }',
    }
    for marker, replacement in platform.items():
        core = core.replace(block(core, marker), replacement)
    fixture = (Path(__file__).with_name('tests') / 'NagramiXHiddenChats.swift').read_text()
    fixture = (fixture.replace('/* SEARCH ROUTING */', routing)
               .replace('/* SEARCH SUBMIT */', submit)
               .replace('/* SEARCH CONTENT ROUTING */', content_routing)
               .replace('/* SEARCH REQUEST */', block(pane, 'struct ChatListSearchRequest:'))
               .replace('/* SEARCH PANES */', block(panes, 'public enum ChatListSearchPaneKey {').replace('ChatListSearchPaneKey {', 'ChatListSearchPaneKey: CaseIterable {'))
               .replace('/* FORM HANDLERS */', form_handlers)
               .replace('/* VISIBILITY ACTION */', visibility_action)
               .replace('/* MENU ACTION ID */', block(menus, 'public enum ChatListContextMenuActionId:'))
               .replace('/* MENU INSERTION */', insertion))
    with tempfile.TemporaryDirectory(prefix='nagramix-hidden-chats-') as name:
        work = Path(name)
        code = work / 'HiddenChats.swift'
        code.write_text(read(INDEX) + '\n' + core + '\n' + fixture)
        for mode, flags in [('debug', []), ('optimized', ['-O'])]:
            binary = work / mode
            run([str(swiftc), '-warnings-as-errors', '-module-cache-path', str(work / 'modules'), '-parse-as-library', *flags, str(code), '-o', str(binary)])
            print(mode, run([str(binary)]).stdout.strip(), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', default='swiftc')
    args = parser.parse_args()
    validate(args.source, args.swiftc)
