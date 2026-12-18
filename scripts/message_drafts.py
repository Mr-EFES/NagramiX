"""Check the account-local drafts page and restore earlier source checkpoints."""
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from chat_list_blocked_previews import PATCH as BLOCKED_PREVIEWS_PATCH, checked_plan as blocked_previews_plan
from retained_audio_on_device import PORT, peel_stages
from settings_transfer import previous_bytes as before_settings_transfer
from storage_management import peel as peel_storage_management, previous_bytes as before_storage_management
from validate_local_copy_delivery import execute, run
from validate_localization_standard import strings
from validate_quick_format import block

PATCH = PORT / 'message-drafts.patch'
ENGINE_PATCH = PORT / 'message-drafts-engine.patch'
RANGE_PATCH = PORT / 'message-drafts-range.patch'
MEDIA_TIME_PATCH = PORT / 'message-drafts-media-time.patch'
CHAT_LIST = 'submodules/TelegramCore/Sources/TelegramEngine/Messages/ChatList.swift'
ROW = 'submodules/ChatListUI/Sources/Node/ChatListItem.swift'
ENTRIES = 'submodules/ChatListUI/Sources/Node/ChatListNodeEntries.swift'
NODE = 'submodules/ChatListUI/Sources/Node/ChatListNode.swift'
TABLE = 'submodules/Postbox/Sources/PeerChatInterfaceStateTable.swift'
ENGINE = 'submodules/TelegramCore/Sources/TelegramEngine/Messages/TelegramEngineMessages.swift'
LOCATION = 'submodules/ChatListUI/Sources/Node/ChatListNodeLocation.swift'
LABELS = PORT / 'message-drafts-localization.json'
VIEW = 'submodules/Postbox/Sources/ChatListDraftsView.swift'
PREDICATE = 'submodules/Postbox/Sources/ChatListView.swift'
FOLDER = 'submodules/ChatListUI/Sources/NagramiXDraftFolder.swift'
PAGE_STATE = 'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2FolderState.swift'
SETTINGS = 'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift'
UI = 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift'


@lru_cache(maxsize=1)
def checked_plan():
    plan = json.loads(PATCH.with_suffix('.json').read_text())
    base = json.loads((PORT / 'chat-video-wallpaper.json').read_text())
    assert plan['upstream_pin'] == base['upstream_pin'] and plan['base_tree'] == base['native_tree']
    assert plan['inputs'].keys() == plan['outputs'].keys()
    assert {path for path, digest in plan['inputs'].items() if digest is None} == {FOLDER, VIEW}
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    assert hashlib.sha256(LABELS.read_bytes()).hexdigest() == plan['localization_sha256']
    return plan


