#!/usr/bin/env python3
"""Check Telegram 13.5 peer-picker options and the rich clipboard API on the host."""
import argparse
from pathlib import Path
import re
import shutil
import tempfile

from validate_local_copy_delivery import execute, run
from validate_gallery_header_layout import check_geometry
from validate_youtube_pip_readiness import youtube_controller_host
from validate_quick_format import block
from validate_telegram_13_5_clipboard import validate as validate_post_clipboard
from validate_telegram_13_5_startup_localization import validate as validate_startup_localization
from validate_telegram_13_5_bot_delete import validate as validate_bot_delete


def motion_bake_clock_test(source):
    folder = source / 'submodules/TelegramUI/Components/MotionBake/Sources'
    motion_bake = (folder / 'MotionBake.swift').read_text()
    kinks = (folder / 'MotionBakeKinks.swift').read_text().replace(
        'import CoreGraphics\n', '#if canImport(CoreGraphics)\nimport CoreGraphics\n#endif\n')
    fixture = (Path(__file__).with_name('tests') / 'NagramiXMotionBakeClock.swift').read_text()
    return (fixture.replace('// MOTION_BAKE_TIMING', block(motion_bake, 'private func motionBakeCPUNanoseconds('))
            .replace('// MOTION_BAKE_RECORD', block(motion_bake, 'private func record(_ timeline:')) + '\n' + kinks)


def chat_folder_bar_test(source):
    components = source / 'submodules/TelegramUI/Components'
    chat_list = components / 'ChatList'
    model = chat_list / 'ChatListV2Model/Sources'
    rules = (model / 'ChatListV2ScrollRules.swift').read_text()
    folders = (model / 'ChatListV2Folders.swift').read_text()
    host = (chat_list / 'ChatListV2ListHost/Sources/ChatListV2ListView.swift').read_text()
    header = (components / 'ChatListHeaderComponent/Sources/ChatListNavigationBar.swift').read_text()
    scroll = block(header, 'public func applyScroll(offset:')
    assert 'CurrentLayout(size: size, panelsHeight: headersContentHeight)' in header
    assert 'self.bottomContentsContainer.bounds.height' not in scroll
    assert 'bottomContentsContainerPosition = CGPoint(x: 0.0, y: panelsY)' in scroll
    assert 'y: panelsY - searchSize.height - 2.0' in scroll
    assert 'channels[0] += restingTopInset' in block(host, 'public func referenceTimeline(')
    engine = components / 'CoreList/CoreListDemo'
    assert 'if topLoaded { return 0 }' in block((engine / 'PhysicsScrollCore.swift').read_text(), 'func containerOrigin(')
    core = (engine / 'CoreVirtualListView.swift').read_text()
    for member in ('currentScrollOffset', 'viewportAnimationOffset', 'scrollGestureHostView'):
        assert 'public var ' + member + ':' in core
    fixture = (Path(__file__).with_name('tests') / 'NagramiXChatFolderBar.swift').read_text()
    return (fixture.replace('// RULES', '\n'.join(block(rules, marker) for marker in (
                'public enum ChatListV2ScrollOffset:', 'public enum ChatListV2HeaderMetrics',
                'public func chatListV2HeaderInput(', 'public func chatListV2SnapTarget(')))
            .replace('// MATCH', block(folders, 'public func chatListV2MatchedOffset('))
            .replace('// LAYOUT', block(header, 'private struct CurrentLayout {'))
            .replace('// POSITION', scroll[scroll.index('let visibleSize ='):scroll.index('let previousHeight =')])
            .replace('// LIST', '\n'.join(block(host, marker) for marker in (
                'public var offset:', 'public var settledOffset:', 'private func scrollOffset(settled:',
                'private func reportPass(', 'private func reportOnceSettled(')))
            .replace('// FLIGHT', block(host, 'self.coreList.onScrollFlightChanged =')))


