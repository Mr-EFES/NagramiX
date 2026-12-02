#!/usr/bin/env python3
"""Check Telegram 13.5 peer-picker options and the rich clipboard API on the host."""
import argparse
from pathlib import Path
import tempfile

from validate_local_copy_delivery import execute
from validate_quick_format import block


def validate(source, swiftc):
    filter_source = source / 'submodules/AccountContext/Sources/PeerSelectionController.swift'
    pasteboard = source / 'submodules/Pasteboard/Sources/Pasteboard.swift'
    fixtures = Path(__file__).with_name('tests') / 'NagramiXInterfaceUpgrade.swift'
    code = fixtures.read_text().replace('// FILTER', block(filter_source.read_text(), 'public struct ChatListNodePeersFilter:'))
    code = code.replace('// CLIPBOARD', block(pasteboard.read_text(), 'public func messageTextPasteboardItem('))
    ui = source / 'submodules/TelegramUI/Sources'
    tab_bar = (source / 'submodules/TabBarUI/Sources/TabBarContollerNode.swift').read_text()
    settings_screen = (source / 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift').read_text()
    assert 'search: nil,' in tab_bar and 'TabBarComponent.Search(' not in tab_bar
    assert 'showSearchButton' not in settings_screen and 'nagramiXShowSearchButton' not in settings_screen
    chat = (ui / 'ChatController.swift').read_text()
    layout = (ui / 'ChatControllerNode.swift').read_text()
    menu = (ui / 'ChatInterfaceStateContextMenus.swift').read_text()
    handlers = (ui / 'Chat/ChatControllerLoadDisplayNode.swift').read_text()
    # The fixture supplies a settings stub. Verify that both actual compilation
    # units import the module that declares the production type.
    settings = source / 'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift'
    assert 'public struct NagramiXTabSettings:' in settings.read_text()
    for name, contents in [('ChatController', chat), ('ChatControllerNode', layout)]:
        assert 'import NagramiXCore' in contents.splitlines(), f'{name} cannot resolve NagramiXTabSettings'
    parity = (Path(__file__).with_name('tests') / 'NagramiXChatActionParity.swift').read_text()
    parity = parity.replace('// DOUBLE_TAP', block(chat, 'controllerInteraction.nagramiXEditMessageOnDoubleTap ='))
    panel_binding, = (line.strip() for line in layout.splitlines()
                      if line.lstrip().startswith('let inputPanelNodes =') and 'inputPanelForChatPresentationIntefaceState(' in line)
    guard_expression = panel_binding.split('inputPanelForChatPresentationIntefaceState(', 1)[0]
    signature, = (line for line in (ui / 'ChatInterfaceStateInputPanels.swift').read_text().splitlines()
                  if line.startswith('func inputPanelForChatPresentationIntefaceState('))
    panels_type = signature.split(' -> ', 1)[1].removesuffix(' {')
    parity = parity.replace('// INPUT_PANELS', guard_expression + 'nativePanels()')
    parity = parity.replace('NativeInputPanelResult', panels_type)
    parity = parity.replace('// TRANSLATION_PANEL', block(layout, 'private func nagramiXTranslationPanelAllowed('))
    parity = parity.replace('// WHOLE_POST', block(menu, 'private func nagramiXWholePostMessages('))
    assert 'if !hideTopPanels, showsTranslationPanel,' in layout
    assert 'richTranslationPage == nil, !isCopyProtected, nagramiXCanProcessOrdinaryMessage(message)' in menu
    assert 'NagramiXInlineTranslationRuntime.translate(context:' in menu
    assert 'NagramiXInlineTranslationRuntime.showOriginal(context:' in menu
    assert 'if showTranscribe, nagramiXCanProcessOrdinaryMessage(message),' in menu
    assert 'NagramiXTranscriptionRuntime.startContext(context:' in menu
    assert 'NagramiXTranslationSettings.updateChat(key)' in block(handlers, 'toggleTranslation: {')
    assert 'nagramiXConfigureFormattingHost(inputView:' in layout
    assert 'nagramiXSnowView.bind(to:' in layout
    with tempfile.TemporaryDirectory(prefix='nagramix-13-5-interface-') as name:
        checks = execute(swiftc, Path(name), 'InterfaceUpgrade', code)
        checks += execute(swiftc, Path(name), 'ChatActionParity', parity)
        for result in checks:
            print(result['mode'], result['output'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