@lru_cache(maxsize=1)
def engine_plan():
    plan = json.loads(ENGINE_PATCH.with_suffix('.json').read_text())
    assert set(plan['outputs']) == set(plan['inputs']) == {FOLDER, LOCATION, ENGINE}
    assert hashlib.sha256(ENGINE_PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


@lru_cache(maxsize=1)
def range_plan():
    plan = json.loads(RANGE_PATCH.with_suffix('.json').read_text())
    assert plan['upstream_pin'] == engine_plan()['upstream_pin']
    assert plan['base_tree'] == engine_plan()['native_tree']
    assert plan['inputs'] == {TABLE: checked_plan()['outputs'][TABLE]}
    assert set(plan['outputs']) == {TABLE}
    assert hashlib.sha256(RANGE_PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


@lru_cache(maxsize=1)
def media_time_plan():
    plan = json.loads(MEDIA_TIME_PATCH.with_suffix('.json').read_text())
    assert plan['upstream_pin'] == range_plan()['upstream_pin']
    assert plan['base_tree'] == range_plan()['native_tree']
    assert plan['inputs'].keys() == plan['outputs'].keys() == {CHAT_LIST, ROW, ENTRIES, NODE}
    assert hashlib.sha256(MEDIA_TIME_PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def draft_fixes():
    return [(blocked_previews_plan(), BLOCKED_PREVIEWS_PATCH), (media_time_plan(), MEDIA_TIME_PATCH),
            (range_plan(), RANGE_PATCH), (engine_plan(), ENGINE_PATCH)]


def peel(source, env, paths):
    plan = checked_plan()
    paths = set(paths)
    # Remove later chat-list changes before checking the draft fix digests.
    previous = peel_storage_management(source, env, paths)
    previous.update(peel_stages(source, env, paths, draft_fixes()))
    previous.update(peel_stages(source, env, paths & {path for path, digest in plan['inputs'].items() if digest},
                               [(plan, PATCH)]))
    return previous


def previous_bytes(source, path, data):
    data = before_storage_management(source, path, data)
    plan = checked_plan()
    digest = hashlib.sha256(data).hexdigest()
    matches_fix = any(digest == fix['outputs'].get(path) for fix, _ in draft_fixes())
    matches_existing_draft = plan['inputs'].get(path) and digest == plan['outputs'][path]
    if not (matches_fix or matches_existing_draft):
        return data
    with tempfile.TemporaryDirectory(prefix='before-message-drafts-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        blob = subprocess.check_output(['git', 'hash-object', '-w', '--stdin'], input=data, cwd=source, env=env).decode().strip()
        run(['git', 'update-index', '--add', '--cacheinfo', '100644', blob, path], cwd=source, env=env)
        return peel(source, env, [path])[path]


def validate(source, swiftc, work):
    plan = checked_plan()
    outputs = (plan['outputs'] | engine_plan()['outputs'] | range_plan()['outputs']
               | media_time_plan()['outputs'] | blocked_previews_plan()['outputs'])
    for path, digest in outputs.items():
        assert hashlib.sha256(before_settings_transfer(source, path, (source / path).read_bytes())).hexdigest() == digest, path
    run([swiftc, '-frontend', '-parse', *[source / path for path in outputs if path.endswith('.swift')]])

    labels = json.loads(LABELS.read_text())
    assert set(labels) == {'NagramiX.MessageDrafts.Tab', 'NagramiX.MessageDrafts.Settings'}
    languages = set(labels['NagramiX.MessageDrafts.Tab'])
    assert len(languages) == 71 and all(set(values) == languages for values in labels.values())
    for language in languages:
        catalog = strings(source / f'submodules/NagramiXCore/Resources/{language}.lproj/Localizable.strings')
        assert all(catalog[key] == values[language] for key, values in labels.items()), language

    settings = (source / SETTINGS).read_text()
    ui = (source / UI).read_text()
    assert 'defaults.set(value.messageDrafts, forKey: Key.messageDrafts)' in settings
    assert 'post(name: self.messageDraftsChangedNotification, object: nil)' in settings
    assert '.messageDrafts(settings.messageDrafts)' in ui
    assert 'updateMessageDrafts: { value in update { $0.messageDrafts = value } }' in ui
    folder = (source / FOLDER).read_text()
    assert 'return context.engine.messages.chatListDraftTimestamps() |> map { $0.count }' in folder
    run(['python3', source / 'build-system/Make/PostboxImportCheck.py', source])
    assert 'if let peerIds = self.filterPredicate?.exactPeerIds {' in (source / PREDICATE).read_text()
    drafts_tab = (source / PAGE_STATE).with_name('ChatListV2ScreenFolders.swift').read_text()
    assert 'order.insert(.filter(draftId), at: allPageIndex + 1)' in drafts_tab
    assert 'let previous = self.shared.lastRegularFolder' in drafts_tab

    fixture = (Path(__file__).with_name('tests') / 'NagramiXMessageDrafts.swift').read_text()
    # Compile the actual scan bounds against Postbox's key API even though the view uses an in-memory table.
    key = (source / TABLE).with_name('ValueBoxKey.swift').read_text()
    fixture = fixture.replace('/* KEY STORAGE */', block(key, 'private final class ValueBoxKeyImpl {'))
    fixture = fixture.replace('/* KEY INIT */', block(key, 'public init(length: Int)'))
    fixture = fixture.replace('/* KEY SET */', block(key, 'public func setInt64('))
    fixture = fixture.replace('/* KEY GET */', block(key, 'public func getInt64('))
    scan = block((source / TABLE).read_text(), 'func draftTimestamps()')
    fixture = fixture.replace('/* DRAFT RANGE */', scan[scan.index('let start ='):scan.index('var result:')])
    state = (source / PAGE_STATE).read_text().split('/// The root', 1)[1]
    fixture = fixture.replace('/* PAGE STATE */', '/// The root' + state)
    fixture = fixture.replace('/* VIEW */', (source / VIEW).read_text())
    fixture = fixture.replace('/* PREDICATE */', block((source / PREDICATE).read_text(), 'public struct ChatListFilterPredicate {'))
    fixture = fixture.replace('/* DRAFT PREDICATE */', block((source / ENGINE).read_text(), 'static func chatListDraftPredicate(peerIds:'))
    fixture = fixture.replace('/* DRAFT ID */', next(line for line in folder.splitlines() if 'static let id =' in line))
    getter = block(settings, 'public static var messageDraftsEnabled: Bool')
    fixture = fixture.replace('/* ENABLED */', getter.replace('UserDefaults.standard', 'draftDefaults'))
    for result in execute(swiftc, work, 'MessageDrafts', fixture):
        print(result['mode'], result['output'], flush=True)

    validate_media_time(source, swiftc, work)


def validate_media_time(source, swiftc, work):
    chat_list = (source / CHAT_LIST).read_text()
    row = (source / ROW).read_text()
    entries = (source / ENTRIES).read_text()
    node = (source / NODE).read_text()
    assert 'mediaDraftState = opaqueState.mediaDraftState' in chat_list
    assert 'mediaDraftTimestamp: mediaDraftState?.timestamp' in chat_list
    assert 'mediaDraftTimestamp: self.mediaDraftTimestamp' in chat_list
    assert 'mediaDraftTimestamp: entry.mediaDraftTimestamp' in entries
    for text in (chat_list, entries, row):
        assert 'self.mediaDraftTimestamp = mediaDraftTimestamp' in text
    for text in (chat_list, entries):
        assert 'lhs.mediaDraftTimestamp != rhs.mediaDraftTimestamp' in text
    for mapping in ('mappedInsertEntries', 'mappedUpdateEntries'):
        assert 'mediaDraftTimestamp: peerEntry.mediaDraftTimestamp' in block(node, 'private func ' + mapping + '(')

    core = source / 'submodules/TelegramCore/Sources'
    fixture = (Path(__file__).with_name('tests') / 'NagramiXMediaDraftTime.swift').read_text()
    fixture = fixture.replace('/* KEY */', (core / 'TelegramEngine/Utils/StringCodingKey.swift').read_text())
    fixture = fixture.replace('/* MEDIA TYPE */', block(chat_list, 'public enum MediaDraftContentType:'))
    media = (core / 'SyncCore/SyncCore_SynchronizeableChatInputState.swift').read_text()
    fixture = fixture.replace('/* STORED MEDIA */', block(media, 'public struct MediaDraftState:'))
    fixture = fixture.replace('/* DRAFT TIME */', block(row, 'var draftTimestamp: Int32?'))
    select_date = block(row, 'var rowTimestamp: Int32?')
    peer_case = select_date.split('case let .peer(peerData):')[1].rsplit('}', 1)[0]
    fixture = fixture.replace('/* PEER ROW TIME */', peer_case)
    for result in execute(swiftc, work, 'MediaDraftTime', fixture):
        print(result['mode'], result['output'], flush=True)