def compact_chat_list_test(source):
    chat_list = source / 'submodules/TelegramUI/Components/ChatList'
    screen = chat_list / 'ChatListV2Screen'
    page = (screen / 'Sources/ChatListV2PageData.swift').read_text()
    assert 'import NagramiXCore' in page.splitlines()
    assert '"//submodules/NagramiXCore:NagramiXCore"' in (screen / 'BUILD').read_text()
    assert 'extras, nagramiXCompactChatListSignal())' in page
    assert 'isPremium: isPremium, compactChatList: compactChatList)' in page
    assert 'ChatListV2RowContent(entry: entry, refreshRevision: refreshRevision)' in page
    settings = (source / 'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift').read_text()
    notification = next(line.strip() for line in settings.splitlines() if 'static let compactChatListChangedNotification =' in line)
    notify = block(settings, 'if previousCompactChatList != value.compactChatList')
    assert 'post(name: self.compactChatListChangedNotification' in notify
    assert settings.index('defaults.set(value.compactChatList,') < settings.index(notify)
    kit = source / 'submodules/SSignalKit/SwiftSignalKit/Source'
    core = [(kit / name).read_text() for name in ('Atomic.swift', 'Disposable.swift', 'Subscriber.swift')]
    core.append((kit / 'Signal.swift').read_text().split('@available(iOS 13.0', 1)[0])
    fixture = (Path(__file__).with_name('tests') / 'NagramiXCompactChatListRefresh.swift').read_text()
    for marker, body in {
        'NOTIFICATION_NAME': notification,
        'SIGNAL_KIT': '\n'.join(core),
        'COMPACT_SIGNAL': block(page, 'private func nagramiXCompactChatListSignal('),
        'ROW_REFRESH': (chat_list / 'ChatListV2Model/Sources/ChatListV2RowRefresh.swift').read_text(),
        'ROW_INPUTS': block(page, 'private struct ChatListV2RowRefreshInputs:'),
        'ROW_CONTENT': block(page, 'private struct ChatListV2RowContent:'),
    }.items():
        fixture = fixture.replace('// ' + marker, body)
    return fixture


def profile_metadata_test(source):
    peer_info = source / 'submodules/TelegramUI/Components/PeerInfo'
    model = peer_info / 'ProfileModel/Sources'
    ui = peer_info / 'ProfileScreen/Sources'
    component = (ui / 'ProfileScreenComponent.swift').read_text()
    screen = (ui / 'ProfileScreen.swift').read_text()
    interaction = (model / 'ProfileRowInteractions.swift').read_text()
    sharing = (ui / 'Actions/ProfileSharingHandler.swift').read_text()
    assert 'nagramiXProfileSettings.rows(for: component.data?.peer' in component
    assert 'isMediaOnly: snapshot.isMediaOnly)' in component
    assert 'infoRows(metadataRows + content.infoRows,' in component
    assert 'lhs.nagramiXProfileSettings != rhs.nagramiXProfileSettings' in component
    observer = block(screen, 'self.nagramiXProfileObserver = NotificationCenter.default.addObserver')
    assert 'NagramiXTabSettings.changedNotification' in observer and 'self.updatePageComponent()' in observer
    assert 'if let observer = self.nagramiXProfileObserver' in screen
    assert 'tap: .perform(.nagramiXCopyProfileId(id))' in interaction
    assert 'case let .nagramiXCopyProfileId(id):' in sharing
    assert 'UIPasteboard.general.string = String(id)' in sharing and 'strings.nagramiXProfileIdCopied)' in sharing
    for label in ('Contacts_Title', 'nagramiXMutualContact', 'nagramiXProfileId', 'nagramiXRegistrationDate', 'nagramiXApproximateRegistration(year)'):
        assert 'strings.' + label in component
    definitions = [block((model / name).read_text(), marker) for name, marker in (
        ('ProfileContent.swift', 'public enum ProfileInfoRow:'),
        ('ProfileBotContent.swift', 'public enum ProfileAboutButton:'),
    )]
    definitions.append((source / 'submodules/NagramiXCore/Sources/NagramiXPeerMetadata.swift').read_text())
    policy = block((ui / 'ProfileSnapshotAdapter.swift').read_text(), 'struct NagramiXProfileRowSettings:')
    fixture = (Path(__file__).with_name('tests') / 'NagramiXProfileV2Metadata.swift').read_text()
    return fixture.replace('// MODEL', '\n'.join(definitions)).replace('// POLICY', policy)


