"""Verify the filtered chat list against native models and SwiftSignalKit."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path

from original_video_mode_runtime import SIGNALS, signal_library
from retained_audio_on_device import PORT
from validate_local_copy_delivery import execute
from validate_quick_format import block

PATCH = PORT / 'blocked-chat-list-previews.patch'
CHAT_LIST = 'submodules/TelegramCore/Sources/TelegramEngine/Messages/ChatList.swift'
LOCATION = 'submodules/ChatListUI/Sources/Node/ChatListNodeLocation.swift'
FILTER = 'submodules/TelegramCore/Sources/NagramiXBlockedMessageFilter.swift'


@lru_cache(maxsize=1)
def checked_plan():
    plan = json.loads(PATCH.with_suffix('.json').read_text())
    base = json.loads((PORT / 'app-icon-materials.json').read_text())
    assert plan['upstream_pin'] == base['upstream_pin'] and plan['base_tree'] == base['native_tree']
    assert plan['inputs'].keys() == plan['outputs'].keys() == {CHAT_LIST, LOCATION}
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def validate(source, swiftc, work):
    for path, digest in checked_plan()['outputs'].items():
        assert hashlib.sha256((source / path).read_bytes()).hexdigest() == digest, path
    chat_list = (source / CHAT_LIST).read_text()
    location = (source / LOCATION).read_text()
    mapping = (source / (SIGNALS + 'Signal_Mapping.swift')).read_text()
    fixture = (Path(__file__).with_name('tests') / 'NagramiXBlockedChatListPreviews.swift').read_text()
    fixture = fixture.replace('// BLOCKED_AUTHOR_RULE', block((source / FILTER).read_text(), 'public static func shouldHide('))
    code = '\n'.join((
        'import Foundation',
        signal_library(source),
        (source / (SIGNALS + 'Bag.swift')).read_text(),
        block((source / (SIGNALS + 'Promise.swift')).read_text(), 'public final class ValuePromise<T: Equatable>'),
        block(mapping, 'private class DistinctUntilChangedContext<T>'),
        block(mapping, 'public func distinctUntilChanged<T: Equatable, E>'),
        chat_list[chat_list.index('public final class EngineChatList:'):chat_list.index('public extension EngineChatList.Group')],
        block(location, 'public enum ChatListNodeLocation:'),
        block(location, 'public struct ChatListNodeViewUpdate'),
        block(location, 'public func chatListViewForLocation('),
        fixture,
    ))
    for result in execute(swiftc, work, 'BlockedChatListPreviews', code):
        print(result['mode'], result['output'], flush=True)
