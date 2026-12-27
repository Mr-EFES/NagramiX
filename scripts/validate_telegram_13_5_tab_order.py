#!/usr/bin/env python3
"""Check all setting glyph routes and the live tab order's draft and storage."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import re
import subprocess
import tempfile

from album_editor import verify_stage_outputs
from doh_empty_action_runtime import library
from profile_background_effect import TITLE as EFFECT_TITLE, previous_bytes as before_profile_background
from tab_order_settings import PORT, SCREEN, checked_plan, checked_preview_layout_plan, previous_bytes
from validate_local_copy_delivery import execute
from validate_quick_format import block
from validate_localization_standard import strings

CORE = 'submodules/NagramiXCore/Sources/NagramiXTabOrder.swift'
SETTINGS = 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift'
ROOT_UI = 'submodules/TelegramUI/Sources/TelegramRootController.swift'


def check_news_observation(source, swiftc, work, controller):
    account = (source / 'submodules/AccountContext/Sources/AccountContext.swift').read_text()
    protocol = block(account, 'public protocol AccountContext: AnyObject {')
    account_members = '\n'.join(line.strip() for line in protocol.splitlines()
                                if re.match(r'\s*var (engine|account):', line))
    assert account_members.splitlines() == ['var account: Account { get }', 'var engine: TelegramEngine { get }']
    engine_data = source / 'submodules/TelegramCore/Sources/TelegramEngine/Data'
    configuration = block((engine_data / 'ConfigurationData.swift').read_text(),
                          'public struct App: TelegramEngineDataItem, PostboxViewDataItem {')
    peers = block((engine_data / 'PeersData.swift').read_text(),
                  'public struct Peer: TelegramEngineDataItem, TelegramEngineMapKeyDataItem, PostboxViewDataItem {')
    subscribe = block((engine_data / 'TelegramEngineData.swift').read_text(),
                      'public func subscribe<\n            T0: TelegramEngineDataItem,\n            T1: TelegramEngineDataItem\n')
    result_line = r'public typealias Result = [^\n]+'
    peer_init = re.search(r'public init\(id: EnginePeer\.Id\)', peers).group(0)
    assert 'public init()' in configuration
    news = source / 'submodules/TelegramUI/Components/News/NewsFeedSupport/Sources/NewsFeedConfiguration.swift'
    eligibility = '\n'.join(line for line in news.read_text().splitlines() if not line.startswith('import '))
    start = controller.index('        let newsInputs = context.engine.data.subscribe(')
    end = controller.index('\n    }\n\n    required init(coder:', start)
    replacements = {
        'APP_RESULT': re.search(result_line, configuration).group(0),
        'PEER_RESULT': re.search(result_line, peers).group(0),
        'PEER_INIT': peer_init + ' {}',
        'SUBSCRIBE_HEADER': subscribe.split('{', 1)[0].strip(),
        'ACCOUNT_CONTEXT': account_members,
        'OBSERVER': controller[start:end],
    }
    fixture = (Path(__file__).with_name('tests') / 'NagramiXTabOrderNews.swift').read_text()
    for key, value in replacements.items():
        fixture = fixture.replace('// ' + key, value)
    code = '\n'.join((library(source), eligibility, fixture))
    for result in execute(swiftc, work, 'TabOrderNews', code):
        print(result['mode'], result['output'], flush=True)
    old = work / 'TabOrderNews277.swift'
    old.write_text(code + '\nfunc originalAccess(_ context: AccountContext) { _ = context.appConfiguration }\n')
    rejected = subprocess.run([str(swiftc), '-swift-version', '5', '-parse-as-library', '-warnings-as-errors',
                               '-module-cache-path', str(work / 'cache'), '-typecheck', str(old)],
                              text=True, capture_output=True)
    assert rejected.returncode != 0 and "has no member 'appConfiguration'" in rejected.stderr, rejected.stderr
    print('Original №277 AccountContext member access rejected by Swift', flush=True)


def check_chat_preview(swiftc, work, controller):
    subscribe = block(controller, 'private func subscribeChatPreview()')
    assert 'private let previewLocation: ChatListControllerLocation = .chatList(groupId: .root)' in controller
    assert '.initial(count: 8, filter: nil)' in subscribe and subscribe.count('account: self.context.account') == 2
    assert 'nagramiXUnreadChatListView(' in subscribe and 'shouldLoadCanMessagePeer: false' in subscribe
    assert 'combineLatest(queue: self.chatPreviewQueue' in subscribe and '|> deliverOnMainQueue' in subscribe
    assert 'nagramiXSortUnreadChatListEntries(&entries)' in subscribe and 'nagramiXTabOrderPreviewEntries(entries)' in subscribe
    update = block(controller, 'private func updateChatPreview(')
    assert 'chatListNodeItems(context: self.context' in update
    assert 'self.previewCard.isUserInteractionEnabled = false' in controller
    assert 'let selected = tab == .chats' in block(controller, 'private func updatePreview()')
    assert 'startAnimating()' in update and 'strings.ChatList_EmptyChatList' in controller
    layout = block(controller, 'private func arrange()')
    assert 'let rowsHeight = self.layoutChatPreview(width: width)' in layout
    assert 'y: rowsHeight, width: previewWidth, height: previewSize.height)' in layout
    assert 'let previewHeight = rowsHeight + previewSize.height + 5.0' in layout
    assert 'let resetY = self.tableView.frame.maxY + 24.0' in layout
    assert 'self.resetButton.frame = CGRect(x: inset, y: resetY, width: width, height: resetHeight)' in layout
    assert 'height: self.resetButton.frame.maxY + 20.0' in layout

    production = block(controller, 'private func nagramiXTabOrderPreviewEntries(')
    fixture = '''
struct PreviewPeer: Equatable { let peer: Int? }
struct PreviewChat: Equatable { let peer: PreviewPeer; let promoInfo: Int? }
enum ChatListNodeEntry: Equatable { case PeerEntry(PreviewChat), archive, contact }

@main struct TabOrderChatPreviewChecks {
    static func main() {
        func chat(_ peer: Int?, promotion: Int? = nil) -> ChatListNodeEntry {
            return .PeerEntry(PreviewChat(peer: PreviewPeer(peer: peer), promoInfo: promotion))
        }
        let rows: [ChatListNodeEntry] = [chat(0), chat(1), chat(2), chat(3), .contact, chat(4), chat(nil), .archive, chat(5, promotion: 5)]
        precondition(nagramiXTabOrderPreviewEntries(rows) == [chat(4), chat(3), chat(2), chat(1)])
        precondition(nagramiXTabOrderPreviewEntries([chat(1), chat(2), chat(3), chat(4)]) == [chat(4), chat(3), chat(2), chat(1)])
        precondition(nagramiXTabOrderPreviewEntries([.archive, chat(1)]) == [chat(1)])
        precondition(nagramiXTabOrderPreviewEntries([.contact, chat(nil), .archive]).isEmpty)
        precondition(nagramiXTabOrderPreviewEntries([]).isEmpty)
        print("Tab order preview shows up to four native conversations in order, and handles short and empty lists")
    }
}
'''
    for result in execute(swiftc, work, 'TabOrderChatPreview', production + '\n' + fixture):
        print(result['mode'], result['output'], flush=True)


def validate(source, swiftc):
    plan = checked_plan()
    localizations = json.loads((PORT / 'tab-order-localization.json').read_text())
    languages = set(localizations['NagramiX.TabOrder.Title'])
    assert len(languages) == 71 and all(set(values) == languages for values in localizations.values())
    assert localizations['NagramiX.TabOrder.Reset']['ru'] == 'Сбросить порядок по умолчанию'
    for code in languages:
        catalog = strings(source / f'submodules/NagramiXCore/Resources/{code}.lproj/Localizable.strings')
        assert all(catalog[key] == values[code] for key, values in localizations.items()), code

    ui = (source / SETTINGS).read_text()
    glyphs = block(ui, 'private var glyph: NagramiXSettingsGlyph?')
    item = block(ui, 'func item(presentationData:')
    prior = block(previous_bytes(source, SETTINGS).decode(), 'func item(presentationData:')
    switch_regex = r'^        case (?:let )?\.(\w+)[^\n]*:\n\s*return (ItemListSwitchItem\([^\n]*\))'
    switches = dict(re.findall(switch_regex, item, re.M))
    assert 'updated: arguments.updateBrowser' in switches['browser']
    assert '.browser(settings.browser)' in ui
    assert len(switches) == 78 and 'privacyToggle' in switches
    assert 'NagramiX.MessageDrafts.Settings' in switches['messageDrafts']
    assert 'profileBackgroundEffect' in switches and EFFECT_TITLE in switches['profileBackgroundEffect']
    assert 'NagramiX.ChatWallpaper.Title' in switches['animatedChatWallpaper']
    assert 'NagramiX.Settings.Chats.SquareAvatars' in switches['squareAvatars']
    assert 'NagramiX.Settings.Chats.MessageTranslucency' in switches['translucentMessages']
    assert 'NagramiX.Settings.Chats.GlassMessages' in switches['glassMessages']
    assert 'NagramiX.Settings.Photos.RemoveMetadata' in switches['removePhotoMetadata']
    assert 'NagramiX.LongScreenshot.Title' in switches['longScreenshot']
    assert 'updated: arguments.updateLongScreenshot' in switches['longScreenshot']
    assert ui.index('.previewMessages(settings.previewMessages)') < ui.index('.longScreenshot(settings.longScreenshot)') < ui.index('.screenRecording(settings.screenRecording)') < ui.index('.saveTemporaryMessages(settings.saveTemporaryMessages)')
    assert 'NagramiX.ScreenRecording.Title' in switches['screenRecording']
    assert 'updated: arguments.updateScreenRecording' in switches['screenRecording']
    assert 'NagramiX.LongScreenshot.Menu' in switches['showScreenshot']
    assert 'value: value, enabled: enabled' in switches['showScreenshot']
    assert 'updated: arguments.updateShowScreenshot' in switches['showScreenshot']
    assert {key: value.replace(', icon: icon', '', 1) for key, value in switches.items()
            if key not in {'profileBackgroundEffect', 'animatedChatWallpaper', 'messageDrafts', 'squareAvatars',
                           'translucentMessages', 'glassMessages', 'removePhotoMetadata', 'longScreenshot', 'showScreenshot', 'screenRecording', 'browser'}} == dict(re.findall(switch_regex, prior, re.M))
    assert all(f'.{case}' in glyphs for case in switches)
    privacy = block(glyphs, 'case let .privacyToggle(option, _)')
    assert set(re.findall(r'case \.(\w+):', privacy)) == {'storyReads', 'online', 'typing', 'readOnAction', 'screenshotBypass'}
    assert all('icon: icon' in value for value in switches.values())
    assert '.tabsHeader, .tabOrder, .wideTabBar(' in ui
    assert ui.index('case .tabOrder: return 1\n') < ui.index('case .wideTabBar: return 5\n')
    assert 'NagramiXTabOrderController(context: context)' in ui

    root = (source / ROOT_UI).read_text()
    apply = block(root, 'private func applyNagramiXTabSettings()')
    bar = block(root, 'private func nagramiXConfiguredControllers()')
    for scenario in ('private func softRestartNagramiXTabInterface()', 'public func addRootControllers('):
        assert 'self.nagramiXConfiguredControllers()' in block(root, scenario)
    assert 'self.nagramiXConfiguredControllers()' in apply
    assert 'firstIndex(where: { $0 === self.chatListController })' in apply
    assert all(f'available[.{tab}]' in bar for tab in ('contacts', 'calls', 'chats', 'browser', 'news', 'settings'))
    assert 'newsAvailable: self.nagramiXShowNewsTab' in bar
    assert 'tabs.compactMap { available[$0] }' in bar
    assert 'append(' not in bar
    controller = (source / SCREEN).read_text()
    assert 'NagramiXTabOrder.visible(self.draft.order,' in controller
    nav = block(controller, 'private func updateControls()')
    assert 'Theme_Context_Apply, style: .plain' in nav
    assert 'applyItem.staysInRow = true' in nav
    assert 'navigationItem.rightBarButtonItem = applyItem' in nav
    assert 'applyItem.isEnabled = self.draft.canApply' in nav
    assert 'NagramiXTabOrder.apply(self.draft.order)' in block(controller, '@objc private func applyTapped()')
    assert controller.count('NagramiXTabOrder.apply(') == 1
    assert 'self.draft.reset()' in block(controller, '@objc private func resetTapped()')
    assert 'self.draft.move(' in block(controller, 'func tableView(_ tableView: UITableView, moveRowAt')
    assert controller.index('self.previewGlass.frame =') < controller.index('self.tableView.frame =') < controller.index('self.resetButton.frame =')
    insets = verify_stage_outputs(source, 'tab-order-row-insets')
    assert insets['inputs'] == checked_preview_layout_plan()['outputs']
    cell = block(controller, 'func tableView(_ tableView: UITableView, cellForRowAt')
    assert 'cell.showsReorderControl = true' in cell
    assert 'content.axesPreservingSuperviewLayoutMargins = []' in cell
    assert 'leading: TabOrderRowLayout.leadingInset' in cell and 'trailing: TabOrderRowLayout.trailingInset' in cell
    assert 'content.imageProperties.reservedLayoutSize = TabOrderRowLayout.iconSize' in cell
    assert 'content.imageProperties.maximumSize = TabOrderRowLayout.iconSize' in cell
    assert 'content.imageToTextPadding = TabOrderRowLayout.iconSpacing' in cell
    assert 'self.tableView.separatorInsetReference = .fromCellEdges' in controller
    assert 'left: TabOrderRowLayout.textInset, bottom: 0.0, right: 0.0' in controller
    assert 'let titleWidth = TabOrderRowLayout.textWidth(in: width)' in block(controller, 'private func arrange()')

    paths = [path for path in plan['outputs'] if path.endswith('.swift')]
    subprocess.run([str(swiftc), '-frontend', '-parse', *[str(source / path) for path in paths]], check=True)
    for path, digest in (plan['outputs'] | checked_preview_layout_plan()['outputs']).items():
        assert hashlib.sha256(before_profile_background(source, path, (source / path).read_bytes())).hexdigest() == digest, path

    permutations = list(itertools.permutations(('contacts', 'calls', 'chats', 'news', 'settings')))
    swift_orders = ',\n'.join('[' + ', '.join('.' + key for key in group) + ']' for group in permutations)
    probe = (Path(__file__).with_name('tests') / 'NagramiXTabOrder.swift').read_text()
    probe = probe.replace('// ACTUAL_STATE', (source / CORE).read_text()).replace('// ALL_PERMUTATIONS', swift_orders)
    probe = probe.replace('// ROW_LAYOUT', block(controller, 'private enum TabOrderRowLayout'))
    with tempfile.TemporaryDirectory(prefix='nagramix-tab-order-') as name:
        work = Path(name)
        runs = execute(swiftc, work, 'TabOrder', probe)
        for result in runs:
            print(result['mode'], result['output'], flush=True)
        check_news_observation(source, swiftc, work, controller)
        check_chat_preview(swiftc, work, controller)
    icon_count = len(switches) + len(re.findall(r'case \.', privacy)) - 1
    print(f'{icon_count} semantic switch icons, 71 catalogs, {len(paths)} production Swift files parsed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