def validate_profile_avatar_visibility(source, swiftc, work):
    from album_editor import verify_stage_outputs
    plan = verify_stage_outputs(source, 'profile-avatar-visibility')
    for path in plan['outputs']:
        run([swiftc, '-frontend', '-parse', source / path])

    avatar_component = (source / 'submodules/TelegramUI/Components/AvatarComponent/Sources/AvatarComponent.swift').read_text()
    header = (source / 'submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/ProfileHeaderView.swift').read_text()
    renderer = (source / 'submodules/AvatarNode/Sources/PeerAvatar.swift').read_text()
    assert 'useProfilePhotoFallback: true' in block(header, 'func update(context: AccountContext, peer: EnginePeer?')
    assert 'useProfilePhotoFallback: Bool = false' in avatar_component
    assert 'avatarNodeResolvedImage(' in avatar_component
    assert 'previousComponent?.context !== component.context' in avatar_component
    assert 'self.disposable.set(nil)' in block(avatar_component, 'func clear()')
    assert 'self.imageLayer.clear()' in block(avatar_component, '\n            if profileSourceChanged {')
    assert 'self?.setPlaceholderSuspended(true)' in block(avatar_component, 'self.imageLayer.setSignal(photo, imageReady:')
    assert 'emptyColor == nil && decodedImage == nil' in renderer
    assert 'if requiresCompleteImage, let (_, type) = data, case .blurred = type' in renderer

    kit = source / 'submodules/SSignalKit/SwiftSignalKit/Source'
    signal_sources = ('Atomic.swift', 'Bag.swift', 'Disposable.swift', 'Subscriber.swift', 'Signal.swift',
                      'Queue.swift', 'Timer.swift', 'Signal_Combine.swift', 'Signal_Single.swift',
                      'Signal_Mapping.swift', 'Signal_Take.swift')
    operators = work / 'ProfileAvatarOperators.swift'
    operators.write_text('import Foundation\n' + '\n'.join(
        block((kit / name).read_text(), marker) for name, marker in (
            ('Signal_Timing.swift', 'public func delay<'),
            ('Signal_Dispatch.swift', 'public func deliverOn<T, E>(_ queue: Queue)'),
        )
    ))
    library = work / 'libSwiftSignalKit.a'
    cache = work / 'cache'
    run([swiftc, '-swift-version', '5', '-parse-as-library', '-emit-library', '-static', '-emit-module',
         '-module-name', 'SwiftSignalKit', '-module-cache-path', cache,
         '-emit-module-path', work / 'SwiftSignalKit.swiftmodule',
         *(kit / name for name in signal_sources), operators, '-o', library])

    fixture = (Path(__file__).with_name('tests') / 'NagramiXProfileAvatarVisibility.swift').read_text()
    probe = work / 'ProfileAvatarVisibility.swift'
    probe.write_text(fixture.replace('// PROFILE_AVATAR_IMAGE', block(avatar_component, 'private func firstProfileAvatarImage(')))
    for mode, flags in (('debug', []), ('optimized', ['-O'])):
        binary = work / f'ProfileAvatarVisibility-{mode}'
        run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors',
             '-module-cache-path', cache, '-I', work, *flags, probe, library, '-o', binary])
        print(mode, run([binary], timeout=30).stdout.strip(), flush=True)


def story_strip_test(source):
    chat_list = source / 'submodules/TelegramUI/Components/ChatList'
    screen = chat_list / 'ChatListV2Screen/Sources'
    component = (screen / 'ChatListV2ScreenComponent.swift').read_text()
    stories = (screen / 'ChatListV2ScreenStories.swift').read_text()
    host = (screen / 'ChatListV2HeaderHost.swift').read_text()
    settings = (source / 'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift').read_text()
    settings_update = block(settings, 'public static func update(_ transform: (inout NagramiXTabSettings)')
    assert settings_update.index('defaults.set(value.hideStories,') < settings_update.index('post(name: self.changedNotification')
    assert 'updateHideStories: { value in update { $0.hideStories = value } }' in (source / 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift').read_text()
    assert 'headerHost.storySubscriptions = component.shared.storySubscriptions' in component
    assert 'storySubscriptions = self.storySubscriptions\n' in host and 'self.storySubscriptions ?? EngineStorySubscriptions' not in host
    assert 'self.storySubscriptions != nil && chatListV2AllowsAvatarsExpansion' in host
    assert 'self.applyStorySubscriptions(storySubscriptions)' in stories and 'self.storiesReady.set(true)' in stories
    assert 'self.nagramiXStorySettingsObserver' in block((screen / 'ChatListV2Screen.swift').read_text(), '    deinit {')
    rules = (chat_list / 'ChatListV2Model/Sources/ChatListV2ScrollRules.swift').read_text()
    eligibility = (source / 'submodules/ChatListUI/Sources/ChatListControllerNode.swift').read_text()
    start = component.index('var nagramiXHideStories =')
    end = component.index('    /// The account\'s story subscriptions', start)
    fixtures = Path(__file__).with_name('tests')
    fixture = (fixtures / 'NagramiXStoryStripVisibility.swift').read_text()
    for marker, body in {
        'RULES': '\n'.join([block(rules, 'public enum ChatListV2ScrollOffset:'),
                            block(rules, 'public enum ChatListV2HeaderMetrics'),
                            block(rules, 'public struct ChatListV2StoriesPull:'),
                            (chat_list / 'ChatListV2Model/Sources/ChatListV2StoryOrder.swift').read_text(),
                            block(eligibility, 'public func shouldDisplayStoriesInChatListHeader(')]),
        'HEADER_STATE': component[start:end],
        'OBSERVE': block(stories, 'self.nagramiXStorySettingsObserver = NotificationCenter.default.addObserver'),
        'SUBSCRIPTIONS': block(stories, 'func applyStorySubscriptions('),
        'COLLAPSE_STRIP': block(component, 'func nagramiXHideStoryStrip()'),
        'COLLAPSE_PAGE': block((screen / 'ChatListV2PageView.swift').read_text(), 'func nagramiXCollapseStoryInset()'),
    }.items():
        fixture = fixture.replace('// ' + marker, body)
    return fixture


def broadcast_forum_test(source):
    tests = Path(__file__).with_name('tests')
    chat_list = source / 'submodules/ChatListUI/Sources'
    rows = (chat_list / 'Node/ChatListNode.swift').read_text()
    entries = (chat_list / 'Node/ChatListNodeEntries.swift').read_text()
    item = (chat_list / 'Node/ChatListItem.swift').read_text()
    controller = (chat_list / 'ChatListControllerNode.swift').read_text()
    sender = (source / 'submodules/TelegramUI/Sources/ChatControllerForwardMessages.swift').read_text()
    enqueue = (source / 'submodules/TelegramCore/Sources/PendingMessages/EnqueueMessage.swift').read_text()
    filters = (source / 'submodules/AccountContext/Sources/PeerSelectionController.swift').read_text()
    assert 'editing: editing,' in block(rows, 'private func chatListPeerSelectionRowItem(')
    assert 'self.interaction.peerSelected(chatPeer, nil, nil, nil, false)' in block(item, 'public func activate()')
    assert 'item.interaction.togglePeerSelected(mainPeer, nil)' in block(item, 'override public func tapped()')
    assert 'self?.nagramiXToggleInlineForum(peer) == true' in rows
    assert 'filter.insert(.nagramiXCopyDestinations)' in block(sender, 'if transferMode.copiesAsNew && !nagramiXOwnViewOnceCopy')
    callback = block(sender, 'controller.peerSelected =')
    assert 'nagramiXCopyThreadIds[peer.id] = threadId' in callback
    assert 'strongController.nagramiXSelectCopyRecipient(peer, threadId: threadId)' in callback
    assert 'child.nagramiXCopyRank = parent.nagramiXCopyRank' in block(rows, 'entries = entries.flatMap')
    assert 'return .nagramiXInlineTopic(peerEntry.peer.peerId, threadId)' in entries
    fixture = (tests / 'NagramiXBroadcastForumSelection.swift').read_text()
    for phase in ('Insert', 'Update'):
        mapping = block(rows, 'private func mapped' + phase + 'Entries(')
        closed = block(mapping, 'if let threadInfo, threadInfo.isClosed')
        assert 'threadInfo.isOwnedByMe || channel.hasPermission(.manageTopics)' in closed and 'enabled = false' in closed
        assert 'peerSelection: ChatListItem.PeerSelection(isEnabled: enabled,' in mapping
        assert 'nodeInteraction.togglePeerSelected(chatPeer, threadId)' in mapping
        container = next(line.strip() for line in mapping.splitlines() if 'let opensCopyContainer =' in line)
        rich_row = next(line for line in mapping.splitlines() if 'item: chatListPeerSelectionRowItem(' in line)
        editing = rich_row.split('editing: ', 1)[1].split(',', 1)[0]
        fixture = fixture.replace('// ' + phase.upper() + '_ROW', container + '\n    return ' + editing)

    support = (tests / 'NagramiXBroadcastTopicsTests.swift').read_text().split('@main struct Tests')[0]
    state = block(rows, 'public struct ChatListNodeState:')
    fields = [line.strip().replace('public ', '').replace('EnginePeer.Id', 'Int') for line in state.splitlines()
              if line.strip().startswith('public var nagramiXCopy')]
    support = support.replace('struct SelectionState {', 'struct SelectionState {\n' + '\n'.join(fields))
    inline = (tests / 'NagramiXBroadcastInlineTests.swift').read_text()
    for marker, body in {
        'FILTER': block(filters, 'public struct ChatListNodePeersFilter:'),
        'ENQUEUE_METHODS': '\n'.join(block(enqueue, 'public func ' + method + '(').replace('public ', '')
                                    for method in ('withUpdatedThreadId', 'withUpdatedReplyToMessageId')),
        'HANDOFF': block(controller, 'if self.nagramiXPreserveCopyRecipients,'),
        'COMPARE': block(entries, 'if case let .PeerEntry(left) = lhs, case let .PeerEntry(right) = rhs,\n           let leftRank'),
        'TOPIC_HOST': block(inline, 'final class TopicHost'),
        'TOPIC_TAP': block(rows, 'if let threadId, case let .peers(filter, _, _, _, _, _, _) = strongSelf.mode,'),
        'ADDRESS': block(sender, 'if transferMode.copiesAsNew, let threadId = destinationThreadIds[peer.id]'),
    }.items():
        fixture = fixture.replace('// ' + marker, body)
    return support + fixture


def youtube_watch_checks(source, swiftc, work):
    tests = Path(__file__).with_name('tests')
    video = source / 'submodules/TelegramUniversalVideoContent/Sources'
    content = (video / 'WebEmbedVideoContent.swift').read_text()
    gallery = (source / 'submodules/GalleryUI/Sources/Items/UniversalVideoGalleryItem.swift').read_text()
    assert 'combineLatest(self.playerNode.ready, self.youtubeAvailability.get())' in content
    assert 'self?.imageNode.isHidden = ready && !availability.showsPoster' in content
    assert 'WebBrowser_AuthChallenge_Title("YouTube")' in block(gallery, 'private func nagramiXLayoutYoutubeFeedback(')
    assert 'self.nagramiXYoutubeAvailability.requiresExternalPlayback' in block(gallery, '@objc private func nagramiXOpenYoutube()')
    assert 'guard self.nagramiXYoutubeAvailability.isWatchPage' in block(gallery, 'private func nagramiXCheckReplacement(')
    for fixture in ('NagramiXYoutubeWatchSignIn.cjs', 'NagramiXYoutubeWatchPage.cjs'):
        print(run(['node', tests / fixture, video / 'WebEmbedPlayerNode.swift']).stdout.strip())
    for resource in ('Youtube.html', 'YoutubeUserScript.js'):
        shutil.copyfile(source / 'submodules/TelegramUI/Resources/WebEmbed' / resource, work / resource)
    controller = youtube_controller_host((video / 'YoutubeEmbedImplementation.swift').read_text())
    return execute(swiftc, work, 'YoutubeWatchSignIn', controller + (tests / 'NagramiXYoutubeWatchSignIn.swift').read_text())


def settings_v2_entry_test(source):
    components = source / 'submodules/TelegramUI/Components'
    legacy = (components / 'PeerInfo/PeerInfoScreen/Sources/PeerInfoSettingsItems.swift').read_text()
    legacy_order = block(legacy, 'enum SettingsSection:')
    assert 'case phone\n    case nagramix\n    case myProfile' in legacy_order
    assert 'text: presentationData.strings.nagramiXSettingsTitle, icon: PresentationResourcesSettings.nagramiXSettings' in legacy
    views = components / 'PeerInfo/ProfileScreen/Sources/Settings'
    rows = (views / 'SettingsRowViews.swift').read_text()
    actions = (views / 'SettingsActions.swift').read_text()
    assert 'disclosure("nagramix", icon: PresentationResourcesSettings.nagramiXSettings, title: strings.nagramiXSettingsTitle, destination: .nagramiX)' in rows
    assert 'case .nagramiX:\n            self.trimPush(nagramiXSettingsController(context: context))' in actions
    model = (components / 'Settings/SettingsModel/Sources/SettingsRows.swift').read_text()
    return model + '''
@main struct SettingsEntryChecks {
    static func main() {
        for showSuggestion in [false, true] {
            for otherAccounts in [false, true] {
                var facts = SettingsFacts()
                facts.suggestion = showSuggestion ? .validatePhone : nil
                facts.otherAccounts = otherAccounts ? [SettingsAccount(id: 7, unread: 2)] : []
                let sections = settingsSections(facts)
                var prefix: [SettingsSection] = [.edit]
                if showSuggestion { prefix.append(.phone) }
                prefix.append(.nagramiX)
                if otherAccounts { prefix.append(.accounts) }
                prefix.append(.myProfile)
                precondition(Array(sections.map(\\.section).prefix(prefix.count)) == prefix)
                precondition(sections.filter({ $0.rows.contains(.nagramiX) }).map(\\.section) == [.nagramiX])
                precondition(sections.first(where: { $0.section == .nagramiX })?.rows == [.nagramiX])
            }
        }
        precondition(SettingsSection.myProfile.rawValue == 3 && SettingsSection.support.rawValue == 11)
        print("Settings V2 NagramiX card placement and stable IDs passed in four section layouts")
    }
}
'''


def validate_default_font(source, swiftc):
    import json
    from album_editor import verify_stage_outputs
    from app_font_resources import validate_fonts
    from app_font_selection_runtime import MODEL, ROOT, fixture

    transfer = 'submodules/SettingsUI/Sources/NagramiXSettingsTransferController.swift'
    plan = verify_stage_outputs(source, 'default-font')
    assert set(plan['outputs']) == {MODEL, transfer}
    run([swiftc, '-frontend', '-parse', source / MODEL, source / transfer])
    assert 'return .font(value as? String ?? NagramiXFontSettings.defaultFontId)' in (source / transfer).read_text()
    registry = json.loads((ROOT / 'ios/app_font_selection/fonts.json').read_text())
    assert {item['postscript'] for item in registry['fonts'] if item['postscript'].startswith('PTAstraSerif-')} == {
        'PTAstraSerif-Regular', 'PTAstraSerif-Bold', 'PTAstraSerif-Italic', 'PTAstraSerif-BoldItalic'}
    print(validate_fonts(source, registry), flush=True)
    with tempfile.TemporaryDirectory(prefix='nagramix-default-font-') as name:
        probe = fixture(source, 'NagramiXDefaultFont.swift')
        for result in execute(swiftc, Path(name), 'DefaultFont', probe):
            print(result['mode'], result['output'], flush=True)


def check_settings_arguments(settings):
    """Swift's synthesized memberwise initializer requires declaration order."""
    declaration = block(settings, 'private struct NagramiXSettingsControllerArguments {')
    initializer = settings.split('let arguments = NagramiXSettingsControllerArguments(', 1)[1].split('\n    )', 1)[0]
    fields = re.findall(r'^    let (\w+):', declaration, re.M)
    labels = re.findall(r'^        (\w+):', initializer, re.M)
    assert fields and fields == labels, (
        'NagramiXSettingsControllerArguments: expected and supplied argument labels differ',
        len(fields), len(labels), [(a, b) for a, b in zip(fields, labels) if a != b])
    print('Settings argument order verified:', len(labels), flush=True)


def validate(source, swiftc):
    settings_screen = (source / 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift').read_text()
    check_settings_arguments(settings_screen)
    validate_default_font(source, swiftc)
    from validate_appearance_reset import validate as validate_appearance_reset
    validate_appearance_reset(source, swiftc)
    from validate_photo_metadata import validate as validate_photo_metadata
    validate_photo_metadata(source, swiftc)
    from validate_message_translucency import validate as validate_translucency
    validate_translucency(source, swiftc)
    from validate_square_chat_avatars import validate as validate_square_avatars
    validate_square_avatars(source, swiftc)
    from validate_hidden_chats import validate as validate_hidden
    validate_hidden(source, swiftc)
    with tempfile.TemporaryDirectory(prefix='nagramix-motion-bake-') as name:
        for result in execute(swiftc, Path(name), 'ChatFolderBar', chat_folder_bar_test(source)):
            print(result['mode'], result['output'], flush=True)
        for result in execute(swiftc, Path(name), 'MotionBakeClock', motion_bake_clock_test(source)):
            print(result['mode'], result['output'], flush=True)
    from validate_album_editor import validate as validate_album
    validate_album(source, swiftc)
    from validate_settings_transfer_recovery import validate as validate_transfer_recovery
    validate_transfer_recovery(source, swiftc)
    from validate_telegram_13_5_tab_order import validate as validate_tab_order
    from validate_telegram_13_5_browser import validate as validate_browser
    validate_tab_order(source, swiftc)
    validate_browser(source, swiftc)
    from validate_settings_cards import validate as validate_cards
    validate_cards(source, swiftc)
    from validate_telegram_13_5_other_runtime import validate as validate_other_runtime
    validate_other_runtime(source, Path(swiftc))
    from validate_telegram_13_5_interface_settings import validate as validate_interface_settings
    validate_interface_settings(source, swiftc)
    from validate_telegram_13_5_proxy_button import validate as validate_proxy_button
    validate_proxy_button(source, swiftc)
    from validate_telegram_13_5_proxy_activation import validate as validate_proxy_activation
    validate_proxy_activation(source, swiftc)
    validate_bot_delete(source, swiftc)
    validate_startup_localization(source, swiftc)
    validate_post_clipboard(source, swiftc)
    filter_source = source / 'submodules/AccountContext/Sources/PeerSelectionController.swift'
    pasteboard = source / 'submodules/Pasteboard/Sources/Pasteboard.swift'
    fixtures = Path(__file__).with_name('tests') / 'NagramiXInterfaceUpgrade.swift'
    code = fixtures.read_text().replace('// FILTER', block(filter_source.read_text(), 'public struct ChatListNodePeersFilter:'))
    code = code.replace('// CLIPBOARD', block(pasteboard.read_text(), 'public func messageTextPasteboardItem('))
    ui = source / 'submodules/TelegramUI/Sources'
    tab_bar = (source / 'submodules/TabBarUI/Sources/TabBarContollerNode.swift').read_text()
    assert '.hideNews(settings.hideNews)' in settings_screen
    assert 'updateHideNews: { value in update { $0.hideNews = value } }' in settings_screen
    news_screen = source / 'submodules/TelegramUI/Components/News/NewsScreen'
    news = (news_screen / 'Sources/NewsScreen.swift').read_text()
    assert 'import NagramiXCore' in news.splitlines() and '"//submodules/NagramiXCore:NagramiXCore"' in (news_screen / 'BUILD').read_text()
    news_menu = block(news, 'private func moreMenuItems()')
    assert 'strings.nagramiXHideNewsAction' in news_menu and 'NagramiXTabSettings.update { $0.hideNews = true }' in news_menu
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
    restored_messages = 'let selectedMessages = nagramiXContextTransferMessages(' in menu
    transfer_start = '        let selectedMessages = nagramiXContextTransferMessages(' if restored_messages else '        let transferMessages = nagramiXContextTransferMessages('
    transfer = menu[menu.index(transfer_start):menu.index('        let canExportHistory')]
    assert 'strings.Conversation_ContextMenuForward' not in menu and 'triggerDebugSendLogsUI(' not in menu
    replacement = block(menu, 'private func ephemeralReplacementContextMenuItems(')
    assert 'strings.nagramiXForwardWithAuthor' in replacement and 'interfaceInteraction.forwardMessages([replacementMessage])' in replacement
    authorless = block(handlers, 'forwardMessagesWithoutSource: { [weak self]')
    if restored_messages:
        assert 'transferMode: needsCopy ? .copyToSingleRecipient : .forwardWithoutSource' in authorless
        assert '$0.nagramiXRequiresFreeContentCopy || nagramiXCanUseTemporaryMediaActions($0)' in authorless
    else:
        assert 'transferMode: .forwardWithoutSource' in authorless
    assert 'transferMode: .copyAsNew' in block(handlers, 'copyMessagesWithoutSource: { [weak self]')
    assert 'strongSelf.forwardMessages(messageIds: forwardMessageIds)' in block(handlers, '}, forwardMessages: { [weak self]')
    getter_source = (source / 'submodules/NagramiXCore/Sources/NagramiXPresentationStrings.swift').read_text()
    action_names = ('ForwardWithAuthor', 'ForwardWithoutAuthor', 'BroadcastMessages')
    getters = [block(getter_source, 'var nagramiX' + key + ':') for key in action_names]
    catalog = (source / 'submodules/NagramiXCore/Resources/ru.lproj/Localizable.strings').read_text()
    for key, title in zip(action_names, ('Репост', 'Переслать', 'Рассылка')):
        assert f'"NagramiX.Context.{key}" = "{title}";' in catalog
    menu_test = (Path(__file__).with_name('tests') / 'NagramiXMessageContextActions.swift').read_text()
    if restored_messages:
        from validate_telegram_13_5_messages import context_actions_fixture
        parity, menu_test = context_actions_fixture(parity, menu_test)
    repost_helper = 'private func nagramiXAllowsRepostFromChannel('
    if repost_helper in menu:
        assert 'if nagramiXAllowsRepostFromChannel(replacementMessage)' in replacement
        parity = parity.replace('struct PeerId: Equatable', 'struct PeerId: Hashable')
        parity = parity.replace('var ordinary = true', 'var peers: [PeerId: Any] = [:]\n    var text = ""\n    var ordinary = true')
        parity = parity.replace('static let CloudGroup = 5', 'static let CloudGroup = 5; static let CloudChannel = 6')
        parity = parity.replace('class TelegramChannel {}', '''class TelegramChannel {
    enum Info { case broadcast, group }
    var info: Info = .broadcast
    var addressName: String?
}''')
        parity += '\n' + block(menu, repost_helper) + '\n'
        menu_test = menu_test.replace('    var sent: [[MessageId]] = []', '    var sent: [[MessageId]] = []\n    var sentText: [[String]] = []')
        menu_test = menu_test.replace('sent.append(messages.map(\\.id))', 'sent.append(messages.map(\\.id)); sentText.append(messages.map(\\.text))')
        menu_test = menu_test.replace('    // CLOSED_CHANNEL_REPOST', '''    let channelId = PeerId(namespace: Namespaces.Peer.CloudChannel)
    let channel = TelegramChannel()
    var privatePost = Message(id: .init(peerId: channelId, namespace: Namespaces.Message.Cloud, id: 21))
    privatePost.peers[channelId] = channel
    privatePost.text = "Подпись альбома"
    var privatePhoto = Message(id: .init(peerId: channelId, namespace: Namespaces.Message.Cloud, id: 22))
    privatePhoto.peers[channelId] = channel
    let copyActions = Array(keys.dropFirst())
    let privateMenu = items(privatePhoto, [privatePost, privatePhoto])
    precondition(privateMenu.map(\\.text) == copyActions, "private broadcast cannot use native repost")
    FreeContentProbe.enabled = true
    privatePost.nagramiXRequiresFreeContentCopy = true
    privatePhoto.nagramiXRequiresFreeContentCopy = true
    let protectedChannelMenu = items(privatePhoto, [privatePost, privatePhoto], protected: true)
    precondition(protectedChannelMenu.map(\\.text) == copyActions, "protected private broadcast cannot use signed repost")
    for action in protectedChannelMenu { action.action?(nil) { _ in } }
    precondition(Array(calls.suffix(2)) == ["single", "broadcast"])
    precondition(Array(sent.suffix(2)) == Array(repeating: [privatePost.id, privatePhoto.id], count: 2))
    precondition(Array(sentText.suffix(2)) == Array(repeating: ["Подпись альбома", ""], count: 2))
    FreeContentProbe.enabled = false
    precondition(items(privatePhoto, [privatePost, privatePhoto], protected: true).isEmpty)
    privatePost.nagramiXRequiresFreeContentCopy = false
    privatePhoto.nagramiXRequiresFreeContentCopy = false
    precondition(items(text, [text, privatePost], all: true).map(\\.text) == copyActions)
    privatePost.peers = [:]
    precondition(items(privatePost, [privatePost]).map(\\.text) == copyActions)
    privatePost.peers[channelId] = channel
    channel.addressName = "public_channel"
    precondition(items(privatePost, [privatePost]).map(\\.text) == keys)
    channel.addressName = nil
    channel.info = .group
    precondition(items(privatePost, [privatePost]).map(\\.text) == keys)
    print("Closed channel menu: native and signed repost hidden, both copies receive the whole album and caption")''')
    parity += (menu_test.replace('// TRANSFER_ACTIONS', transfer)
               .replace('// ACTION_TITLES', '\n'.join(getters))
               .replace('// TRANSFER_SELECTION', block(menu, 'private func nagramiXContextTransferMessages(')))
    assert 'if !hideTopPanels, showsTranslationPanel,' in layout
    assert 'if richTranslationPage == nil {' in menu
    assert 'richTranslationPage == nil, !isCopyProtected, nagramiXCanProcessOrdinaryMessage(message)' not in menu
    assert 'NagramiXInlineTranslationRuntime.translate(context:' in menu
    assert 'NagramiXInlineTranslationRuntime.showOriginal(context:' in menu
    if restored_messages:
        assert 'if showTranscribe, NagramiXTranscriptionRuntime.handlesContext(message, context: context),' in menu
    else:
        assert 'if showTranscribe, nagramiXCanProcessOrdinaryMessage(message),' in menu
    assert 'NagramiXTranscriptionRuntime.startContext(context:' in menu
    assert 'NagramiXTranslationSettings.updateChat(key)' in block(handlers, 'toggleTranslation: {')
    assert 'nagramiXConfigureFormattingHost(inputView:' in layout
    assert 'nagramiXSnowView.bind(to:' in layout
    with tempfile.TemporaryDirectory(prefix='nagramix-13-5-interface-') as name:
        from profile_birthday_format import validate as validate_profile_birthday
        from profile_background_effect import validate as validate_profile_background
        from chat_wallpaper import validate as validate_chat_wallpaper
        from message_drafts import validate as validate_message_drafts
        from chat_list_blocked_previews import validate as validate_blocked_previews
        from storage_management import validate as validate_storage_management
        validate_profile_birthday(source, swiftc, Path(name))
        validate_profile_background(source, swiftc, Path(name))
        validate_chat_wallpaper(source, swiftc, Path(name))
        validate_message_drafts(source, swiftc, Path(name))
        validate_blocked_previews(source, swiftc, Path(name))
        validate_storage_management(source, swiftc, Path(name))
        checks = execute(swiftc, Path(name), 'InterfaceUpgrade', code)
        checks += execute(swiftc, Path(name), 'SettingsEntryV2', settings_v2_entry_test(source))
        checks += execute(swiftc, Path(name), 'ChatActionParity', parity)
        checks += execute(swiftc, Path(name), 'CompactChatListRefresh', compact_chat_list_test(source))
        checks += execute(swiftc, Path(name), 'ProfileV2Metadata', profile_metadata_test(source))
        validate_profile_avatar_visibility(source, swiftc, Path(name))
        checks += execute(swiftc, Path(name), 'StoryStripVisibility', story_strip_test(source))
        checks += execute(swiftc, Path(name), 'BroadcastForumSelection', broadcast_forum_test(source))
        checks += youtube_watch_checks(source, swiftc, Path(name))
        check_geometry(source, swiftc, Path(name), native_13_5=True)
        for result in checks:
            print(result['mode'], result['output'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
