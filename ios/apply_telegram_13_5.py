#!/usr/bin/env python3
"""Apply NagramiX components prepared against the official Telegram iOS 13.5 tree."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from apply_overlay import build_configuration, generate_app_icons

OVERLAY = Path(__file__).resolve().parent
PORT = OVERLAY / 'upstream_13_5'
PATCHES = ('mtproto-socket-streams.patch', 'editor-attachments.patch', 'client-components.patch',
           'branding-network.patch', 'chat-editor-integration.patch', 'interface-integration.patch',
           'contacts-playback.patch', 'ordinary-archive.patch', 'chat-history-playback.patch',
           'ordinary-message-processing.patch', 'stories-and-launch.patch', 'chat-state-integration.patch',
           'gallery-integration.patch', 'voice-transcription-ui.patch',
           'settings-screen-integration.patch', 'preview-reply-integration.patch',
           'ordinary-transfer.patch', 'transfer-entry-points.patch',
           'remaining-interface.patch', 'recording-and-onboarding.patch', 'crash-report-consent.patch',
           'history-and-thread-reads.patch', 'archive-selection.patch', 'legacy-photo-resolution.patch',
           'sdk-compile-compatibility.patch', 'sdk-module-compatibility.patch',
           'sdk-story-transcription.patch', 'settings-tab-account.patch', 'ordinary-author-selection.patch',
           'sdk-call-settings-and-history.patch', 'chat-preferences-and-actions.patch', 'ordinary-copy-delivery.patch',
           'debug-localization.patch', 'bottom-bar-search-removal.patch', 'compact-chat-list-refresh.patch',
           'profile-v2-metadata.patch', 'chat-list-v2-hide-stories.patch', 'broadcast-forum-selection.patch',
           'youtube-watch-sign-in.patch', 'expanded-caption-editor.patch', 'news-tab-visibility.patch',
           'message-context-actions.patch', 'gallery-title-centering.patch')
RETIRED_SETTING_LABELS = {key.encode() for key in json.loads((PORT / 'retired-settings.json').read_text())}


def settings_catalog(data, language, labels):
    remaining = RETIRED_SETTING_LABELS.copy()
    lines = []
    for line in data.splitlines(keepends=True):
        key = line.split(b'"', 2)[1] if line.startswith(b'"') else None
        if key in RETIRED_SETTING_LABELS:
            remaining.remove(key)
        else:
            lines.append(line)
    if remaining:
        raise ValueError(f'Unexpected settings catalog, missing keys {sorted(remaining)}')
    for label, translations in labels.items():
        key = json.dumps(label, ensure_ascii=False)
        value = json.dumps(translations[language], ensure_ascii=False)
        lines.append(f'{key} = {value};\n'.encode())
    return b''.join(lines)


def apply(source):
    source = source.resolve(strict=True)
    plan = json.loads((PORT / 'dependencies.json').read_text())
    templates = json.loads((PORT / 'component-templates.json').read_text())
    debug_labels = json.loads((PORT / 'debug-localization.json').read_text())
    catalog_labels = {'NagramiX.Debug.' + label: values for label, values in debug_labels.items()}
    catalog_labels.update(json.loads((PORT / 'news-tab-localization.json').read_text()))
    catalog_labels.update(json.loads((PORT / 'message-preview-localization.json').read_text()))
    message_plan = json.loads((PORT / 'message-functions-restoration.json').read_text())
    message_patch = PORT / 'message-functions-restoration.patch'
    if hashlib.sha256(message_patch.read_bytes()).hexdigest() != message_plan['patch_sha256']:
        raise ValueError('Message restoration patch changed')
    if message_plan['upstream_pin'] != plan['target_pin'] or message_plan['inputs'].keys() != message_plan['outputs'].keys():
        raise ValueError('Invalid message restoration checkpoint')
    consume_plan = json.loads((PORT / 'sdk-temporary-consume-operation.json').read_text())
    consume_patch = PORT / 'sdk-temporary-consume-operation.patch'
    consume_path = 'submodules/TelegramCore/Sources/State/SynchronizeConsumeMessageContentsOperation.swift'
    if (hashlib.sha256(consume_patch.read_bytes()).hexdigest() != consume_plan['patch_sha256']
            or consume_plan['upstream_pin'] != plan['target_pin']
            or set(consume_plan['inputs']) != {consume_path}
            or consume_plan['inputs'].keys() != consume_plan['outputs'].keys()):
        raise ValueError('Invalid temporary consume compatibility checkpoint')
    chat_plan = json.loads((PORT / 'sdk-chat-message-compatibility.json').read_text())
    chat_patch = PORT / 'sdk-chat-message-compatibility.patch'
    chat_paths = {'submodules/TelegramCore/Sources/Utils/NagramiXContentCopy.swift',
                  'submodules/TelegramUI/Sources/ChatController.swift',
                  'submodules/TelegramUI/Sources/ChatControllerNode.swift'}
    if (hashlib.sha256(chat_patch.read_bytes()).hexdigest() != chat_plan['patch_sha256']
            or chat_plan['upstream_pin'] != plan['target_pin']
            or set(chat_plan['inputs']) != chat_paths
            or chat_plan['inputs'].keys() != chat_plan['outputs'].keys()):
        raise ValueError('Invalid chat message compatibility checkpoint')
    selection_plan = json.loads((PORT / 'sdk-text-selection-typing.json').read_text())
    selection_patch = PORT / 'sdk-text-selection-typing.patch'
    selection_path = 'submodules/TelegramUI/Sources/ChatController.swift'
    if (hashlib.sha256(selection_patch.read_bytes()).hexdigest() != selection_plan['patch_sha256']
            or selection_plan['upstream_pin'] != plan['target_pin']
            or set(selection_plan['inputs']) != {selection_path}
            or selection_plan['inputs'].keys() != selection_plan['outputs'].keys()
            or selection_plan['inputs'][selection_path] != chat_plan['outputs'][selection_path]):
        raise ValueError('Invalid text selection typing checkpoint')
    clipboard_plan = json.loads((PORT / 'clipboard-post-restoration.json').read_text())
    clipboard_patch = PORT / 'clipboard-post-restoration.patch'
    clipboard_path = 'submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift'
    if (hashlib.sha256(clipboard_patch.read_bytes()).hexdigest() != clipboard_plan['patch_sha256']
            or clipboard_plan['upstream_pin'] != plan['target_pin']
            or set(clipboard_plan['inputs']) != {clipboard_path}
            or clipboard_plan['inputs'].keys() != clipboard_plan['outputs'].keys()
            or clipboard_plan['inputs'][clipboard_path] != message_plan['outputs'][clipboard_path]):
        raise ValueError('Invalid post clipboard restoration checkpoint')
    interaction_plan = json.loads((PORT / 'sdk-interaction-arguments-typing.json').read_text())
    interaction_patch = PORT / 'sdk-interaction-arguments-typing.patch'
    if (hashlib.sha256(interaction_patch.read_bytes()).hexdigest() != interaction_plan['patch_sha256']
            or interaction_plan['upstream_pin'] != plan['target_pin']
            or set(interaction_plan['inputs']) != {selection_path}
            or interaction_plan['inputs'].keys() != interaction_plan['outputs'].keys()
            or interaction_plan['inputs'][selection_path] != selection_plan['outputs'][selection_path]):
        raise ValueError('Invalid interaction argument typing checkpoint')
    parity_plan = json.loads((PORT / 'full-244-functional-parity.json').read_text())
    parity_patch = PORT / 'full-244-functional-parity.patch'
    if (hashlib.sha256(parity_patch.read_bytes()).hexdigest() != parity_plan['patch_sha256']
            or parity_plan['upstream_pin'] != plan['target_pin']
            or not parity_plan['inputs']
            or parity_plan['inputs'].keys() != parity_plan['outputs'].keys()):
        raise ValueError('Invalid message and media patch checkpoint')
    for name in parity_plan['inputs']:
        dest = Path(name)
        if dest.is_absolute() or '..' in dest.parts or '.git' in dest.parts or dest.as_posix() != name:
            raise ValueError(f'Invalid parity destination {name}')

    startup_plan = json.loads((PORT / 'startup-localization.json').read_text())
    startup_patch = PORT / 'startup-localization.patch'
    startup_paths = {
        'submodules/RMIntro/PublicHeaders/RMIntro/RMIntroViewController.h',
        'submodules/RMIntro/Sources/platform/ios/RMIntroViewController.m',
        'submodules/AuthorizationUI/Sources/AuthorizationSequenceSplashController.swift',
        'submodules/AuthorizationUI/Sources/AuthorizationSequenceController.swift',
    }
    if (hashlib.sha256(startup_patch.read_bytes()).hexdigest() != startup_plan['patch_sha256']
            or startup_plan['upstream_pin'] != plan['target_pin']
            or startup_plan['reference_package'] != 267
            or set(startup_plan['inputs']) != startup_paths
            or startup_plan['inputs'].keys() != startup_plan['outputs'].keys()):
        raise ValueError('Invalid startup localization checkpoint')

    bot_plan = json.loads((PORT / 'bot-delete-without-block-v2.json').read_text())
    bot_patch = PORT / 'bot-delete-without-block-v2.patch'
    bot_path = 'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenActionFlows.swift'
    if (hashlib.sha256(bot_patch.read_bytes()).hexdigest() != bot_plan['patch_sha256']
            or bot_plan['upstream_pin'] != plan['target_pin']
            or set(bot_plan['inputs']) != {bot_path}
            or bot_plan['inputs'].keys() != bot_plan['outputs'].keys()):
        raise ValueError('Invalid V2 bot deletion checkpoint')

    avatar_plan = json.loads((PORT / 'avatar-message-preview-v2.json').read_text())
    avatar_patch = PORT / 'avatar-message-preview-v2.patch'
    avatar_paths = {
        'submodules/ChatListUI/Sources/Node/ChatListNode.swift',
        'submodules/ChatListUI/Sources/Node/ChatListItem.swift',
        'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2PageInteractionHost.swift',
        'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenRowActions.swift',
    }
    if (hashlib.sha256(avatar_patch.read_bytes()).hexdigest() != avatar_plan['patch_sha256']
            or avatar_plan['upstream_pin'] != plan['target_pin']
            or set(avatar_plan['inputs']) != avatar_paths
            or avatar_plan['inputs'].keys() != avatar_plan['outputs'].keys()):
        raise ValueError('Invalid V2 avatar preview checkpoint')

    avatar_item = 'submodules/ChatListUI/Sources/Node/ChatListItem.swift'
    avatar_editing_plan = json.loads((PORT / 'sdk-avatar-row-editing.json').read_text())
    avatar_editing_patch = PORT / 'sdk-avatar-row-editing.patch'
    if (hashlib.sha256(avatar_editing_patch.read_bytes()).hexdigest() != avatar_editing_plan['patch_sha256']
            or avatar_editing_plan['upstream_pin'] != plan['target_pin']
            or avatar_editing_plan['inputs'] != {avatar_item: avatar_plan['outputs'][avatar_item]}
            or set(avatar_editing_plan['outputs']) != {avatar_item}):
        raise ValueError('Invalid V2 avatar row editing checkpoint')

    deleted_plan = json.loads((PORT / 'deleted-media-interactions.json').read_text())
    deleted_patch = PORT / 'deleted-media-interactions.patch'
    deleted_paths = {
        'submodules/TelegramUI/Sources/ChatController.swift',
        'submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift',
        'submodules/NagramiXTranscription/Sources/Runtime.swift',
        'submodules/SettingsUI/Sources/NagramiXSettingsController.swift',
    }
    if (hashlib.sha256(deleted_patch.read_bytes()).hexdigest() != deleted_plan['patch_sha256']
            or deleted_plan['upstream_pin'] != plan['target_pin']
            or set(deleted_plan['inputs']) != deleted_paths
            or deleted_plan['inputs'].keys() != deleted_plan['outputs'].keys()):
        raise ValueError('Invalid deleted media interaction checkpoint')

    voice_plan = json.loads((PORT / 'voice-file-export.json').read_text())
    voice_patch = PORT / 'voice-file-export.patch'
    voice_localization = PORT / 'voice-file-export-localization.json'
    voice_labels = json.loads(voice_localization.read_text())
    language_codes = {item['code'] for item in json.loads((OVERLAY / 'app_language_localization/languages.json').read_text())['languages']}
    voice_paths = {
        'submodules/TelegramUI/Sources/ChatController.swift',
        'submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift',
        'submodules/TelegramUI/Sources/Chat/NagramiXArchivedMediaSave.swift',
        'submodules/NagramiXCore/Sources/NagramiXPresentationStrings.swift',
    } | {f'submodules/NagramiXCore/Resources/{code}.lproj/Localizable.strings' for code in language_codes}
    if (hashlib.sha256(voice_patch.read_bytes()).hexdigest() != voice_plan['patch_sha256']
            or hashlib.sha256(voice_localization.read_bytes()).hexdigest() != voice_plan['localization_sha256']
            or voice_plan['upstream_pin'] != plan['target_pin']
            or set(voice_plan['inputs']) != voice_paths
            or voice_plan['inputs'].keys() != voice_plan['outputs'].keys()
            or set(voice_labels) != {'NagramiX.Archive.SaveFile'}
            or set(voice_labels['NagramiX.Archive.SaveFile']) != language_codes):
        raise ValueError('Invalid voice Files export checkpoint')

    proxy_plan = json.loads((PORT / 'proxy-button-v2.json').read_text())
    proxy_patch = PORT / 'proxy-button-v2.patch'
    proxy_paths = {
        'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2HeaderModel.swift',
        'submodules/ChatListUI/Sources/ChatListController.swift',
    }
    if (hashlib.sha256(proxy_patch.read_bytes()).hexdigest() != proxy_plan['patch_sha256']
            or proxy_plan['upstream_pin'] != plan['target_pin']
            or set(proxy_plan['inputs']) != proxy_paths
            or proxy_plan['inputs'].keys() != proxy_plan['outputs'].keys()):
        raise ValueError('Invalid V2 proxy button checkpoint')

    activation_plan = json.loads((PORT / 'proxy-icon-activation.json').read_text())
    activation_patch = PORT / 'proxy-icon-activation.patch'
    if (hashlib.sha256(activation_patch.read_bytes()).hexdigest() != activation_plan['patch_sha256']
            or activation_plan['upstream_pin'] != plan['target_pin']
            or set(activation_plan['inputs']) != {'submodules/TelegramUI/Sources/SharedAccountContext.swift'}
            or activation_plan['inputs'].keys() != activation_plan['outputs'].keys()):
        raise ValueError('Invalid proxy activation icon checkpoint')

    interface_plan = json.loads((PORT / 'interface-settings-v2.json').read_text())
    interface_patch = PORT / 'interface-settings-v2.patch'
    interface_paths = {
        'submodules/ChatListUI/Sources/Node/ChatListNodeLocation.swift',
        'submodules/ChatListUI/Sources/Node/ChatListNodeEntries.swift',
        'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2PageData.swift',
        'submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift',
    }
    if (hashlib.sha256(interface_patch.read_bytes()).hexdigest() != interface_plan['patch_sha256']
            or interface_plan['upstream_pin'] != plan['target_pin']
            or set(interface_plan['inputs']) != interface_paths
            or interface_plan['inputs'].keys() != interface_plan['outputs'].keys()):
        raise ValueError('Invalid V2 interface settings checkpoint')

    features_plan = json.loads((PORT / 'features-runtime-fixes.json').read_text())
    features_patch = PORT / 'features-runtime-fixes.patch'
    features_paths = {
        'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenComponent.swift',
        'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenStories.swift',
        'submodules/TelegramUI/Sources/ApplicationContext.swift',
        'submodules/TelegramCore/Sources/NagramiXGhostReadActions.swift',
        'submodules/TelegramCore/Sources/State/Core/SyncCoreReadStateExecutors.swift',
    }
    if (hashlib.sha256(features_patch.read_bytes()).hexdigest() != features_plan['patch_sha256']
            or features_plan['upstream_pin'] != plan['target_pin']
            or set(features_plan['inputs']) != features_paths
            or features_plan['inputs'].keys() != features_plan['outputs'].keys()):
        raise ValueError('Invalid Features runtime checkpoint')

    session_plan = json.loads((PORT / 'session-ios-platform.json').read_text())
    session_patch = PORT / 'session-ios-platform.patch'
    if (hashlib.sha256(session_patch.read_bytes()).hexdigest() != session_plan['patch_sha256']
            or session_plan['upstream_pin'] != plan['target_pin']
            or set(session_plan['inputs']) != {'submodules/MtProtoKit/Sources/MTApiEnvironment.m'}
            or session_plan['inputs'].keys() != session_plan['outputs'].keys()):
        raise ValueError('Invalid iOS session platform checkpoint')

    other_plan = json.loads((PORT / 'other-runtime-fixes.json').read_text())
    other_patch = PORT / 'other-runtime-fixes.patch'
    other_paths = {
        'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2HeaderHost.swift',
        'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenComponent.swift',
        'submodules/NagramiXTranscription/Sources/Preferences.swift',
    }
    if (hashlib.sha256(other_patch.read_bytes()).hexdigest() != other_plan['patch_sha256']
            or other_plan['upstream_pin'] != plan['target_pin']
            or set(other_plan['inputs']) != other_paths
            or other_plan['inputs'].keys() != other_plan['outputs'].keys()):
        raise ValueError('Invalid Other runtime checkpoint')

    crash_plan = json.loads((PORT / 'postbox-single-value-crash.json').read_text())
    crash_patch = PORT / 'postbox-single-value-crash.patch'
    crash_paths = {
        'submodules/Postbox/Sources/Utils/Encoder/AdaptedPostboxEncoder.swift',
        'submodules/Postbox/Sources/Utils/Encoder/AdaptedPostboxSingleValueEncodingContainer.swift',
        'submodules/Postbox/Sources/Utils/Decoder/AdaptedPostboxDecoder.swift',
        'submodules/Postbox/Sources/Utils/Decoder/AdaptedPostboxSingleValueDecodingContainer.swift',
    }
    if (hashlib.sha256(crash_patch.read_bytes()).hexdigest() != crash_plan['patch_sha256']
            or crash_plan['upstream_pin'] != plan['target_pin']
            or set(crash_plan['inputs']) != crash_paths
            or crash_plan['inputs'].keys() != crash_plan['outputs'].keys()):
        raise ValueError('Invalid Postbox single value checkpoint')

    speech_plan = json.loads((PORT / 'voice-transcription-followup.json').read_text())
    speech_patch = PORT / 'voice-transcription-followup.patch'
    speech_paths = {
        'submodules/NagramiXTranscription/Sources/Apple.swift',
        'submodules/NagramiXTranscription/Sources/AppleAnalyzer.swift',
        'submodules/NagramiXTranscription/Sources/Preferences.swift',
        'submodules/NagramiXTranscription/Sources/Runtime.swift',
        'submodules/TelegramUI/Components/Chat/ChatMessageInteractiveFileNode/Sources/ChatMessageInteractiveFileNode.swift',
        'submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift',
    }
    if (hashlib.sha256(speech_patch.read_bytes()).hexdigest() != speech_plan['patch_sha256']
            or speech_plan['upstream_pin'] != plan['target_pin']
            or set(speech_plan['inputs']) != speech_paths
            or speech_plan['inputs'].keys() != speech_plan['outputs'].keys()):
        raise ValueError('Invalid voice transcription checkpoint')

    replacement_plan = json.loads((PORT / 'unified-attachment-replacement.json').read_text())
    replacement_patch = PORT / 'unified-attachment-replacement.patch'
    replacement_paths = {
        'submodules/TelegramUI/Components/Chat/ChatInputMessageAccessoryPanel/Sources/ChatInputMessageAccessoryPanel.swift',
        'submodules/TelegramUI/Components/Chat/ChatMessageBubbleItemNode/Sources/ChatMessageBubbleItemNode.swift',
        'submodules/TelegramUI/Components/RichTextAttachmentScreen/Sources/RichTextAttachmentScreen.swift',
        'submodules/TelegramUI/Sources/Chat/ChatControllerLoadDisplayNode.swift',
        'submodules/TelegramUI/Sources/ChatController.swift',
        'submodules/TelegramUI/Sources/ChatControllerNode.swift',
        'submodules/TelegramUI/Sources/ChatControllerOpenAttachmentMenu.swift',
        'submodules/TelegramUI/Sources/ChatInterfaceStateAccessoryPanels.swift',
        'submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift',
    }
    if (hashlib.sha256(replacement_patch.read_bytes()).hexdigest() != replacement_plan['patch_sha256']
            or replacement_plan['upstream_pin'] != plan['target_pin']
            or set(replacement_plan['inputs']) != replacement_paths
            or replacement_plan['inputs'].keys() != replacement_plan['outputs'].keys()):
        raise ValueError('Invalid unified attachment replacement checkpoint')

    tab_order_plan = json.loads((PORT / "tab-order-settings.json").read_text())
    tab_order_patch = PORT / "tab-order-settings.patch"
    tab_order_localization = PORT / "tab-order-localization.json"
    tab_order_labels = json.loads(tab_order_localization.read_text())
    tab_order_paths = {
        'submodules/NagramiXCore/Sources/NagramiXTabOrder.swift',
        'submodules/SettingsUI/BUILD',
        'submodules/SettingsUI/Sources/NagramiXPercentageItem.swift',
        'submodules/SettingsUI/Sources/NagramiXSettingsController.swift',
        'submodules/SettingsUI/Sources/NagramiXSettingsGlyph.swift',
        'submodules/SettingsUI/Sources/NagramiXSnowDensityItem.swift',
        'submodules/SettingsUI/Sources/NagramiXTabOrderController.swift',
        'submodules/TelegramUI/Sources/TelegramRootController.swift',
    } | {f"submodules/NagramiXCore/Resources/{code}.lproj/Localizable.strings" for code in language_codes}
    if (hashlib.sha256(tab_order_patch.read_bytes()).hexdigest() != tab_order_plan["patch_sha256"]
            or hashlib.sha256(tab_order_localization.read_bytes()).hexdigest() != tab_order_plan["localization_sha256"]
            or tab_order_plan["upstream_pin"] != plan["target_pin"]
            or set(tab_order_plan["inputs"]) != tab_order_paths
            or tab_order_plan["inputs"].keys() != tab_order_plan["outputs"].keys()
            or set(tab_order_labels) != {"NagramiX.TabOrder.Title", "NagramiX.TabOrder.Edit", "NagramiX.TabOrder.Reset"}
            or any(set(values) != language_codes or not all(v.strip() for v in values.values()) for values in tab_order_labels.values())):
        raise ValueError("Invalid tab order settings checkpoint")

    tab_news_plan = json.loads((PORT / "tab-order-news-configuration.json").read_text())
    tab_news_patch = PORT / "tab-order-news-configuration.patch"
    tab_news_screen = "submodules/SettingsUI/Sources/NagramiXTabOrderController.swift"
    if (hashlib.sha256(tab_news_patch.read_bytes()).hexdigest() != tab_news_plan["patch_sha256"]
            or tab_news_plan["upstream_pin"] != plan["target_pin"]
            or tab_news_plan["base_tree"] != tab_order_plan["native_tree"]
            or tab_news_plan["inputs"] != {tab_news_screen: tab_order_plan["outputs"][tab_news_screen]}
            or set(tab_news_plan["outputs"]) != {tab_news_screen}):
        raise ValueError("Invalid tab order news configuration checkpoint")

    edit_controller_plan = json.loads((PORT / 'attachment-replacement-controller-api.json').read_text())
    edit_controller_patch = PORT / 'attachment-replacement-controller-api.patch'
    accessory_panel = 'submodules/TelegramUI/Sources/ChatInterfaceStateAccessoryPanels.swift'
    if (hashlib.sha256(edit_controller_patch.read_bytes()).hexdigest() != edit_controller_plan['patch_sha256']
            or edit_controller_plan['upstream_pin'] != plan['target_pin']
            or edit_controller_plan['base_tree'] != tab_news_plan['native_tree']
            or edit_controller_plan['inputs'] != {accessory_panel: replacement_plan['outputs'][accessory_panel]}
            or set(edit_controller_plan['outputs']) != {accessory_panel}):
        raise ValueError('Invalid attachment replacement controller API checkpoint')

    retained_audio_patch = PORT / 'retained-audio-on-device.patch'
    retained_audio_plan = json.loads(retained_audio_patch.with_suffix('.json').read_text())
    retained_audio_paths = {
        'submodules/NagramiXTranscription/BUILD',
        'submodules/NagramiXTranscription/Sources/Runtime.swift',
        'submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift',
        *{f'submodules/TelegramUI/Components/Chat/{node}/Sources/{node}.swift'
          for node in ('ChatMessageInteractiveFileNode', 'ChatMessageInteractiveInstantVideoNode')},
    }
    if (hashlib.sha256(retained_audio_patch.read_bytes()).hexdigest() != retained_audio_plan['patch_sha256']
            or retained_audio_plan['upstream_pin'] != plan['target_pin']
            or retained_audio_plan['base_tree'] != edit_controller_plan['native_tree']
            or set(retained_audio_plan['inputs']) != retained_audio_paths
            or retained_audio_plan['inputs'].keys() != retained_audio_plan['outputs'].keys()):
        raise ValueError('Invalid retained audio transcription checkpoint')

    closed_channel_patch = PORT / 'closed-channel-repost.patch'
    closed_channel_plan = json.loads(closed_channel_patch.with_suffix('.json').read_text())
    context_menu = 'submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift'
    if (hashlib.sha256(closed_channel_patch.read_bytes()).hexdigest() != closed_channel_plan['patch_sha256']
            or closed_channel_plan['upstream_pin'] != plan['target_pin']
            or closed_channel_plan['base_tree'] != retained_audio_plan['native_tree']
            or closed_channel_plan['inputs'] != {context_menu: retained_audio_plan['outputs'][context_menu]}
            or set(closed_channel_plan['outputs']) != {context_menu}):
        raise ValueError('Invalid closed channel repost checkpoint')

    settings_v2_patch = PORT / 'settings-v2-nagramix-position.patch'
    settings_v2_plan = json.loads(settings_v2_patch.with_suffix('.json').read_text())
    settings_v2_paths = {
        'submodules/TelegramUI/Components/Settings/SettingsModel/Sources/SettingsRows.swift',
        'submodules/TelegramUI/Components/Settings/SettingsModel/Tests/SettingsModelTests.swift',
        'submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/Settings/SettingsRowViews.swift',
    }
    if (hashlib.sha256(settings_v2_patch.read_bytes()).hexdigest() != settings_v2_plan['patch_sha256']
            or settings_v2_plan['upstream_pin'] != plan['target_pin']
            or settings_v2_plan['base_tree'] != closed_channel_plan['native_tree']
            or set(settings_v2_plan['inputs']) != settings_v2_paths
            or settings_v2_plan['inputs'].keys() != settings_v2_plan['outputs'].keys()):
        raise ValueError('Invalid Settings V2 NagramiX placement checkpoint')

    round_transcription_patch = PORT / 'round-video-transcription.patch'
    round_transcription_plan = json.loads(round_transcription_patch.with_suffix('.json').read_text())
    round_transcription_paths = {
        'submodules/NagramiXTranscription/Sources/Runtime.swift',
        'submodules/NagramiXTranscription/Sources/MediaPreparation.swift',
        'submodules/TelegramUI/Components/Chat/ChatMessageInteractiveInstantVideoNode/Sources/ChatMessageInteractiveInstantVideoNode.swift',
        context_menu,
    }
    if (hashlib.sha256(round_transcription_patch.read_bytes()).hexdigest() != round_transcription_plan['patch_sha256']
            or round_transcription_plan['upstream_pin'] != plan['target_pin']
            or round_transcription_plan['base_tree'] != settings_v2_plan['native_tree']
            or set(round_transcription_plan['inputs']) != round_transcription_paths
            or round_transcription_plan['inputs'].keys() != round_transcription_plan['outputs'].keys()):
        raise ValueError('Invalid round video transcription checkpoint')

    round_result_patch = PORT / 'round-video-transcription-result.patch'
    round_result_plan = json.loads(round_result_patch.with_suffix('.json').read_text())
    round_result_paths = round_transcription_paths - {context_menu, 'submodules/NagramiXTranscription/Sources/MediaPreparation.swift'}
    round_result_paths.update({
        'submodules/TelegramCore/Sources/TelegramEngine/Messages/Transcription.swift',
        'submodules/TelegramUI/Components/AudioTranscriptionButtonComponent/Sources/AudioTranscriptionButtonComponent.swift',
    })
    if (hashlib.sha256(round_result_patch.read_bytes()).hexdigest() != round_result_plan['patch_sha256']
            or round_result_plan['upstream_pin'] != plan['target_pin']
            or round_result_plan['base_tree'] != round_transcription_plan['native_tree']
            or set(round_result_plan['inputs']) != round_result_paths
            or round_result_plan['inputs'].keys() != round_result_plan['outputs'].keys()):
        raise ValueError('Invalid round video transcription result checkpoint')

    pip_completion_patch = PORT / 'pip-background-completion.patch'
    pip_completion_plan = json.loads(pip_completion_patch.with_suffix('.json').read_text())
    pip_completion_paths = {
        'submodules/GalleryUI/Sources/Items/UniversalVideoGalleryItem.swift',
        'submodules/TelegramUniversalVideoContent/Sources/WebEmbedPlayerNode.swift',
    }
    if (hashlib.sha256(pip_completion_patch.read_bytes()).hexdigest() != pip_completion_plan['patch_sha256']
            or pip_completion_plan['upstream_pin'] != plan['target_pin']
            or pip_completion_plan['base_tree'] != round_result_plan['native_tree']
            or set(pip_completion_plan['inputs']) != pip_completion_paths
            or pip_completion_plan['inputs'].keys() != pip_completion_plan['outputs'].keys()):
        raise ValueError('Invalid background PiP completion checkpoint')

    audio_resume_patch = PORT / 'video-background-audio-resume.patch'
    audio_resume_plan = json.loads(audio_resume_patch.with_suffix('.json').read_text())
    chunk_player = 'submodules/MediaPlayer/Sources/ChunkMediaPlayerV2.swift'
    if (hashlib.sha256(audio_resume_patch.read_bytes()).hexdigest() != audio_resume_plan['patch_sha256']
            or audio_resume_plan['upstream_pin'] != plan['target_pin']
            or audio_resume_plan['base_tree'] != pip_completion_plan['native_tree']
            or set(audio_resume_plan['inputs']) != {chunk_player}
            or audio_resume_plan['inputs'].keys() != audio_resume_plan['outputs'].keys()):
        raise ValueError('Invalid background video audio resume checkpoint')

    profile_birthday_patch = PORT / 'profile-birthday-format.patch'
    profile_birthday_plan = json.loads(profile_birthday_patch.with_suffix('.json').read_text())
    profile_birthday_paths = {
        'submodules/TelegramStringFormatting/Sources/PresenceStrings.swift',
        'submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoProfileItems.swift',
        'submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/ProfileSnapshotAdapter.swift',
    }
    if (hashlib.sha256(profile_birthday_patch.read_bytes()).hexdigest() != profile_birthday_plan['patch_sha256']
            or profile_birthday_plan['upstream_pin'] != plan['target_pin']
            or profile_birthday_plan['base_tree'] != audio_resume_plan['native_tree']
            or set(profile_birthday_plan['inputs']) != profile_birthday_paths
            or profile_birthday_plan['inputs'].keys() != profile_birthday_plan['outputs'].keys()):
        raise ValueError('Invalid profile birthday format checkpoint')

    article_patch = PORT / 'article-media-delivery.patch'
    article_plan = json.loads(article_patch.with_suffix('.json').read_text())
    article_paths = {
        'submodules/TelegramCore/Sources/PendingMessages/PendingMessageUploadedContent.swift',
        'submodules/TelegramCore/Sources/PendingMessages/UploadMediaToCloud.swift',
        'submodules/TelegramCore/Sources/State/MessageMediaPreuploadManager+Media.swift',
        'submodules/TelegramCore/Sources/State/MessageMediaPreuploadManager.swift',
        'submodules/TelegramCore/Sources/State/PendingMessageManager.swift',
        'submodules/TelegramUI/Components/RichTextAttachmentScreen/Sources/RichTextAttachmentScreen.swift',
    }
    if (hashlib.sha256(article_patch.read_bytes()).hexdigest() != article_plan['patch_sha256']
            or article_plan['upstream_pin'] != plan['target_pin']
            or article_plan['base_tree'] != profile_birthday_plan['native_tree']
            or set(article_plan['inputs']) != article_paths
            or article_plan['inputs'].keys() != article_plan['outputs'].keys()):
        raise ValueError('Invalid article media delivery checkpoint')

    profile_effect_patch = PORT / 'profile-background-effect.patch'
    profile_effect_plan = json.loads(profile_effect_patch.with_suffix('.json').read_text())
    profile_effect_localization = PORT / 'profile-background-localization.json'
    profile_effect_labels = json.loads(profile_effect_localization.read_text())
    profile_root = 'submodules/TelegramUI/Components/PeerInfo/'
    profile_effect_view = profile_root + 'PeerInfoCoverComponent/Sources/NagramiXProfileBackgroundEffectView.swift'
    profile_effect_paths = {
        profile_effect_view,
        profile_root + 'PeerInfoCoverComponent/BUILD',
        profile_root + 'PeerInfoScreen/Sources/PeerInfoHeaderNode.swift',
        profile_root + 'ProfileScreen/BUILD',
        profile_root + 'ProfileScreen/Sources/PageCore/ProfilePageCore.swift',
        profile_root + 'ProfileScreen/Sources/PageCore/ProfilePageCore+Pass.swift',
        'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift',
        'submodules/SettingsUI/Sources/NagramiXSettingsController.swift',
    }
    if (hashlib.sha256(profile_effect_patch.read_bytes()).hexdigest() != profile_effect_plan['patch_sha256']
            or hashlib.sha256(profile_effect_localization.read_bytes()).hexdigest() != profile_effect_plan['localization_sha256']
            or profile_effect_plan['upstream_pin'] != plan['target_pin']
            or profile_effect_plan['base_tree'] != article_plan['native_tree']
            or set(profile_effect_plan['inputs']) != profile_effect_paths
            or profile_effect_plan['inputs'].keys() != profile_effect_plan['outputs'].keys()
            or {path for path, digest in profile_effect_plan['inputs'].items() if digest is None} != {profile_effect_view}
            or set(profile_effect_labels) != {'NagramiX.Settings.Profiles.BackgroundEffect'}
            or any(set(values) != language_codes or not all(v.strip() for v in values.values()) for values in profile_effect_labels.values())):
        raise ValueError('Invalid profile background effect checkpoint')

    chat_wallpaper_patch = PORT / 'chat-wallpaper.patch'
    chat_wallpaper_plan = json.loads(chat_wallpaper_patch.with_suffix('.json').read_text())
    chat_wallpaper_localization = PORT / 'chat-wallpaper-localization.json'
    chat_wallpaper_labels = json.loads(chat_wallpaper_localization.read_text())
    chat_wallpaper_new_files = {
        'submodules/NagramiXCore/Sources/NagramiXChatWallpaperSettings.swift',
        'submodules/SettingsUI/Sources/NagramiXChatWallpaperController.swift',
        'submodules/WallpaperBackgroundNode/Sources/NagramiXChatWallpaperView.swift',
    }
    chat_wallpaper_paths = chat_wallpaper_new_files | {
        'submodules/SettingsUI/Sources/NagramiXSettingsController.swift',
        'submodules/TelegramUI/Sources/ChatController.swift',
        'submodules/TelegramUI/Sources/ChatControllerNode.swift',
        'submodules/WallpaperBackgroundNode/BUILD',
        'submodules/WallpaperBackgroundNode/Sources/WallpaperBackgroundNode.swift',
    }
    chat_wallpaper_keys = {
        'NagramiX.ChatWallpaper.' + key for key in ('Title', 'Mode', 'Gradient', 'Parallax', 'Video', 'PickPhoto', 'PickVideo')
    }
    if (hashlib.sha256(chat_wallpaper_patch.read_bytes()).hexdigest() != chat_wallpaper_plan['patch_sha256']
            or hashlib.sha256(chat_wallpaper_localization.read_bytes()).hexdigest() != chat_wallpaper_plan['localization_sha256']
            or chat_wallpaper_plan['upstream_pin'] != plan['target_pin']
            or chat_wallpaper_plan['base_tree'] != profile_effect_plan['native_tree']
            or set(chat_wallpaper_plan['inputs']) != chat_wallpaper_paths
            or chat_wallpaper_plan['inputs'].keys() != chat_wallpaper_plan['outputs'].keys()
            or {path for path, digest in chat_wallpaper_plan['inputs'].items() if digest is None} != chat_wallpaper_new_files
            or set(chat_wallpaper_labels) != chat_wallpaper_keys
            or any(set(values) != language_codes or not all(v.strip() for v in values.values()) for values in chat_wallpaper_labels.values())):
        raise ValueError('Invalid animated chat wallpaper checkpoint')

    tab_preview_patch = PORT / 'tab-order-chat-preview.patch'
    tab_preview_plan = json.loads(tab_preview_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(tab_preview_patch.read_bytes()).hexdigest() != tab_preview_plan['patch_sha256']
            or tab_preview_plan['upstream_pin'] != plan['target_pin']
            or tab_preview_plan['base_tree'] != chat_wallpaper_plan['native_tree']
            or tab_preview_plan['inputs'] != tab_news_plan['outputs']
            or set(tab_preview_plan['outputs']) != {tab_news_screen}):
        raise ValueError('Invalid tab order chat preview checkpoint')

    picker_draft_patch = PORT / 'picker-caption-draft.patch'
    picker_draft_plan = json.loads(picker_draft_patch.with_suffix('.json').read_text())
    picker_menu = 'submodules/TelegramUI/Sources/ChatControllerOpenAttachmentMenu.swift'
    if (hashlib.sha256(picker_draft_patch.read_bytes()).hexdigest() != picker_draft_plan['patch_sha256']
            or picker_draft_plan['upstream_pin'] != plan['target_pin']
            or picker_draft_plan['base_tree'] != tab_preview_plan['native_tree']
            or picker_draft_plan['inputs'] != {picker_menu: replacement_plan['outputs'][picker_menu]}
            or set(picker_draft_plan['outputs']) != {picker_menu}):
        raise ValueError('Invalid picker caption draft checkpoint')

    wallpaper_presentation_patch = PORT / 'chat-wallpaper-presentation.patch'
    wallpaper_presentation_plan = json.loads(wallpaper_presentation_patch.with_suffix('.json').read_text())
    wallpaper_presentation_paths = {
        'submodules/SettingsUI/Sources/NagramiXChatWallpaperController.swift',
        'submodules/TelegramUI/Sources/ChatController.swift',
        'submodules/WallpaperBackgroundNode/Sources/NagramiXChatWallpaperView.swift',
        'submodules/WallpaperBackgroundNode/Sources/WallpaperBackgroundNode.swift',
    }
    if (hashlib.sha256(wallpaper_presentation_patch.read_bytes()).hexdigest() != wallpaper_presentation_plan['patch_sha256']
            or wallpaper_presentation_plan['upstream_pin'] != plan['target_pin']
            or wallpaper_presentation_plan['base_tree'] != picker_draft_plan['native_tree']
            or wallpaper_presentation_plan['inputs'] != {path: chat_wallpaper_plan['outputs'][path] for path in wallpaper_presentation_paths}
            or set(wallpaper_presentation_plan['outputs']) != wallpaper_presentation_paths):
        raise ValueError('Invalid chat wallpaper presentation checkpoint')

    gradient_patch = PORT / 'chat-wallpaper-gradient.patch'
    gradient_plan = json.loads(gradient_patch.with_suffix('.json').read_text())
    gradient_localization = PORT / 'chat-wallpaper-gradient-localization.json'
    gradient_labels = json.loads(gradient_localization.read_text())
    gradient_paths = {
        'submodules/NagramiXCore/Sources/NagramiXChatWallpaperSettings.swift',
        'submodules/SettingsUI/Sources/NagramiXChatWallpaperController.swift',
        'submodules/WallpaperBackgroundNode/Sources/NagramiXChatWallpaperView.swift',
    }
    wallpaper_outputs = chat_wallpaper_plan['outputs'] | wallpaper_presentation_plan['outputs']
    if (hashlib.sha256(gradient_patch.read_bytes()).hexdigest() != gradient_plan['patch_sha256']
            or hashlib.sha256(gradient_localization.read_bytes()).hexdigest() != gradient_plan['localization_sha256']
            or gradient_plan['upstream_pin'] != plan['target_pin']
            or gradient_plan['base_tree'] != wallpaper_presentation_plan['native_tree']
            or gradient_plan['inputs'] != {path: wallpaper_outputs[path] for path in gradient_paths}
            or set(gradient_plan['outputs']) != gradient_paths
            or set(gradient_labels) != {'NagramiX.ChatWallpaper.' + key for key in (
                'Palette', 'ThemePalette', 'Twilight', 'North', 'Sunset', 'Slow', 'Normal', 'Fast')}
            or any(set(values) != language_codes or not all(v.strip() for v in values.values()) for values in gradient_labels.values())):
        raise ValueError('Invalid chat wallpaper gradient checkpoint')

    video_wallpaper_patch = PORT / 'chat-video-wallpaper.patch'
    video_wallpaper_plan = json.loads(video_wallpaper_patch.with_suffix('.json').read_text())
    video_wallpaper_localization = PORT / 'chat-video-wallpaper-localization.json'
    video_wallpaper_labels = json.loads(video_wallpaper_localization.read_text())
    video_view = 'submodules/TelegramUI/Components/Settings/WallpaperGridScreen/Sources/NagramiXVideoWallpaperController.swift'
    retired_wallpaper_page = 'submodules/SettingsUI/Sources/NagramiXChatWallpaperController.swift'
    if (hashlib.sha256(video_wallpaper_patch.read_bytes()).hexdigest() != video_wallpaper_plan['patch_sha256']
            or hashlib.sha256(video_wallpaper_localization.read_bytes()).hexdigest() != video_wallpaper_plan['localization_sha256']
            or video_wallpaper_plan['upstream_pin'] != plan['target_pin']
            or video_wallpaper_plan['base_tree'] != gradient_plan['native_tree']
            or video_wallpaper_plan['inputs'].keys() != video_wallpaper_plan['outputs'].keys()
            or {path for path, digest in video_wallpaper_plan['inputs'].items() if digest is None} != {video_view}
            or {path for path, digest in video_wallpaper_plan['outputs'].items() if digest is None} != {retired_wallpaper_page}
            or set(video_wallpaper_labels) != {'NagramiX.ChatWallpaper.Dimming'}
            or any(set(values) != language_codes or not all(v.strip() for v in values.values()) for values in video_wallpaper_labels.values())):
        raise ValueError('Invalid native video wallpaper checkpoint')

    drafts_patch = PORT / 'message-drafts.patch'
    drafts_plan = json.loads(drafts_patch.with_suffix('.json').read_text())
    drafts_localization = PORT / 'message-drafts-localization.json'
    drafts_labels = json.loads(drafts_localization.read_text())
    if (hashlib.sha256(drafts_patch.read_bytes()).hexdigest() != drafts_plan['patch_sha256']
            or hashlib.sha256(drafts_localization.read_bytes()).hexdigest() != drafts_plan['localization_sha256']
            or drafts_plan['upstream_pin'] != plan['target_pin']
            or drafts_plan['base_tree'] != video_wallpaper_plan['native_tree']
            or drafts_plan['inputs'].keys() != drafts_plan['outputs'].keys()
            or {path for path, digest in drafts_plan['inputs'].items() if digest is None} != {
                'submodules/ChatListUI/Sources/NagramiXDraftFolder.swift',
                'submodules/Postbox/Sources/ChatListDraftsView.swift',
            }
            or not all(drafts_plan['outputs'].values())
            or set(drafts_labels) != {'NagramiX.MessageDrafts.Tab', 'NagramiX.MessageDrafts.Settings'}
            or any(set(values) != language_codes or not all(v.strip() for v in values.values()) for values in drafts_labels.values())):
        raise ValueError('Invalid message drafts checkpoint')

    storage_patch = PORT / 'storage-management.patch'
    storage_plan = json.loads(storage_patch.with_suffix('.json').read_text())
    storage_localization = PORT / 'storage-management-localization.json'
    storage_labels = json.loads(storage_localization.read_text())
    if (hashlib.sha256(storage_patch.read_bytes()).hexdigest() != storage_plan['patch_sha256']
            or hashlib.sha256(storage_localization.read_bytes()).hexdigest() != storage_plan['localization_sha256']
            or storage_plan['upstream_pin'] != plan['target_pin']
            or storage_plan['base_tree'] != drafts_plan['native_tree']
            or storage_plan['inputs'].keys() != storage_plan['outputs'].keys()
            or {path for path, digest in storage_plan['inputs'].items() if digest is None} != {
                'submodules/NagramiXMediaSettings/Sources/NagramiXStorageFileSize.swift',
                'submodules/NagramiXTranscription/Sources/NagramiXTranscriptionModelStorage.swift',
                'submodules/SettingsUI/Sources/Data and Storage/NagramiXStorageController.swift',
                'submodules/SettingsUI/Sources/Data and Storage/NagramiXStorageManager.swift',
            }
            or not all(storage_plan['outputs'].values())
            or set(storage_labels) != {'NagramiX.Storage.' + key for key in ('Title', 'Used', 'Models', 'Cache', 'Archive', 'Free')}
            or any(set(values) != language_codes or not all(value.strip() and value.count('%@') == (1 if key.endswith(('.Free', '.Models')) else 0)
                   for value in values.values()) for key, values in storage_labels.items())):
        raise ValueError('Invalid storage management checkpoint')

    drafts_engine_patch = PORT / 'message-drafts-engine.patch'
    drafts_engine_plan = json.loads(drafts_engine_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(drafts_engine_patch.read_bytes()).hexdigest() != drafts_engine_plan['patch_sha256']
            or drafts_engine_plan['upstream_pin'] != plan['target_pin']
            or drafts_engine_plan['base_tree'] != storage_plan['native_tree']
            or drafts_engine_plan['inputs'].keys() != drafts_engine_plan['outputs'].keys()):
        raise ValueError('Invalid message drafts engine checkpoint')

    drafts_range_patch = PORT / 'message-drafts-range.patch'
    drafts_range_plan = json.loads(drafts_range_patch.with_suffix('.json').read_text())
    draft_table = 'submodules/Postbox/Sources/PeerChatInterfaceStateTable.swift'
    if (hashlib.sha256(drafts_range_patch.read_bytes()).hexdigest() != drafts_range_plan['patch_sha256']
            or drafts_range_plan['upstream_pin'] != plan['target_pin']
            or drafts_range_plan['base_tree'] != drafts_engine_plan['native_tree']
            or drafts_range_plan['inputs'] != {draft_table: drafts_plan['outputs'][draft_table]}
            or set(drafts_range_plan['outputs']) != {draft_table}):
        raise ValueError('Invalid message drafts range checkpoint')

    media_time_patch = PORT / 'message-drafts-media-time.patch'
    media_time_plan = json.loads(media_time_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(media_time_patch.read_bytes()).hexdigest() != media_time_plan['patch_sha256']
            or media_time_plan['upstream_pin'] != plan['target_pin']
            or media_time_plan['base_tree'] != drafts_range_plan['native_tree']
            or media_time_plan['inputs'].keys() != media_time_plan['outputs'].keys()):
        raise ValueError('Invalid media draft timestamp checkpoint')

    storage_size_patch = PORT / 'storage-file-size-metadata.patch'
    storage_size_plan = json.loads(storage_size_patch.with_suffix('.json').read_text())
    storage_size_path = 'submodules/NagramiXMediaSettings/Sources/NagramiXStorageFileSize.swift'
    if (hashlib.sha256(storage_size_patch.read_bytes()).hexdigest() != storage_size_plan['patch_sha256']
            or storage_size_plan['upstream_pin'] != plan['target_pin']
            or storage_size_plan['base_tree'] != media_time_plan['native_tree']
            or storage_size_plan['inputs'] != {storage_size_path: storage_plan['outputs'][storage_size_path]}
            or set(storage_size_plan['outputs']) != {storage_size_path}):
        raise ValueError('Invalid storage file size checkpoint')

    wallpaper_sdk_patch = PORT / 'chat-video-wallpaper-sdk-api.patch'
    wallpaper_sdk_plan = json.loads(wallpaper_sdk_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(wallpaper_sdk_patch.read_bytes()).hexdigest() != wallpaper_sdk_plan['patch_sha256']
            or wallpaper_sdk_plan['upstream_pin'] != plan['target_pin']
            or wallpaper_sdk_plan['base_tree'] != storage_size_plan['native_tree']
            or wallpaper_sdk_plan['inputs'] != {video_view: video_wallpaper_plan['outputs'][video_view]}
            or set(wallpaper_sdk_plan['outputs']) != {video_view}):
        raise ValueError('Invalid video wallpaper SDK checkpoint')

    crash_name_patch = PORT / 'crash-report-archive-name.patch'
    crash_name_plan = json.loads(crash_name_patch.with_suffix('.json').read_text())
    crash_report_controller = 'submodules/DebugSettingsUI/Sources/CrashReportsController.swift'
    if (hashlib.sha256(crash_name_patch.read_bytes()).hexdigest() != crash_name_plan['patch_sha256']
            or crash_name_plan['upstream_pin'] != plan['target_pin']
            or crash_name_plan['base_tree'] != wallpaper_sdk_plan['native_tree']
            or set(crash_name_plan['inputs']) != {crash_report_controller}
            or crash_name_plan['inputs'].keys() != crash_name_plan['outputs'].keys()):
        raise ValueError('Invalid crash report archive name checkpoint')

    tab_preview_layout_patch = PORT / 'tab-order-preview-layout.patch'
    tab_preview_layout_plan = json.loads(tab_preview_layout_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(tab_preview_layout_patch.read_bytes()).hexdigest() != tab_preview_layout_plan['patch_sha256']
            or tab_preview_layout_plan['upstream_pin'] != plan['target_pin']
            or tab_preview_layout_plan['base_tree'] != crash_name_plan['native_tree']
            or tab_preview_layout_plan['inputs'] != tab_preview_plan['outputs']
            or set(tab_preview_layout_plan['outputs']) != {tab_news_screen}):
        raise ValueError('Invalid tab order preview layout checkpoint')

    app_icon_patch = PORT / 'app-icon-materials.patch'
    app_icon_plan = json.loads(app_icon_patch.with_suffix('.json').read_text())
    app_icon_localization = (PORT / 'app-icon-materials-localization.json').read_bytes()
    app_icon_labels = json.loads(app_icon_localization)
    if (hashlib.sha256(app_icon_patch.read_bytes()).hexdigest() != app_icon_plan['patch_sha256']
            or hashlib.sha256(app_icon_localization).hexdigest() != app_icon_plan['localization_sha256']
            or app_icon_plan['upstream_pin'] != plan['target_pin']
            or app_icon_plan['base_tree'] != tab_preview_layout_plan['native_tree']
            or app_icon_plan['inputs'].keys() != app_icon_plan['outputs'].keys()
            or app_icon_labels.keys() != {f'NagramiX.Icon.{material}' for material in ('Wood', 'Paper', 'Metal', 'Ceramic')}
            or any(set(values) != language_codes or not all(value.strip() for value in values.values())
                   for values in app_icon_labels.values())):
        raise ValueError('Invalid app icon materials checkpoint')

    blocked_previews_patch = PORT / 'blocked-chat-list-previews.patch'
    blocked_previews_plan = json.loads(blocked_previews_patch.with_suffix('.json').read_text())
    chat_list_messages = 'submodules/TelegramCore/Sources/TelegramEngine/Messages/ChatList.swift'
    chat_list_location = 'submodules/ChatListUI/Sources/Node/ChatListNodeLocation.swift'
    if (hashlib.sha256(blocked_previews_patch.read_bytes()).hexdigest() != blocked_previews_plan['patch_sha256']
            or blocked_previews_plan['upstream_pin'] != plan['target_pin']
            or blocked_previews_plan['base_tree'] != app_icon_plan['native_tree']
            or blocked_previews_plan['inputs'] != {
                chat_list_messages: media_time_plan['outputs'][chat_list_messages],
                chat_list_location: drafts_engine_plan['outputs'][chat_list_location],
            }
            or blocked_previews_plan['inputs'].keys() != blocked_previews_plan['outputs'].keys()):
        raise ValueError('Invalid blocked chat list previews checkpoint')

    transfer_patch = PORT / 'settings-transfer.patch'
    transfer_checkpoint = json.loads(transfer_patch.with_suffix('.json').read_text())
    transfer_catalog = PORT / 'settings-transfer-localization.json'
    transfer_labels = json.loads(transfer_catalog.read_text())
    transfer_components = {
        f'submodules/SettingsUI/Sources/{name}.swift'
        for name in ('NagramiXSettingsArchive', 'NagramiXSettingsController',
                     'NagramiXSettingsTransferController', 'NagramiXSettingsTransferStore',
                     'NagramiXTransferPreferences')
    } | {
        'submodules/NagramiXCore/Sources/NagramiXChatWallpaperSettings.swift',
        'submodules/TelegramCore/Sources/TelegramEngine/Peers/TelegramEnginePeers.swift',
    }
    if (hashlib.sha256(transfer_patch.read_bytes()).hexdigest() != transfer_checkpoint['patch_sha256']
            or hashlib.sha256(transfer_catalog.read_bytes()).hexdigest() != transfer_checkpoint['localization_sha256']
            or transfer_checkpoint['upstream_pin'] != plan['target_pin']
            or transfer_checkpoint['base_tree'] != blocked_previews_plan['native_tree']
            or set(transfer_checkpoint['inputs']) != transfer_components
            or set(transfer_checkpoint['outputs']) != transfer_components
            or any(not key.startswith('NagramiX.SettingsTransfer.') or set(values) != language_codes
                   or not all(value.strip() for value in values.values()) for key, values in transfer_labels.items())):
        raise ValueError('Invalid settings transfer checkpoint')

    transfer_recovery_patch = PORT / 'settings-transfer-recovery.patch'
    transfer_recovery_plan = json.loads(transfer_recovery_patch.with_suffix('.json').read_text())
    transfer_recovery_paths = {
        'submodules/SettingsUI/Sources/NagramiXSettingsTransferStore.swift',
        'submodules/TelegramCore/Sources/State/AccountTaskManager.swift',
        'submodules/TelegramCore/Sources/State/ManagedGlobalNotificationSettings.swift',
        'submodules/TelegramCore/Sources/TelegramEngine/Peers/NagramiXBackupRingtoneJournal.swift',
        'submodules/TelegramCore/Sources/TelegramEngine/Peers/NotificationSoundList.swift',
        'submodules/TelegramCore/Sources/TelegramEngine/Peers/TelegramEnginePeers.swift',
        'submodules/TelegramPresentationData/Sources/PresentationData.swift',
    }
    if (hashlib.sha256(transfer_recovery_patch.read_bytes()).hexdigest() != transfer_recovery_plan['patch_sha256']
            or transfer_recovery_plan['upstream_pin'] != plan['target_pin']
            or transfer_recovery_plan['base_tree'] != transfer_checkpoint['native_tree']
            or set(transfer_recovery_plan['inputs']) != transfer_recovery_paths
            or set(transfer_recovery_plan['outputs']) != transfer_recovery_paths
            or any(transfer_recovery_plan['inputs'][path] != transfer_checkpoint['outputs'][path]
                   for path in transfer_recovery_paths & transfer_checkpoint['outputs'].keys())):
        raise ValueError('Invalid settings transfer recovery checkpoint')

    album_patch = PORT / 'album-editor.patch'
    album_catalog = PORT / 'album-editor-localization.json'
    album_plan = json.loads(album_patch.with_suffix('.json').read_text())
    album_labels = json.loads(album_catalog.read_text())
    album_paths = {
        'submodules/LegacyComponents/PublicHeaders/LegacyComponents/TGMediaSelectionContext.h',
        'submodules/LegacyComponents/Sources/TGMediaSelectionContext.m',
        'submodules/MediaPickerUI/BUILD',
        'submodules/MediaPickerUI/Sources/MediaPickerChatMediaSend.swift',
        'submodules/MediaPickerUI/Sources/MediaPickerScreen.swift',
        'submodules/MediaPickerUI/Sources/NagramiXAlbumDraft.swift',
        'submodules/MediaPickerUI/Sources/NagramiXAlbumEditorController.swift',
        'submodules/PhotoResources/Sources/PhotoResources.swift',
        'submodules/TelegramCore/Sources/PendingMessages/RequestEditMessage.swift',
        'submodules/TelegramCore/Sources/TelegramEngine/Messages/TelegramEngineMessages.swift',
        'submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift',
        'submodules/TelegramUI/Sources/NagramiXPublishedAlbum.swift',
    }
    if (hashlib.sha256(album_patch.read_bytes()).hexdigest() != album_plan['patch_sha256']
            or hashlib.sha256(album_catalog.read_bytes()).hexdigest() != album_plan['localization_sha256']
            or album_plan['upstream_pin'] != plan['target_pin']
            or album_plan['base_tree'] != transfer_recovery_plan['native_tree']
            or set(album_plan['inputs']) != album_paths or set(album_plan['outputs']) != album_paths
            or album_labels.keys() != {f'NagramiX.AlbumEditor.{key}' for key in ('Edit', 'ReorderHint', 'ReplacementHint')}
            or any(set(values) != language_codes or not all(value.strip() for value in values.values())
                   for values in album_labels.values())):
        raise ValueError('Invalid album editor checkpoint')

    transfer_album_fixes_patch = PORT / 'settings-transfer-album-fixes.patch'
    transfer_album_fixes = json.loads(transfer_album_fixes_patch.with_suffix('.json').read_text())
    transfer_album_inputs = {
        'submodules/MediaPickerUI/Sources/MediaPickerScreen.swift',
        'submodules/MediaPickerUI/Sources/NagramiXAlbumDraft.swift',
        'submodules/MediaPickerUI/Sources/NagramiXAlbumEditorController.swift',
        'submodules/SettingsUI/Sources/NagramiXSettingsTransferStore.swift',
    }
    if (hashlib.sha256(transfer_album_fixes_patch.read_bytes()).hexdigest() != transfer_album_fixes['patch_sha256']
            or transfer_album_fixes['upstream_pin'] != plan['target_pin']
            or transfer_album_fixes['base_tree'] != album_plan['native_tree']
            or set(transfer_album_fixes['inputs']) != transfer_album_inputs
            or set(transfer_album_fixes['outputs']) != transfer_album_inputs
            or any(digest != (transfer_recovery_plan['outputs'] | album_plan['outputs']).get(name)
                   for name, digest in transfer_album_fixes['inputs'].items())):
        raise ValueError('Invalid settings transfer and album fixes checkpoint')

    transfer_album_sdk_patch = PORT / 'settings-transfer-album-sdk-compile.patch'
    transfer_album_sdk = json.loads(transfer_album_sdk_patch.with_suffix('.json').read_text())
    transfer_album_sdk_paths = {
        'submodules/TelegramCore/Sources/PendingMessages/RequestEditMessage.swift',
        'submodules/TelegramCore/Sources/TelegramEngine/Peers/TelegramEnginePeers.swift',
    }
    if (hashlib.sha256(transfer_album_sdk_patch.read_bytes()).hexdigest() != transfer_album_sdk['patch_sha256']
            or transfer_album_sdk['upstream_pin'] != plan['target_pin']
            or transfer_album_sdk['base_tree'] != transfer_album_fixes['native_tree']
            or set(transfer_album_sdk['inputs']) != transfer_album_sdk_paths
            or set(transfer_album_sdk['outputs']) != transfer_album_sdk_paths
            or any(digest != (transfer_recovery_plan['outputs'] | album_plan['outputs']).get(name)
                   for name, digest in transfer_album_sdk['inputs'].items())):
        raise ValueError('Invalid settings transfer and album SDK checkpoint')

    transfer_ui_sdk_patch = PORT / 'settings-transfer-ui-sdk-compile.patch'
    transfer_ui_sdk = json.loads(transfer_ui_sdk_patch.with_suffix('.json').read_text())
    transfer_ui_sdk_paths = {
        'submodules/SettingsUI/Sources/NagramiXSettingsTransferController.swift',
        'submodules/SettingsUI/Sources/NagramiXSettingsTransferStore.swift',
    }
    if (hashlib.sha256(transfer_ui_sdk_patch.read_bytes()).hexdigest() != transfer_ui_sdk['patch_sha256']
            or transfer_ui_sdk['upstream_pin'] != plan['target_pin']
            or transfer_ui_sdk['base_tree'] != transfer_album_sdk['native_tree']
            or set(transfer_ui_sdk['inputs']) != transfer_ui_sdk_paths
            or set(transfer_ui_sdk['outputs']) != transfer_ui_sdk_paths
            or any(digest != (transfer_checkpoint['outputs'] | transfer_album_fixes['outputs']).get(name)
                   for name, digest in transfer_ui_sdk['inputs'].items())):
        raise ValueError('Invalid settings transfer UI SDK checkpoint')

    album_ui_sdk_patch = PORT / 'published-album-ui-sdk-compile.patch'
    album_ui_sdk = json.loads(album_ui_sdk_patch.with_suffix('.json').read_text())
    album_editor_path = 'submodules/TelegramUI/Sources/NagramiXPublishedAlbum.swift'
    if (hashlib.sha256(album_ui_sdk_patch.read_bytes()).hexdigest() != album_ui_sdk['patch_sha256']
            or album_ui_sdk['upstream_pin'] != plan['target_pin']
            or album_ui_sdk['base_tree'] != transfer_ui_sdk['native_tree']
            or set(album_ui_sdk['inputs']) != {album_editor_path}
            or set(album_ui_sdk['outputs']) != {album_editor_path}
            or album_ui_sdk['inputs'][album_editor_path] != album_plan['outputs'][album_editor_path]):
        raise ValueError('Invalid published album UI SDK checkpoint')

    transfer_presentation_patch = PORT / 'settings-transfer-presentation.patch'
    transfer_presentation = json.loads(transfer_presentation_patch.with_suffix('.json').read_text())
    transfer_presentation_catalog = PORT / 'settings-transfer-presentation-localization.json'
    transfer_presentation_labels = json.loads(transfer_presentation_catalog.read_text())
    transfer_presentation_paths = {
        'submodules/SettingsUI/Sources/NagramiXSettingsController.swift',
        'submodules/SettingsUI/Sources/NagramiXSettingsTransferController.swift',
    }
    if (hashlib.sha256(transfer_presentation_patch.read_bytes()).hexdigest() != transfer_presentation['patch_sha256']
            or hashlib.sha256(transfer_presentation_catalog.read_bytes()).hexdigest() != transfer_presentation['localization_sha256']
            or transfer_presentation['upstream_pin'] != plan['target_pin']
            or transfer_presentation['base_tree'] != album_ui_sdk['native_tree']
            or set(transfer_presentation['inputs']) != transfer_presentation_paths
            or set(transfer_presentation['outputs']) != transfer_presentation_paths
            or any(digest != (transfer_checkpoint['outputs'] | transfer_ui_sdk['outputs']).get(name)
                   for name, digest in transfer_presentation['inputs'].items())
            or transfer_presentation_labels.keys() != {'NagramiX.SettingsTransfer.BackupsHeader'}
            or any(set(values) != language_codes or not all(value.strip() for value in values.values())
                   for values in transfer_presentation_labels.values())):
        raise ValueError('Invalid settings transfer presentation checkpoint')

    inline_album_patch = PORT / 'album-inline-preview.patch'
    inline_album = json.loads(inline_album_patch.with_suffix('.json').read_text())
    inline_album_catalog = PORT / 'album-inline-preview-localization.json'
    inline_album_labels = json.loads(inline_album_catalog.read_text())
    inline_album_added = 'submodules/MediaPickerUI/Sources/NagramiXAlbumPreviewActions.swift'
    inline_album_paths = {
        inline_album_added,
        'submodules/MediaPickerUI/Sources/MediaPickerScreen.swift',
        'submodules/MediaPickerUI/Sources/MediaPickerSelectedListNode.swift',
        'submodules/MediaPickerUI/Sources/NagramiXAlbumDraft.swift',
        'submodules/MediaPickerUI/Sources/NagramiXAlbumEditorController.swift',
        'submodules/TelegramUI/Components/ChatMediaEditorScreen/Sources/ChatMediaEditorScreenGallery.swift',
    }
    if (hashlib.sha256(inline_album_patch.read_bytes()).hexdigest() != inline_album['patch_sha256']
            or hashlib.sha256(inline_album_catalog.read_bytes()).hexdigest() != inline_album['localization_sha256']
            or inline_album['upstream_pin'] != plan['target_pin']
            or inline_album['base_tree'] != transfer_presentation['native_tree']
            or set(inline_album['inputs']) != inline_album_paths
            or set(inline_album['outputs']) != inline_album_paths
            or {name for name, digest in inline_album['inputs'].items() if digest is None} != {inline_album_added}
            or any(inline_album['inputs'][name] != transfer_album_fixes['outputs'][name]
                   for name in inline_album_paths & transfer_album_fixes['outputs'].keys())
            or inline_album_labels.keys() != {'NagramiX.AlbumEditor.Shuffle'}
            or any(set(values) != language_codes or not all(value.strip() for value in values.values())
                   for values in inline_album_labels.values())):
        raise ValueError('Invalid inline album preview checkpoint')

    published_album_patch = PORT / 'published-album-preview.patch'
    published_album = json.loads(published_album_patch.with_suffix('.json').read_text())
    published_album_catalog = PORT / 'published-album-preview-localization.json'
    published_album_labels = json.loads(published_album_catalog.read_text())
    published_album_paths = {
        'submodules/MediaPickerUI/Sources/NagramiXAlbumEditorController.swift',
        inline_album_added,
        'submodules/TelegramUI/Sources/ChatController.swift',
        album_editor_path,
    }
    if (hashlib.sha256(published_album_patch.read_bytes()).hexdigest() != published_album['patch_sha256']
            or hashlib.sha256(published_album_catalog.read_bytes()).hexdigest() != published_album['localization_sha256']
            or published_album['upstream_pin'] != plan['target_pin']
            or published_album['base_tree'] != inline_album['native_tree']
            or set(published_album['inputs']) != published_album_paths
            or set(published_album['outputs']) != published_album_paths
            or any(published_album['inputs'][name] != inline_album['outputs'][name]
                   for name in published_album_paths & inline_album['outputs'].keys())
            or published_album['inputs'][album_editor_path] != album_ui_sdk['outputs'][album_editor_path]
            or published_album_labels.keys() != {'NagramiX.AlbumEditor.SelectFrame', 'NagramiX.AlbumEditor.ReplaceFrame'}
            or any(set(values) != language_codes or not all(value.strip() for value in values.values())
                   for values in published_album_labels.values())):
        raise ValueError('Invalid published album preview checkpoint')

    published_batch_patch = PORT / 'published-album-batch.patch'
    published_batch = json.loads(published_batch_patch.with_suffix('.json').read_text())
    published_batch_catalog = PORT / 'published-album-batch-localization.json'
    published_batch_labels = json.loads(published_batch_catalog.read_text())
    published_batch_inputs = {
        'submodules/MediaPickerUI/Sources/NagramiXAlbumDraft.swift': inline_album['outputs']['submodules/MediaPickerUI/Sources/NagramiXAlbumDraft.swift'],
        'submodules/MediaPickerUI/Sources/NagramiXAlbumEditorController.swift': published_album['outputs']['submodules/MediaPickerUI/Sources/NagramiXAlbumEditorController.swift'],
        album_editor_path: published_album['outputs'][album_editor_path],
    }
    batch_label_formats = {
        'NagramiX.AlbumEditor.ReplaceAll': 0, 'NagramiX.AlbumEditor.ReplaceAvailable': 0,
        'NagramiX.AlbumEditor.ReplaceNumbered': 1, 'NagramiX.AlbumEditor.PendingCount': 1,
        'NagramiX.AlbumEditor.SaveAll': 0, 'NagramiX.AlbumEditor.SaveResult': 2,
        'NagramiX.AlbumEditor.UnconfirmedFrame': 0,
    }
    if (hashlib.sha256(published_batch_patch.read_bytes()).hexdigest() != published_batch['patch_sha256']
            or hashlib.sha256(published_batch_catalog.read_bytes()).hexdigest() != published_batch['localization_sha256']
            or published_batch['upstream_pin'] != plan['target_pin']
            or published_batch['base_tree'] != published_album['native_tree']
            or published_batch['inputs'] != published_batch_inputs
            or published_batch['outputs'].keys() != published_batch_inputs.keys()
            or published_batch_labels.keys() != batch_label_formats.keys()
            or any(set(values) != language_codes or not all(
                value.strip() and value.count('%') == value.count('%@') == batch_label_formats[key]
                for value in values.values()
            ) for key, values in published_batch_labels.items())):
        raise ValueError('Invalid published album batch checkpoint')

    transfer_export_patch = PORT / 'settings-transfer-export.patch'
    transfer_export = json.loads(transfer_export_patch.with_suffix('.json').read_text())
    transfer_export_inputs = {
        path: (transfer_album_sdk['outputs'] | transfer_ui_sdk['outputs'] | transfer_presentation['outputs'])[path]
        for path in (
            'submodules/SettingsUI/Sources/NagramiXSettingsTransferController.swift',
            'submodules/SettingsUI/Sources/NagramiXSettingsTransferStore.swift',
            'submodules/TelegramCore/Sources/TelegramEngine/Peers/TelegramEnginePeers.swift',
        )
    }
    if (hashlib.sha256(transfer_export_patch.read_bytes()).hexdigest() != transfer_export['patch_sha256']
            or transfer_export['upstream_pin'] != plan['target_pin']
            or transfer_export['base_tree'] != published_batch['native_tree']
            or transfer_export['inputs'] != transfer_export_inputs
            or transfer_export['outputs'].keys() != transfer_export_inputs.keys()):
        raise ValueError('Invalid settings transfer export checkpoint')

    transfer_layout_patch = PORT / 'settings-transfer-layout.patch'
    transfer_layout = json.loads(transfer_layout_patch.with_suffix('.json').read_text())
    transfer_layout_catalog = PORT / 'settings-transfer-layout-localization.json'
    transfer_layout_labels = json.loads(transfer_layout_catalog.read_text())
    transfer_layout_inputs = {
        path: (transfer_checkpoint['outputs'] | transfer_export['outputs'])[path]
        for path in (
            'submodules/SettingsUI/Sources/NagramiXSettingsArchive.swift',
            'submodules/SettingsUI/Sources/NagramiXSettingsTransferController.swift',
            'submodules/SettingsUI/Sources/NagramiXSettingsTransferStore.swift',
        )
    }
    caption_keys = {'NagramiX.SettingsTransfer.Caption.' + section for section in (
        'appearance', 'tabs', 'messages', 'wallpapers', 'notifications', 'privacy', 'other',
    )}
    if (hashlib.sha256(transfer_layout_patch.read_bytes()).hexdigest() != transfer_layout['patch_sha256']
            or hashlib.sha256(transfer_layout_catalog.read_bytes()).hexdigest() != transfer_layout['localization_sha256']
            or transfer_layout['upstream_pin'] != plan['target_pin']
            or transfer_layout['base_tree'] != transfer_export['native_tree']
            or transfer_layout['inputs'] != transfer_layout_inputs
            or transfer_layout['outputs'].keys() != transfer_layout_inputs.keys()
            or transfer_layout_labels.keys() != caption_keys
            or any(set(values) != language_codes or not all(value.strip() and len(value.splitlines()) == 1 and '%' not in value
                   for value in values.values()) for values in transfer_layout_labels.values())):
        raise ValueError('Invalid settings transfer layout checkpoint')

    motion_bake_path = 'submodules/TelegramUI/Components/MotionBake/Sources/MotionBake.swift'
    motion_bake_patch = PORT / 'motion-bake-cpu-clock.patch'
    motion_bake = json.loads(motion_bake_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(motion_bake_patch.read_bytes()).hexdigest() != motion_bake['patch_sha256']
            or motion_bake['upstream_pin'] != plan['target_pin']
            or motion_bake['base_tree'] != transfer_layout['native_tree']
            or set(motion_bake['inputs']) != {motion_bake_path}
            or set(motion_bake['outputs']) != {motion_bake_path}):
        raise ValueError('Invalid MotionBake CPU clock checkpoint')

    hidden_chats_patch = PORT / 'hidden-chats.patch'
    hidden_chats = json.loads(hidden_chats_patch.with_suffix('.json').read_text())
    hidden_chats_catalog = PORT / 'hidden-chats-localization.json'
    hidden_chats_labels = json.loads(hidden_chats_catalog.read_text())
    hidden_chats_keys = {'NagramiX.HiddenChat.' + name for name in (
        'Hide', 'Code', 'Repeat', 'Hint', 'Reveal', 'Duplicate', 'Restore', 'RestoreTitle', 'RestoreBody', 'Confirm',
    )}
    if (hashlib.sha256(hidden_chats_patch.read_bytes()).hexdigest() != hidden_chats['patch_sha256']
            or hashlib.sha256(hidden_chats_catalog.read_bytes()).hexdigest() != hidden_chats['localization_sha256']
            or hidden_chats['upstream_pin'] != plan['target_pin']
            or hidden_chats['base_tree'] != motion_bake['native_tree']
            or hidden_chats['inputs'].keys() != hidden_chats['outputs'].keys()
            or hidden_chats_labels.keys() != hidden_chats_keys
            or any(set(values) != language_codes or not all(
                value.strip() and '%' not in value and len(value.splitlines()) == (2 if key.endswith('.Hint') else 1)
                for value in values.values()) for key, values in hidden_chats_labels.items())):
        raise ValueError('Invalid hidden chats checkpoint')

    hidden_search_patch = PORT / 'hidden-chat-search-follow-up.patch'
    hidden_search = json.loads(hidden_search_patch.with_suffix('.json').read_text())
    hidden_search_inputs = {
        name: hidden_chats['outputs'][name]
        for name in (
            'submodules/ChatListUI/Sources/NagramiXHiddenChatSearch.swift',
            'submodules/NagramiXCore/Sources/NagramiXHiddenChats.swift',
            'submodules/SearchBarNode/Sources/SearchBarNode.swift',
            'submodules/SearchUI/Sources/SearchDisplayController.swift',
        )
    }
    if (hashlib.sha256(hidden_search_patch.read_bytes()).hexdigest() != hidden_search['patch_sha256']
            or hidden_search['upstream_pin'] != plan['target_pin']
            or hidden_search['base_tree'] != hidden_chats['native_tree']
            or hidden_search['inputs'] != hidden_search_inputs
            or hidden_search['outputs'].keys() != hidden_search_inputs.keys()):
        raise ValueError('Invalid hidden chat search checkpoint')

    preview_actions_patch = PORT / 'preview-message-actions.patch'
    preview_actions = json.loads(preview_actions_patch.with_suffix('.json').read_text())
    preview_action_paths = {'submodules/TelegramUI/Sources/' + name for name in (
        'Chat/ChatControllerLoadDisplayNode.swift', 'ChatController.swift', 'ChatControllerForwardMessages.swift',
        'ChatInterfaceStateContextMenus.swift', 'NavigateToChatController.swift',
    )}
    if (hashlib.sha256(preview_actions_patch.read_bytes()).hexdigest() != preview_actions['patch_sha256']
            or preview_actions['upstream_pin'] != plan['target_pin']
            or preview_actions['base_tree'] != hidden_search['native_tree']
            or preview_actions['inputs'].keys() != preview_action_paths
            or preview_actions['outputs'].keys() != preview_action_paths):
        raise ValueError('Invalid preview message actions checkpoint')

    hidden_form_patch = PORT / 'hidden-chat-form.patch'
    hidden_form = json.loads(hidden_form_patch.with_suffix('.json').read_text())
    hidden_form_catalog = PORT / 'hidden-chat-form-localization.json'
    hidden_form_labels = json.loads(hidden_form_catalog.read_text())
    hidden_form_paths = {
        'submodules/ChatListUI/Sources/ChatContextMenus.swift',
        'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/NagramiXHideChatScreen.swift',
    }
    if (hashlib.sha256(hidden_form_patch.read_bytes()).hexdigest() != hidden_form['patch_sha256']
            or hashlib.sha256(hidden_form_catalog.read_bytes()).hexdigest() != hidden_form['localization_sha256']
            or hidden_form['upstream_pin'] != plan['target_pin']
            or hidden_form['base_tree'] != preview_actions['native_tree']
            or hidden_form['inputs'].keys() != hidden_form_paths
            or hidden_form['outputs'].keys() != hidden_form_paths
            or hidden_form_labels.keys() != {'NagramiX.HiddenChat.MinimumLength', 'NagramiX.HiddenChat.CodesDoNotMatch'}
            or any(set(values) != language_codes or not all(
                value.strip() and '%' not in value and len(value.splitlines()) == 1
                for value in values.values()) for values in hidden_form_labels.values())):
        raise ValueError('Invalid hidden chat form checkpoint')

    hidden_restore_icon_patch = PORT / 'hidden-chat-restore-icon.patch'
    hidden_restore_icon = json.loads(hidden_restore_icon_patch.with_suffix('.json').read_text())
    hidden_restore_icon_path = 'submodules/TelegramUI/Sources/Chat/ChatControllerOpenPeer.swift'
    if (hashlib.sha256(hidden_restore_icon_patch.read_bytes()).hexdigest() != hidden_restore_icon['patch_sha256']
            or hidden_restore_icon['upstream_pin'] != plan['target_pin']
            or hidden_restore_icon['base_tree'] != hidden_form['native_tree']
            or hidden_restore_icon['inputs'].keys() != {hidden_restore_icon_path}
            or hidden_restore_icon['outputs'].keys() != {hidden_restore_icon_path}):
        raise ValueError('Invalid hidden chat restore icon checkpoint')

    hidden_avatar_patch = PORT / 'hidden-chat-avatar.patch'
    hidden_avatar = json.loads(hidden_avatar_patch.with_suffix('.json').read_text())
    hidden_avatar_paths = {'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/' + name for name in (
        'ChatListV2ScreenRowActions.swift', 'NagramiXHideChatScreen.swift',
    )}
    if (hashlib.sha256(hidden_avatar_patch.read_bytes()).hexdigest() != hidden_avatar['patch_sha256']
            or hidden_avatar['upstream_pin'] != plan['target_pin']
            or hidden_avatar['base_tree'] != hidden_restore_icon['native_tree']
            or hidden_avatar['inputs'].keys() != hidden_avatar_paths
            or hidden_avatar['outputs'].keys() != hidden_avatar_paths):
        raise ValueError('Invalid hidden chat avatar checkpoint')

    hidden_search_submit_patch = PORT / 'hidden-chat-search-submit.patch'
    hidden_search_submit = json.loads(hidden_search_submit_patch.with_suffix('.json').read_text())
    hidden_search_submit_catalog = PORT / 'hidden-chat-search-submit-localization.json'
    hidden_search_submit_labels = json.loads(hidden_search_submit_catalog.read_text())
    hidden_search_submit_paths = {'submodules/' + name for name in (
        'ChatListUI/Sources/ChatListSearchContainerNode.swift',
        'ChatListUI/Sources/ChatListSearchListPaneNode.swift',
        'ChatListUI/Sources/ChatListSearchPaneContainerNode.swift',
        'ChatListUI/Sources/NagramiXHiddenChatSearch.swift',
        'NagramiXCore/Sources/NagramiXHiddenChats.swift',
        'SearchBarNode/Sources/SearchBarNode.swift',
        'SearchUI/Sources/SearchDisplayController.swift',
        'TelegramUI/Components/ChatList/ChatListV2Screen/Sources/NagramiXHideChatScreen.swift',
        'TelegramUI/Sources/Chat/ChatControllerOpenPeer.swift',
        'TelegramUI/Sources/Chat/NagramiXHiddenChatSession.swift',
        'TelegramUI/Sources/ChatController.swift',
    )}
    hidden_search_submit_keys = {'NagramiX.HiddenChat.' + name for name in ('ChangeCode', 'SearchTelegram', 'SearchHint')}
    if (hashlib.sha256(hidden_search_submit_patch.read_bytes()).hexdigest() != hidden_search_submit['patch_sha256']
            or hashlib.sha256(hidden_search_submit_catalog.read_bytes()).hexdigest() != hidden_search_submit['localization_sha256']
            or hidden_search_submit['upstream_pin'] != plan['target_pin']
            or hidden_search_submit['base_tree'] != hidden_avatar['native_tree']
            or hidden_search_submit['inputs'].keys() != hidden_search_submit_paths
            or hidden_search_submit['outputs'].keys() != hidden_search_submit_paths
            or hidden_search_submit_labels.keys() != hidden_search_submit_keys
            or any(set(values) != language_codes or not all(
                value.strip() and '%' not in value and len(value.splitlines()) == (2 if key.endswith('.SearchHint') else 1)
                for value in values.values()) for key, values in hidden_search_submit_labels.items())):
        raise ValueError('Invalid hidden chat search submission checkpoint')

    transfer_ringtone_refresh_patch = PORT / 'settings-transfer-ringtone-refresh.patch'
    transfer_ringtone_refresh = json.loads(transfer_ringtone_refresh_patch.with_suffix('.json').read_text())
    transfer_ringtone_refresh_paths = {
        'submodules/SettingsUI/Sources/NagramiXSettingsTransferStore.swift',
        'submodules/TelegramCore/Sources/TelegramEngine/Peers/TelegramEnginePeers.swift',
    }
    if (hashlib.sha256(transfer_ringtone_refresh_patch.read_bytes()).hexdigest() != transfer_ringtone_refresh['patch_sha256']
            or transfer_ringtone_refresh['upstream_pin'] != plan['target_pin']
            or transfer_ringtone_refresh['base_tree'] != hidden_search_submit['native_tree']
            or transfer_ringtone_refresh['inputs'].keys() != transfer_ringtone_refresh_paths
            or transfer_ringtone_refresh['outputs'].keys() != transfer_ringtone_refresh_paths):
        raise ValueError('Invalid settings transfer ringtone refresh checkpoint')

    hidden_search_capture_patch = PORT / 'hidden-chat-search-capture.patch'
    hidden_search_capture = json.loads(hidden_search_capture_patch.with_suffix('.json').read_text())
    hidden_search_capture_path = 'submodules/ChatListUI/Sources/NagramiXHiddenChatSearch.swift'
    if (hashlib.sha256(hidden_search_capture_patch.read_bytes()).hexdigest() != hidden_search_capture['patch_sha256']
            or hidden_search_capture['upstream_pin'] != plan['target_pin']
            or hidden_search_capture['base_tree'] != transfer_ringtone_refresh['native_tree']
            or hidden_search_capture['inputs'] != {hidden_search_capture_path: hidden_search_submit['outputs'][hidden_search_capture_path]}
            or hidden_search_capture['outputs'].keys() != {hidden_search_capture_path}):
        raise ValueError('Invalid hidden chat search capture checkpoint')

    hidden_code_visibility_patch = PORT / 'hidden-chat-code-visibility.patch'
    hidden_code_visibility = json.loads(hidden_code_visibility_patch.with_suffix('.json').read_text())
    hidden_code_visibility_path = 'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/NagramiXHideChatScreen.swift'
    if (hashlib.sha256(hidden_code_visibility_patch.read_bytes()).hexdigest() != hidden_code_visibility['patch_sha256']
            or hidden_code_visibility['upstream_pin'] != plan['target_pin']
            or hidden_code_visibility['base_tree'] != hidden_search_capture['native_tree']
            or hidden_code_visibility['inputs'] != {hidden_code_visibility_path: hidden_search_submit['outputs'][hidden_code_visibility_path]}
            or hidden_code_visibility['outputs'].keys() != {hidden_code_visibility_path}):
        raise ValueError('Invalid hidden chat code visibility checkpoint')

    rich_edit_patch = PORT / 'rich-edit-acknowledgment.patch'
    rich_edit = json.loads(rich_edit_patch.with_suffix('.json').read_text())
    rich_edit_path = 'submodules/TelegramCore/Sources/PendingMessages/RequestEditMessage.swift'
    if (hashlib.sha256(rich_edit_patch.read_bytes()).hexdigest() != rich_edit['patch_sha256']
            or rich_edit['upstream_pin'] != plan['target_pin']
            or rich_edit['base_tree'] != hidden_code_visibility['native_tree']
            or rich_edit['inputs'].keys() != {rich_edit_path}
            or rich_edit['outputs'].keys() != {rich_edit_path}):
        raise ValueError('Invalid rich edit acknowledgment checkpoint')

    square_avatars_patch = PORT / 'square-chat-avatars.patch'
    square_avatars = json.loads(square_avatars_patch.with_suffix('.json').read_text())
    square_avatars_catalog = PORT / 'square-chat-avatars-localization.json'
    square_avatars_labels = json.loads(square_avatars_catalog.read_text())
    square_avatars_paths = {'submodules/' + name for name in (
        'ChatListUI/Sources/Node/ChatListItem.swift',
        'NagramiXCore/Sources/NagramiXTabSettings.swift',
        'SettingsUI/Sources/NagramiXSettingsController.swift',
        'SettingsUI/Sources/NagramiXTransferPreferences.swift',
    )}
    if (hashlib.sha256(square_avatars_patch.read_bytes()).hexdigest() != square_avatars['patch_sha256']
            or hashlib.sha256(square_avatars_catalog.read_bytes()).hexdigest() != square_avatars['localization_sha256']
            or square_avatars['upstream_pin'] != plan['target_pin']
            or square_avatars['base_tree'] != rich_edit['native_tree']
            or square_avatars['inputs'].keys() != square_avatars_paths
            or square_avatars['outputs'].keys() != square_avatars_paths
            or square_avatars_labels.keys() != {'NagramiX.Settings.Chats.SquareAvatars'}
            or any(set(values) != language_codes or not all(
                value.strip() and '%' not in value and len(value.splitlines()) == 1 for value in values.values()
            ) for values in square_avatars_labels.values())):
        raise ValueError('Invalid square chat avatars checkpoint')

    message_translucency_patch = PORT / 'message-translucency.patch'
    message_translucency = json.loads(message_translucency_patch.with_suffix('.json').read_text())
    message_translucency_catalog = PORT / 'message-translucency-localization.json'
    message_translucency_labels = json.loads(message_translucency_catalog.read_text())
    message_translucency_paths = {'submodules/' + name for name in (
        'ChatMessageBackground/BUILD',
        'ChatMessageBackground/Sources/ChatMessageBackground.swift',
        'NagramiXCore/Sources/NagramiXTabSettings.swift',
        'SettingsUI/Sources/NagramiXSettingsController.swift',
        'SettingsUI/Sources/NagramiXSettingsTransferStore.swift',
        'SettingsUI/Sources/NagramiXTransferPreferences.swift',
        'TelegramUI/Components/Chat/ChatMessageBubbleItemNode/Sources/ChatMessageBubbleItemNode.swift',
        'TelegramUI/Components/Chat/ChatMessageItemView/Sources/ChatMessageItemView.swift',
        'TelegramUI/Sources/ChatControllerNode.swift',
    )}
    if (hashlib.sha256(message_translucency_patch.read_bytes()).hexdigest() != message_translucency['patch_sha256']
            or hashlib.sha256(message_translucency_catalog.read_bytes()).hexdigest() != message_translucency['localization_sha256']
            or message_translucency['upstream_pin'] != plan['target_pin']
            or message_translucency['base_tree'] != square_avatars['native_tree']
            or message_translucency['inputs'].keys() != message_translucency_paths
            or message_translucency['outputs'].keys() != message_translucency_paths
            or message_translucency_labels.keys() != {'NagramiX.Settings.Chats.MessageTranslucency'}
            or any(set(values) != language_codes or not all(
                value.strip() and '%' not in value and len(value.splitlines()) == 1 for value in values.values()
            ) for values in message_translucency_labels.values())):
        raise ValueError('Invalid message translucency checkpoint')

    glass_messages_patch = PORT / 'glass-messages.patch'
    glass_messages = json.loads(glass_messages_patch.with_suffix('.json').read_text())
    glass_messages_catalog = PORT / 'glass-messages-localization.json'
    glass_messages_labels = json.loads(glass_messages_catalog.read_text())
    glass_messages_paths = message_translucency_paths - {
        'submodules/ChatMessageBackground/BUILD',
        'submodules/SettingsUI/Sources/NagramiXSettingsTransferStore.swift',
        'submodules/TelegramUI/Sources/ChatControllerNode.swift',
    }
    if (hashlib.sha256(glass_messages_patch.read_bytes()).hexdigest() != glass_messages['patch_sha256']
            or hashlib.sha256(glass_messages_catalog.read_bytes()).hexdigest() != glass_messages['localization_sha256']
            or glass_messages['upstream_pin'] != plan['target_pin']
            or glass_messages['base_tree'] != message_translucency['native_tree']
            or glass_messages['inputs'] != {path: message_translucency['outputs'][path] for path in glass_messages_paths}
            or glass_messages['outputs'].keys() != glass_messages_paths
            or glass_messages_labels.keys() != message_translucency_labels.keys() | {'NagramiX.Settings.Chats.GlassMessages'}
            or any(set(values) != language_codes or not all(
                value.strip() and '%' not in value and len(value.splitlines()) == 1 for value in values.values()
            ) for values in glass_messages_labels.values())):
        raise ValueError('Invalid glass messages checkpoint')

    photo_metadata_patch = PORT / 'photo-metadata.patch'
    photo_metadata = json.loads(photo_metadata_patch.with_suffix('.json').read_text())
    photo_metadata_catalog = PORT / 'photo-metadata-localization.json'
    photo_metadata_labels = json.loads(photo_metadata_catalog.read_text())
    new_photo_metadata_path = 'submodules/ImageCompression/Sources/NagramiXPhotoMetadata.swift'
    photo_metadata_paths = {new_photo_metadata_path} | {'submodules/' + name for name in (
        'LegacyMediaPickerUI/Sources/LegacyMediaPickers.swift',
        'LocalMediaResources/Sources/FetchPhotoLibraryImageResource.swift',
        'LocalMediaResources/Sources/MediaResources.swift',
        'NagramiXMediaSettings/Sources/NagramiXMediaSettings.swift',
        'SettingsUI/Sources/NagramiXSettingsController.swift',
        'SettingsUI/Sources/NagramiXTransferPreferences.swift',
        'TelegramUI/Components/ChatMediaSend/Sources/ChatMediaSendLivePhoto.swift',
        'TelegramUI/Components/ChatMediaSend/Sources/ChatMediaSendMessages.swift',
        'TelegramUI/Components/ChatMediaSend/Sources/ChatMediaSendPlan.swift',
        'TelegramUI/Components/ChatMediaSend/Sources/ChatMediaSendRender.swift',
        'TelegramUI/Components/ChatMediaSend/Sources/ChatMediaSendSingleItem.swift',
        'TelegramUI/Components/TelegramAccountAuxiliaryMethods/Sources/TelegramAccountAuxiliaryMethods.swift',
    )}
    if (hashlib.sha256(photo_metadata_patch.read_bytes()).hexdigest() != photo_metadata['patch_sha256']
            or hashlib.sha256(photo_metadata_catalog.read_bytes()).hexdigest() != photo_metadata['localization_sha256']
            or photo_metadata['upstream_pin'] != plan['target_pin']
            or photo_metadata['base_tree'] != glass_messages['native_tree']
            or photo_metadata['inputs'].keys() != photo_metadata_paths
            or {name for name, digest in photo_metadata['inputs'].items() if digest is None} != {new_photo_metadata_path}
            or photo_metadata['outputs'].keys() != photo_metadata_paths
            or photo_metadata_labels.keys() != {'NagramiX.Settings.Photos.RemoveMetadata'}
            or any(set(values) != language_codes or not all(
                value.strip() and '%' not in value and len(value.splitlines()) == 1 for value in values.values()
            ) for values in photo_metadata_labels.values())):
        raise ValueError('Invalid photo metadata checkpoint')

    pip_end_recovery_patch = PORT / 'pip-end-recovery.patch'
    pip_end_recovery = json.loads(pip_end_recovery_patch.with_suffix('.json').read_text())
    pip_end_recovery_paths = {'submodules/' + name for name in (
        'AccountContext/Sources/UniversalVideoNode.swift',
        'GalleryUI/Sources/GalleryController.swift',
        'GalleryUI/Sources/Items/UniversalVideoGalleryItem.swift',
        'MediaPlayer/Sources/ChunkMediaPlayer.swift',
        'MediaPlayer/Sources/ChunkMediaPlayerV2.swift',
        'MediaPlayer/Sources/MediaPlayer.swift',
        'TelegramUniversalVideoContent/Sources/HLSVideoNativeContentNode.swift',
        'TelegramUniversalVideoContent/Sources/NativeVideoContent.swift',
        'TelegramUniversalVideoContent/Sources/SystemVideoContent.swift',
    )}
    if (hashlib.sha256(pip_end_recovery_patch.read_bytes()).hexdigest() != pip_end_recovery['patch_sha256']
            or pip_end_recovery['upstream_pin'] != plan['target_pin']
            or pip_end_recovery['base_tree'] != photo_metadata['native_tree']
            or pip_end_recovery['inputs'].keys() != pip_end_recovery_paths
            or pip_end_recovery['outputs'].keys() != pip_end_recovery_paths):
        raise ValueError('Invalid PiP end recovery checkpoint')

    pip_restore_patch = PORT / 'pip-completed-gallery-restore.patch'
    pip_restore = json.loads(pip_restore_patch.with_suffix('.json').read_text())
    pip_restore_path = 'submodules/GalleryUI/Sources/Items/UniversalVideoGalleryItem.swift'
    if (hashlib.sha256(pip_restore_patch.read_bytes()).hexdigest() != pip_restore['patch_sha256']
            or pip_restore['upstream_pin'] != plan['target_pin']
            or pip_restore['base_tree'] != pip_end_recovery['native_tree']
            or pip_restore['inputs'] != {pip_restore_path: pip_end_recovery['outputs'][pip_restore_path]}
            or pip_restore['outputs'].keys() != {pip_restore_path}):
        raise ValueError('Invalid completed PiP gallery restore checkpoint')

    transfer_icons_patch = PORT / 'settings-transfer-icons.patch'
    transfer_icons = json.loads(transfer_icons_patch.with_suffix('.json').read_text())
    transfer_icons_paths = {
        'submodules/SettingsUI/Sources/NagramiXSettingsGlyph.swift',
        'submodules/SettingsUI/Sources/NagramiXSettingsTransferController.swift',
    }
    if (hashlib.sha256(transfer_icons_patch.read_bytes()).hexdigest() != transfer_icons['patch_sha256']
            or transfer_icons['upstream_pin'] != plan['target_pin']
            or transfer_icons['base_tree'] != pip_restore['native_tree']
            or transfer_icons['inputs'].keys() != transfer_icons_paths
            or transfer_icons['outputs'].keys() != transfer_icons_paths):
        raise ValueError('Invalid settings transfer icons checkpoint')

    message_materials_patch = PORT / 'message-background-materials.patch'
    message_materials = json.loads(message_materials_patch.with_suffix('.json').read_text())
    message_material_paths = {
        'submodules/ChatMessageBackground/Sources/ChatMessageBackground.swift',
        'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift',
    }
    if (hashlib.sha256(message_materials_patch.read_bytes()).hexdigest() != message_materials['patch_sha256']
            or message_materials['upstream_pin'] != plan['target_pin']
            or message_materials['base_tree'] != transfer_icons['native_tree']
            or message_materials['inputs'].keys() != message_material_paths
            or message_materials['outputs'].keys() != message_material_paths):
        raise ValueError('Invalid message background materials checkpoint')

    message_glass_patch = PORT / 'message-glass-refinement.patch'
    message_glass = json.loads(message_glass_patch.with_suffix('.json').read_text())
    message_glass_path = 'submodules/ChatMessageBackground/Sources/ChatMessageBackground.swift'
    if (hashlib.sha256(message_glass_patch.read_bytes()).hexdigest() != message_glass['patch_sha256']
            or message_glass['upstream_pin'] != plan['target_pin']
            or message_glass['base_tree'] != message_materials['native_tree']
            or message_glass['inputs'] != {message_glass_path: message_materials['outputs'][message_glass_path]}
            or message_glass['outputs'].keys() != {message_glass_path}):
        raise ValueError('Invalid refined message glass checkpoint')

    wallpaper_grid_patch = PORT / 'wallpaper-grid-deduplication.patch'
    wallpaper_grid = json.loads(wallpaper_grid_patch.with_suffix('.json').read_text())
    wallpaper_grid_paths = {
        'submodules/TelegramUI/Components/Settings/WallpaperGridScreen/Sources/ThemeGridControllerNode.swift',
        'submodules/TelegramUI/Components/Settings/WallpaperGalleryScreen/Sources/WallpaperGalleryController.swift',
    }
    if (hashlib.sha256(wallpaper_grid_patch.read_bytes()).hexdigest() != wallpaper_grid['patch_sha256']
            or wallpaper_grid['upstream_pin'] != plan['target_pin']
            or wallpaper_grid['base_tree'] != message_glass['native_tree']
            or wallpaper_grid['inputs'].keys() != wallpaper_grid_paths
            or wallpaper_grid['outputs'].keys() != wallpaper_grid_paths):
        raise ValueError('Invalid wallpaper grid deduplication checkpoint')

    message_geometry_patch = PORT / 'message-bubble-geometry.patch'
    message_geometry = json.loads(message_geometry_patch.with_suffix('.json').read_text())
    message_geometry_paths = {
        message_glass_path,
        'submodules/TelegramUI/Components/Chat/ChatMessageBubbleItemNode/Sources/ChatMessageBubbleItemNode.swift',
        'submodules/TelegramUI/Components/Chat/ChatMessageTextBubbleContentNode/Sources/ChatMessageTextBubbleContentNode.swift',
        'submodules/WallpaperBackgroundNode/Sources/WallpaperBackgroundNode.swift',
    }
    if (hashlib.sha256(message_geometry_patch.read_bytes()).hexdigest() != message_geometry['patch_sha256']
            or message_geometry['upstream_pin'] != plan['target_pin']
            or message_geometry['base_tree'] != wallpaper_grid['native_tree']
            or message_geometry['inputs'].keys() != message_geometry_paths
            or message_geometry['outputs'].keys() != message_geometry_paths
            or message_geometry['inputs'][message_glass_path] != message_glass['outputs'][message_glass_path]):
        raise ValueError('Invalid message bubble geometry checkpoint')

    reaction_footer_patch = PORT / 'message-reaction-footer-height.patch'
    reaction_footer = json.loads(reaction_footer_patch.with_suffix('.json').read_text())
    reaction_footer_path = 'submodules/TelegramUI/Components/Chat/ChatMessageDateAndStatusNode/Sources/ChatMessageDateAndStatusNode.swift'
    if (hashlib.sha256(reaction_footer_patch.read_bytes()).hexdigest() != reaction_footer['patch_sha256']
            or reaction_footer['upstream_pin'] != plan['target_pin']
            or reaction_footer['base_tree'] != message_geometry['native_tree']
            or reaction_footer['inputs'].keys() != {reaction_footer_path}
            or reaction_footer['outputs'].keys() != {reaction_footer_path}):
        raise ValueError('Invalid reaction footer height checkpoint')

    transfer_typography_patch = PORT / 'settings-transfer-typography.patch'
    transfer_typography = json.loads(transfer_typography_patch.with_suffix('.json').read_text())
    transfer_typography_catalog = PORT / 'settings-transfer-typography-localization.json'
    transfer_typography_labels = json.loads(transfer_typography_catalog.read_text())
    transfer_controller = 'submodules/SettingsUI/Sources/NagramiXSettingsTransferController.swift'
    if (hashlib.sha256(transfer_typography_patch.read_bytes()).hexdigest() != transfer_typography['patch_sha256']
            or hashlib.sha256(transfer_typography_catalog.read_bytes()).hexdigest() != transfer_typography['localization_sha256']
            or transfer_typography['upstream_pin'] != plan['target_pin']
            or transfer_typography['base_tree'] != reaction_footer['native_tree']
            or transfer_typography['inputs'] != {transfer_controller: transfer_icons['outputs'][transfer_controller]}
            or transfer_typography['outputs'].keys() != {transfer_controller}
            or transfer_typography_labels.keys() != {
                'NagramiX.SettingsTransfer.BackupActions', 'NagramiX.SettingsTransfer.CopyDatePattern',
            }
            or any(set(values) != language_codes or not all(
                value.strip() and '%' not in value and len(value.splitlines()) == 1 for value in values.values()
            ) for values in transfer_typography_labels.values())):
        raise ValueError('Invalid settings transfer typography checkpoint')

    transfer_preview_patch = PORT / 'settings-import-preview.patch'
    transfer_preview = json.loads(transfer_preview_patch.with_suffix('.json').read_text())
    transfer_preview_catalog = PORT / 'settings-import-preview-localization.json'
    transfer_preview_labels = json.loads(transfer_preview_catalog.read_text())
    transfer_preview_paths = {transfer_controller,
        'submodules/SettingsUI/Sources/NagramiXSettingsTransferStore.swift',
        'submodules/SettingsUI/Sources/NagramiXTransferPreferences.swift'}
    if (hashlib.sha256(transfer_preview_patch.read_bytes()).hexdigest() != transfer_preview['patch_sha256']
            or hashlib.sha256(transfer_preview_catalog.read_bytes()).hexdigest() != transfer_preview['localization_sha256']
            or transfer_preview['upstream_pin'] != plan['target_pin']
            or transfer_preview['base_tree'] != transfer_typography['native_tree']
            or transfer_preview['inputs'].keys() != transfer_preview_paths
            or transfer_preview['outputs'].keys() != transfer_preview_paths
            or transfer_preview['inputs'][transfer_controller] != transfer_typography['outputs'][transfer_controller]
            or transfer_preview_labels.keys() != {
                'NagramiX.SettingsTransfer.Preview.' + key
                for key in ('Title', 'Changes', 'Unchanged', 'Now', 'After', 'InCopy')
            }
            or any(set(values) != language_codes or not all(
                value.strip() and '%' not in value and len(value.splitlines()) == 1 for value in values.values()
            ) for values in transfer_preview_labels.values())):
        raise ValueError('Invalid settings import preview checkpoint')

    transfer_wallpaper_patch = PORT / 'settings-import-wallpaper-match.patch'
    transfer_wallpaper = json.loads(transfer_wallpaper_patch.with_suffix('.json').read_text())
    transfer_wallpaper_paths = {transfer_controller,
        'submodules/SettingsUI/Sources/NagramiXSettingsTransferStore.swift',
        'submodules/SettingsUI/Sources/NagramiXSettingsArchive.swift'}
    if (hashlib.sha256(transfer_wallpaper_patch.read_bytes()).hexdigest() != transfer_wallpaper['patch_sha256']
            or transfer_wallpaper['upstream_pin'] != plan['target_pin']
            or transfer_wallpaper['base_tree'] != transfer_preview['native_tree']
            or transfer_wallpaper['inputs'].keys() != transfer_wallpaper_paths
            or transfer_wallpaper['outputs'].keys() != transfer_wallpaper_paths
            or any(transfer_wallpaper['inputs'][name] != digest
                   for name, digest in transfer_preview['outputs'].items() if name in transfer_wallpaper_paths)):
        raise ValueError('Invalid settings import wallpaper comparison checkpoint')

    web_proxy_delegate_patch = PORT / 'web-proxy-delegate-lifecycle.patch'
    web_proxy_delegate = json.loads(web_proxy_delegate_patch.with_suffix('.json').read_text())
    web_proxy_delegate_path = 'submodules/WebProxyTransport/Sources/WebProxyTransport.swift'
    if (hashlib.sha256(web_proxy_delegate_patch.read_bytes()).hexdigest() != web_proxy_delegate['patch_sha256']
            or web_proxy_delegate['upstream_pin'] != plan['target_pin']
            or web_proxy_delegate['base_tree'] != transfer_wallpaper['native_tree']
            or web_proxy_delegate['inputs'].keys() != {web_proxy_delegate_path}
            or web_proxy_delegate['outputs'].keys() != {web_proxy_delegate_path}):
        raise ValueError('Invalid WebProxy delegate lifecycle checkpoint')

    transfer_inline_patch = PORT / 'settings-import-inline-comparison.patch'
    transfer_inline = json.loads(transfer_inline_patch.with_suffix('.json').read_text())
    transfer_inline_paths = {transfer_controller,
        'submodules/SettingsUI/Sources/NagramiXSettingsTransferStore.swift',
        'submodules/SettingsUI/Sources/NagramiXTransferPreferences.swift'}
    transfer_previous = {**transfer_preview['outputs'], **transfer_wallpaper['outputs']}
    if (hashlib.sha256(transfer_inline_patch.read_bytes()).hexdigest() != transfer_inline['patch_sha256']
            or transfer_inline['upstream_pin'] != plan['target_pin']
            or transfer_inline['base_tree'] != web_proxy_delegate['native_tree']
            or transfer_inline['inputs'] != {name: transfer_previous[name] for name in transfer_inline_paths}
            or transfer_inline['outputs'].keys() != transfer_inline_paths):
        raise ValueError('Invalid inline settings import comparison checkpoint')

    glass_rim_patch = PORT / 'message-glass-rim.patch'
    glass_rim = json.loads(glass_rim_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(glass_rim_patch.read_bytes()).hexdigest() != glass_rim['patch_sha256']
            or glass_rim['upstream_pin'] != plan['target_pin']
            or glass_rim['base_tree'] != transfer_inline['native_tree']
            or glass_rim['inputs'] != {message_glass_path: message_geometry['outputs'][message_glass_path]}
            or glass_rim['outputs'].keys() != {message_glass_path}):
        raise ValueError('Invalid message glass rim checkpoint')

    panel_glass_patch = PORT / 'message-panel-glass.patch'
    panel_glass = json.loads(panel_glass_patch.with_suffix('.json').read_text())
    panel_build_path = 'submodules/ChatMessageBackground/BUILD'
    panel_test_path = 'submodules/ChatMessageBackground/Tests/NagramiXMessagePanelGlassTests.swift'
    panel_inputs = {**glass_rim['outputs'], panel_build_path: message_translucency['outputs'][panel_build_path],
                    panel_test_path: None}
    if (hashlib.sha256(panel_glass_patch.read_bytes()).hexdigest() != panel_glass['patch_sha256']
            or panel_glass['upstream_pin'] != plan['target_pin']
            or panel_glass['base_tree'] != glass_rim['native_tree']
            or panel_glass['inputs'] != panel_inputs
            or panel_glass['outputs'].keys() != panel_inputs.keys()):
        raise ValueError('Invalid message panel glass checkpoint')

    appearance_patch = PORT / 'appearance-reset.patch'
    appearance = json.loads(appearance_patch.with_suffix('.json').read_text())
    appearance_catalog = PORT / 'appearance-reset-localization.json'
    appearance_labels = json.loads(appearance_catalog.read_bytes())
    appearance_helper = 'submodules/SettingsUI/Sources/Themes/NagramiXAppearanceReset.swift'
    appearance_paths = {appearance_helper, 'submodules/SettingsUI/Sources/Themes/ThemeSettingsController.swift',
                        'submodules/TelegramCore/Sources/Wallpapers.swift'}
    if (hashlib.sha256(appearance_patch.read_bytes()).hexdigest() != appearance['patch_sha256']
            or hashlib.sha256(appearance_catalog.read_bytes()).hexdigest() != appearance['localization_sha256']
            or appearance['upstream_pin'] != plan['target_pin']
            or appearance['base_tree'] != panel_glass['native_tree']
            or appearance['inputs'].keys() != appearance_paths or appearance['outputs'].keys() != appearance_paths
            or appearance['inputs'][appearance_helper] is not None
            or appearance_labels.keys() != {'NagramiX.Appearance.Reset' + suffix for suffix in ('', '.Title', '.Info', '.Failed')}
            or any(set(values) != language_codes or not all(
                '%' not in value and len(value.splitlines()) == (2 if key.endswith('.Info') else 1)
                and all(line.strip() for line in value.splitlines()) for value in values.values()
            ) for key, values in appearance_labels.items())):
        raise ValueError('Invalid appearance reset checkpoint')

    review_patch = PORT / 'settings-transfer-review.patch'
    review = json.loads(review_patch.with_suffix('.json').read_text())
    review_catalog = PORT / 'settings-transfer-review-localization.json'
    review_labels = json.loads(review_catalog.read_bytes())
    review_keys = ('Sections NoneSelected Export Excluded Apply Sound Look Keep Prepare Comparing Saved Applied Failed '
                   'Tone Retry Match Selected1 Selected2 Selected3 Selected5 Fraction Partial Complete ReplaceAll Cancel ChooseFile').split()
    if (hashlib.sha256(review_patch.read_bytes()).hexdigest() != review['patch_sha256']
            or hashlib.sha256(review_catalog.read_bytes()).hexdigest() != review['localization_sha256']
            or review['upstream_pin'] != plan['target_pin'] or review['base_tree'] != appearance['native_tree']
            or review['inputs'] != transfer_inline['outputs'] or review['outputs'].keys() != transfer_inline_paths
            or review_labels.keys() != {'NagramiX.SettingsTransfer.Review.' + key for key in review_keys}):
        raise ValueError('Invalid settings transfer review checkpoint')
    for key, translations in review_labels.items():
        suffix = key.rsplit('.', 1)[1]
        if set(translations) != language_codes:
            raise ValueError(f'Incomplete transfer review translation: {key}')
        for language, value in translations.items():
            placeholders = ('{n}', '{total}') if suffix in ('Export', 'Fraction', 'Partial') else (
                ('{n}',) if suffix.startswith('Selected') or suffix == 'Complete' else (
                    ('{selection}',) if suffix == 'Excluded' else ()))
            if (not value.strip() or '%' in value or any(value.count(arg) != 1 for arg in placeholders)
                    or value.count('{') != len(placeholders) or value.count('}') != len(placeholders)
                    or len(value.splitlines()) != (2 if suffix == 'Tone' else 1)):
                raise ValueError(f'Invalid transfer review message: {key} ({language})')

    undo_patch = PORT / 'settings-import-undo.patch'
    undo = json.loads(undo_patch.with_suffix('.json').read_text())
    undo_catalog = PORT / 'settings-import-undo-localization.json'
    undo_labels = json.loads(undo_catalog.read_bytes())
    undo_keys = 'Last Date Action Available Before Restore Return Done Kept Returning Title Confirm'.split()
    if (hashlib.sha256(undo_patch.read_bytes()).hexdigest() != undo['patch_sha256']
            or hashlib.sha256(undo_catalog.read_bytes()).hexdigest() != undo['localization_sha256']
            or undo['upstream_pin'] != plan['target_pin'] or undo['base_tree'] != review['native_tree']
            or undo['inputs'] != review['outputs'] or undo['outputs'].keys() != transfer_inline_paths
            or undo_labels.keys() != {'NagramiX.SettingsTransfer.Undo.' + key for key in undo_keys}
            or any(set(values) != language_codes or any(not value.strip() or len(value.splitlines()) != 1
                   or any(c in value for c in '%{}') for value in values.values()) for values in undo_labels.values())):
        raise ValueError('Invalid settings import undo checkpoint')

    shot_patch = PORT / 'long-screenshot.patch'
    shot = json.loads(shot_patch.with_suffix('.json').read_text())
    shot_catalog = PORT / 'long-screenshot-localization.json'
    shot_labels = json.loads(shot_catalog.read_bytes())
    shot_file = 'submodules/TelegramUI/Sources/Chat/NagramiXLongScreenshot.swift'
    shot_paths = {
        'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift',
        'submodules/SettingsUI/Sources/NagramiXSettingsController.swift',
        'submodules/SettingsUI/Sources/NagramiXTransferPreferences.swift',
        'submodules/SettingsUI/Sources/NagramiXSettingsTransferController.swift',
        'submodules/TelegramUI/Sources/ChatController.swift',
        'submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift',
        shot_file,
    }
    if (hashlib.sha256(shot_patch.read_bytes()).hexdigest() != shot['patch_sha256']
            or hashlib.sha256(shot_catalog.read_bytes()).hexdigest() != shot['localization_sha256']
            or shot['upstream_pin'] != plan['target_pin'] or shot['base_tree'] != undo['native_tree']
            or shot['inputs'].keys() != shot_paths or shot['outputs'].keys() != shot_paths
            or shot['inputs'][shot_file] is not None
            or shot_labels.keys() != {'NagramiX.LongScreenshot.' + key for key in ('Title', 'End', 'Continue', 'Fit', 'Width', 'Failed')}
            or any(set(values) != language_codes or any(not value.strip() or len(value.splitlines()) != 1
                   or any(c in value for c in '%{}') for value in values.values()) for values in shot_labels.values())):
        raise ValueError('Invalid long screenshot checkpoint')

    continuation_patch = PORT / 'long-screenshot-continuation.patch'
    continuation = json.loads(continuation_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(continuation_patch.read_bytes()).hexdigest() != continuation['patch_sha256']
            or continuation['upstream_pin'] != plan['target_pin']
            or continuation['base_tree'] != shot['native_tree']
            or continuation['inputs'] != {shot_file: shot['outputs'][shot_file]}
            or set(continuation['outputs']) != {shot_file}):
        raise ValueError('Invalid long screenshot continuation checkpoint')

    archive_file = 'submodules/SettingsUI/Sources/NagramiXSettingsArchive.swift'
    archive_refresh_patch = PORT / 'settings-archive-refresh.patch'
    archive_refresh = json.loads(archive_refresh_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(archive_refresh_patch.read_bytes()).hexdigest() != archive_refresh['patch_sha256']
            or archive_refresh['upstream_pin'] != plan['target_pin']
            or archive_refresh['base_tree'] != continuation['native_tree']
            or archive_refresh['inputs'] != {archive_file: transfer_wallpaper['outputs'][archive_file]}
            or set(archive_refresh['outputs']) != {archive_file}):
        raise ValueError('Invalid settings archive refresh checkpoint')

    indicator_patch = PORT / 'long-screenshot-indicator.patch'
    indicator = json.loads(indicator_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(indicator_patch.read_bytes()).hexdigest() != indicator['patch_sha256']
            or indicator['upstream_pin'] != plan['target_pin']
            or indicator['base_tree'] != archive_refresh['native_tree']
            or indicator['inputs'] != {shot_file: continuation['outputs'][shot_file]}
            or set(indicator['outputs']) != {shot_file}):
        raise ValueError('Invalid long screenshot indicator checkpoint')

    capture_patch = PORT / 'long-screenshot-capture.patch'
    capture = json.loads(capture_patch.with_suffix('.json').read_text())
    capture_catalog = PORT / 'long-screenshot-capture-localization.json'
    capture_labels = json.loads(capture_catalog.read_text())
    capture_paths = {shot_file, 'submodules/TelegramUI/Sources/ChatControllerNode.swift',
                     'submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift'}
    if (hashlib.sha256(capture_patch.read_bytes()).hexdigest() != capture['patch_sha256']
            or hashlib.sha256(capture_catalog.read_bytes()).hexdigest() != capture['localization_sha256']
            or capture['upstream_pin'] != plan['target_pin'] or capture['base_tree'] != indicator['native_tree']
            or capture['inputs'].keys() != capture_paths or capture['outputs'].keys() != capture_paths
            or capture['inputs'][shot_file] != indicator['outputs'][shot_file]
            or capture_labels.keys() != {'NagramiX.LongScreenshot.' + key for key in ('Menu', 'SavePhoto', 'SaveParts')}
            or any(set(values) != language_codes or any(not value.strip() or len(value.splitlines()) != 1
                   or any(c in value for c in '%{}') for value in values.values()) for values in capture_labels.values())):
        raise ValueError('Invalid long screenshot capture checkpoint')

    scene_delegate_patch = PORT / 'long-screenshot-scene-delegate.patch'
    scene_delegate = json.loads(scene_delegate_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(scene_delegate_patch.read_bytes()).hexdigest() != scene_delegate['patch_sha256']
            or scene_delegate['upstream_pin'] != plan['target_pin']
            or scene_delegate['base_tree'] != capture['native_tree']
            or scene_delegate['inputs'] != {shot_file: capture['outputs'][shot_file]}
            or scene_delegate['outputs'].keys() != {shot_file}):
        raise ValueError('Invalid long screenshot scene delegate checkpoint')

    glass_resize_patch = PORT / 'message-glass-resize.patch'
    glass_resize = json.loads(glass_resize_patch.with_suffix('.json').read_text())
    glass_resize_paths = {message_glass_path, panel_test_path}
    if (hashlib.sha256(glass_resize_patch.read_bytes()).hexdigest() != glass_resize['patch_sha256']
            or glass_resize['upstream_pin'] != plan['target_pin']
            or glass_resize['base_tree'] != scene_delegate['native_tree']
            or glass_resize['inputs'] != {path: panel_glass['outputs'][path] for path in glass_resize_paths}
            or glass_resize['outputs'].keys() != glass_resize_paths):
        raise ValueError('Invalid glass message resize checkpoint')

    glass_long_send_patch = PORT / 'message-glass-long-send.patch'
    glass_long_send = json.loads(glass_long_send_patch.with_suffix('.json').read_text())
    bubble_item_path = 'submodules/TelegramUI/Components/Chat/ChatMessageBubbleItemNode/Sources/ChatMessageBubbleItemNode.swift'
    send_transition_path = 'submodules/TelegramUI/Sources/ChatMessageTransitionNode.swift'
    glass_long_send_paths = glass_resize_paths | {bubble_item_path, send_transition_path}
    glass_long_send_input_digests = {**glass_resize['outputs'], bubble_item_path: message_geometry['outputs'][bubble_item_path]}
    if (hashlib.sha256(glass_long_send_patch.read_bytes()).hexdigest() != glass_long_send['patch_sha256']
            or glass_long_send['upstream_pin'] != plan['target_pin']
            or glass_long_send['base_tree'] != glass_resize['native_tree']
            or glass_long_send['inputs'].keys() != glass_long_send_paths
            or glass_long_send['outputs'].keys() != glass_long_send_paths
            or any(glass_long_send['inputs'][path] != digest for path, digest in glass_long_send_input_digests.items())):
        raise ValueError('Invalid long glass message send checkpoint')

    shot_timer_patch = PORT / 'long-screenshot-foundation-timer.patch'
    shot_timer = json.loads(shot_timer_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(shot_timer_patch.read_bytes()).hexdigest() != shot_timer['patch_sha256']
            or shot_timer['upstream_pin'] != plan['target_pin']
            or shot_timer['base_tree'] != glass_long_send['native_tree']
            or shot_timer['inputs'] != scene_delegate['outputs']
            or shot_timer['outputs'].keys() != {shot_file}):
        raise ValueError('Invalid long screenshot Foundation timer checkpoint')

    profile_avatar_patch = PORT / 'profile-avatar-visibility.patch'
    profile_avatar = json.loads(profile_avatar_patch.with_suffix('.json').read_text())
    profile_avatar_paths = {
        'submodules/AvatarNode/Sources/PeerAvatar.swift',
        'submodules/TelegramUI/Components/AvatarComponent/Sources/AvatarComponent.swift',
        'submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/ProfileHeaderView.swift',
    }
    if (hashlib.sha256(profile_avatar_patch.read_bytes()).hexdigest() != profile_avatar['patch_sha256']
            or profile_avatar['upstream_pin'] != plan['target_pin']
            or profile_avatar['base_tree'] != shot_timer['native_tree']
            or profile_avatar['inputs'].keys() != profile_avatar_paths
            or profile_avatar['outputs'].keys() != profile_avatar_paths):
        raise ValueError('Invalid profile avatar visibility checkpoint')

    shot_icon_patch = PORT / 'screenshot-menu-icon-transparency.patch'
    shot_icon = json.loads(shot_icon_patch.with_suffix('.json').read_text())
    shot_menu_path = 'submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift'
    if (hashlib.sha256(shot_icon_patch.read_bytes()).hexdigest() != shot_icon['patch_sha256']
            or shot_icon['upstream_pin'] != plan['target_pin']
            or shot_icon['base_tree'] != profile_avatar['native_tree']
            or shot_icon['inputs'] != {shot_menu_path: capture['outputs'][shot_menu_path]}
            or shot_icon['outputs'].keys() != {shot_menu_path}):
        raise ValueError('Invalid screenshot menu icon transparency checkpoint')

    transfer_navigation_patch = PORT / 'settings-transfer-navigation-actions.patch'
    transfer_navigation = json.loads(transfer_navigation_patch.with_suffix('.json').read_text())
    transfer_controller_path = 'submodules/SettingsUI/Sources/NagramiXSettingsTransferController.swift'
    if (hashlib.sha256(transfer_navigation_patch.read_bytes()).hexdigest() != transfer_navigation['patch_sha256']
            or transfer_navigation['upstream_pin'] != plan['target_pin']
            or transfer_navigation['base_tree'] != shot_icon['native_tree']
            or transfer_navigation['inputs'] != {transfer_controller_path: shot['outputs'][transfer_controller_path]}
            or transfer_navigation['outputs'].keys() != {transfer_controller_path}):
        raise ValueError('Invalid settings transfer navigation actions checkpoint')

    album_selection_patch = PORT / 'album-item-selection.patch'
    album_selection = json.loads(album_selection_patch.with_suffix('.json').read_text())
    album_selection_inputs = {
        'submodules/TelegramUI/Sources/ChatController.swift': shot['outputs']['submodules/TelegramUI/Sources/ChatController.swift'],
        'submodules/TelegramUI/Sources/Chat/ChatControllerLoadDisplayNode.swift': preview_actions['outputs']['submodules/TelegramUI/Sources/Chat/ChatControllerLoadDisplayNode.swift'],
        'submodules/TelegramUI/Sources/ChatControllerAdminBanUsers.swift': parity_plan['outputs']['submodules/TelegramUI/Sources/ChatControllerAdminBanUsers.swift'],
    }
    if (hashlib.sha256(album_selection_patch.read_bytes()).hexdigest() != album_selection['patch_sha256']
            or album_selection['upstream_pin'] != plan['target_pin']
            or album_selection['base_tree'] != transfer_navigation['native_tree']
            or album_selection['inputs'] != album_selection_inputs
            or album_selection['outputs'].keys() != album_selection_inputs.keys()):
        raise ValueError('Invalid album item selection checkpoint')

    glass_first_display_patch = PORT / 'message-glass-first-display.patch'
    glass_first_display = json.loads(glass_first_display_patch.with_suffix('.json').read_text())
    glass_first_display_inputs = {path: glass_long_send['outputs'][path] for path in glass_resize_paths}
    if (hashlib.sha256(glass_first_display_patch.read_bytes()).hexdigest() != glass_first_display['patch_sha256']
            or glass_first_display['upstream_pin'] != plan['target_pin']
            or glass_first_display['base_tree'] != album_selection['native_tree']
            or glass_first_display['inputs'] != glass_first_display_inputs
            or glass_first_display['outputs'].keys() != glass_first_display_inputs.keys()):
        raise ValueError('Invalid message glass first display checkpoint')

    system_share_patch = PORT / 'system-share-extension.patch'
    system_share = json.loads(system_share_patch.with_suffix('.json').read_text())
    system_share_paths = {'Telegram/BUILD', 'Telegram/Share/ShareRootController.swift'}
    if (hashlib.sha256(system_share_patch.read_bytes()).hexdigest() != system_share['patch_sha256']
            or system_share['upstream_pin'] != plan['target_pin']
            or system_share['base_tree'] != glass_first_display['native_tree']
            or system_share['inputs'].keys() != system_share_paths
            or system_share['outputs'].keys() != system_share_paths
            or system_share['inputs']['Telegram/BUILD'] != hidden_chats['outputs']['Telegram/BUILD']):
        raise ValueError('Invalid system share extension checkpoint')

    share_resigning_patch = PORT / 'system-share-resigning.patch'
    share_resigning = json.loads(share_resigning_patch.with_suffix('.json').read_text())
    share_resigning_paths = system_share_paths | {
        'submodules/NagramiXMediaSettings/Sources/NagramiXMediaSettings.swift',
        'submodules/PasscodeCore/Sources/Passcode.swift',
        'submodules/TelegramUI/Components/ShareExtensionContext/Sources/ShareExtensionContext.swift',
        'submodules/TelegramUI/Sources/AppDelegate.swift',
    }
    if (hashlib.sha256(share_resigning_patch.read_bytes()).hexdigest() != share_resigning['patch_sha256']
            or share_resigning['upstream_pin'] != plan['target_pin']
            or share_resigning['base_tree'] != system_share['native_tree']
            or share_resigning['inputs'].keys() != share_resigning_paths
            or share_resigning['outputs'].keys() != share_resigning_paths
            or any(share_resigning['inputs'][path] != digest for path, digest in system_share['outputs'].items())):
        raise ValueError('Invalid system Share re-signing checkpoint')

    share_handoff_patch = PORT / 'system-share-handoff.patch'
    share_handoff = json.loads(share_handoff_patch.with_suffix('.json').read_text())
    share_handoff_paths = system_share_paths | {
        'submodules/TelegramUI/Components/ShareExtensionContext/Sources/ShareExtensionContext.swift',
    }
    if (hashlib.sha256(share_handoff_patch.read_bytes()).hexdigest() != share_handoff['patch_sha256']
            or share_handoff['upstream_pin'] != plan['target_pin']
            or share_handoff['base_tree'] != share_resigning['native_tree']
            or share_handoff['inputs'] != {path: share_resigning['outputs'][path] for path in share_handoff_paths}
            or share_handoff['outputs'].keys() != share_handoff_paths):
        raise ValueError('Invalid system Share handoff checkpoint')

    shot_setting_patch = PORT / 'long-screenshot-menu-setting.patch'
    shot_setting = json.loads(shot_setting_patch.with_suffix('.json').read_text())
    shot_setting_inputs = {
        path: digest for path, digest in shot['outputs'].items()
        if path in {
            'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift',
            'submodules/SettingsUI/Sources/NagramiXSettingsController.swift',
            'submodules/SettingsUI/Sources/NagramiXTransferPreferences.swift',
        }
    }
    shot_setting_inputs.update({
        shot_menu_path: shot_icon['outputs'][shot_menu_path],
        transfer_controller_path: transfer_navigation['outputs'][transfer_controller_path],
    })
    if (hashlib.sha256(shot_setting_patch.read_bytes()).hexdigest() != shot_setting['patch_sha256']
            or shot_setting['upstream_pin'] != plan['target_pin']
            or shot_setting['base_tree'] != share_handoff['native_tree']
            or shot_setting['inputs'] != shot_setting_inputs
            or shot_setting['outputs'].keys() != shot_setting_inputs.keys()):
        raise ValueError('Invalid long screenshot menu setting checkpoint')

    shot_scroll_patch = PORT / 'long-screenshot-scroll-capture.patch'
    shot_scroll = json.loads(shot_scroll_patch.with_suffix('.json').read_text())
    shot_scroll_path = 'submodules/TelegramUI/Sources/Chat/NagramiXLongScreenshot.swift'
    if (hashlib.sha256(shot_scroll_patch.read_bytes()).hexdigest() != shot_scroll['patch_sha256']
            or shot_scroll['upstream_pin'] != plan['target_pin']
            or shot_scroll['base_tree'] != shot_setting['native_tree']
            or shot_scroll['inputs'] != {shot_scroll_path: shot_timer['outputs'][shot_scroll_path]}
            or shot_scroll['outputs'].keys() != {shot_scroll_path}):
        raise ValueError('Invalid long screenshot scroll capture checkpoint')

    shot_png_patch = PORT / 'long-screenshot-png-option.patch'
    shot_png = json.loads(shot_png_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(shot_png_patch.read_bytes()).hexdigest() != shot_png['patch_sha256']
            or shot_png['upstream_pin'] != plan['target_pin']
            or shot_png['base_tree'] != shot_scroll['native_tree']
            or shot_png['inputs'] != shot_scroll['outputs']
            or shot_png['outputs'].keys() != {shot_scroll_path}):
        raise ValueError('Invalid long screenshot PNG option checkpoint')

    share_standard_patch = PORT / 'system-share-standard-id.patch'
    share_standard = json.loads(share_standard_patch.with_suffix('.json').read_text())
    share_standard_inputs = {
        path: share_resigning['outputs'][path] for path in (
            'submodules/NagramiXMediaSettings/Sources/NagramiXMediaSettings.swift',
            'submodules/PasscodeCore/Sources/Passcode.swift',
            'submodules/TelegramUI/Sources/AppDelegate.swift',
        )
    }
    share_standard_inputs['Telegram/Share/ShareRootController.swift'] = share_handoff['outputs']['Telegram/Share/ShareRootController.swift']
    if (hashlib.sha256(share_standard_patch.read_bytes()).hexdigest() != share_standard['patch_sha256']
            or share_standard['upstream_pin'] != plan['target_pin']
            or share_standard['base_tree'] != shot_png['native_tree']
            or share_standard['inputs'] != share_standard_inputs
            or share_standard['outputs'].keys() != share_standard_inputs.keys()):
        raise ValueError('Invalid standard system Share checkpoint')

    undo_postbox_patch = PORT / 'settings-undo-postbox.patch'
    undo_postbox = json.loads(undo_postbox_patch.with_suffix('.json').read_text())
    undo_store_path = 'submodules/SettingsUI/Sources/NagramiXSettingsTransferStore.swift'
    if (hashlib.sha256(undo_postbox_patch.read_bytes()).hexdigest() != undo_postbox['patch_sha256']
            or undo_postbox['upstream_pin'] != plan['target_pin']
            or undo_postbox['base_tree'] != share_standard['native_tree']
            or undo_postbox['inputs'] != {undo_store_path: undo['outputs'][undo_store_path]}
            or undo_postbox['outputs'].keys() != {undo_store_path}):
        raise ValueError('Invalid settings undo Postbox checkpoint')

    tab_insets_patch = PORT / 'tab-order-row-insets.patch'
    tab_insets = json.loads(tab_insets_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(tab_insets_patch.read_bytes()).hexdigest() != tab_insets['patch_sha256']
            or tab_insets['upstream_pin'] != plan['target_pin']
            or tab_insets['base_tree'] != undo_postbox['native_tree']
            or tab_insets['inputs'] != tab_preview_layout_plan['outputs']
            or tab_insets['outputs'].keys() != {tab_news_screen}):
        raise ValueError('Invalid tab order row insets checkpoint')

    cards_patch = PORT / 'settings-cards.patch'
    cards = json.loads(cards_patch.with_suffix('.json').read_text())
    cards_helper = 'submodules/NagramiXCore/Sources/NagramiXSettingsCards.swift'
    speech_prefs = 'submodules/NagramiXTranscription/Sources/Preferences.swift'
    cards_inputs = {cards_helper: None, speech_prefs: speech_plan['outputs'][speech_prefs]}
    for path in ('submodules/TranslateUI/Sources/NagramiXTranslationPreferences.swift',
                 'submodules/SettingsUI/Sources/NagramiXRoundQualityController.swift'):
        cards_inputs[path] = hashlib.sha256((OVERLAY.parent / templates[path]['template']).read_bytes()).hexdigest()
    if (hashlib.sha256(cards_patch.read_bytes()).hexdigest() != cards['patch_sha256']
            or cards['upstream_pin'] != plan['target_pin']
            or cards['base_tree'] != tab_insets['native_tree']
            or cards['inputs'] != cards_inputs or cards['outputs'].keys() != cards_inputs.keys()):
        raise ValueError('Invalid settings cards checkpoint')

    font_patch = PORT / 'default-font.patch'
    font_plan = json.loads(font_patch.with_suffix('.json').read_text())
    font_settings = 'submodules/NagramiXMediaSettings/Sources/NagramiXFontSettings.swift'
    font_inputs = {
        font_settings: hashlib.sha256((OVERLAY.parent / templates[font_settings]['template']).read_bytes()).hexdigest(),
        transfer_controller: shot_setting['outputs'][transfer_controller],
    }
    if (hashlib.sha256(font_patch.read_bytes()).hexdigest() != font_plan['patch_sha256']
            or font_plan['upstream_pin'] != plan['target_pin']
            or font_plan['base_tree'] != cards['native_tree']
            or font_plan['inputs'] != font_inputs or font_plan['outputs'].keys() != font_inputs.keys()):
        raise ValueError('Invalid default font checkpoint')

    logo_patch = PORT / 'onboarding-transition-logo.patch'
    logo_plan = json.loads(logo_patch.with_suffix('.json').read_text())
    intro_controller = 'submodules/RMIntro/Sources/platform/ios/RMIntroViewController.m'
    if (hashlib.sha256(logo_patch.read_bytes()).hexdigest() != logo_plan['patch_sha256']
            or logo_plan['upstream_pin'] != plan['target_pin']
            or logo_plan['base_tree'] != font_plan['native_tree']
            or logo_plan['inputs'] != {intro_controller: startup_plan['outputs'][intro_controller]}
            or set(logo_plan['outputs']) != {intro_controller}):
        raise ValueError('Invalid onboarding transition logo checkpoint')

    home_patch = PORT / 'settings-transfer-home.patch'
    home_plan = json.loads(home_patch.with_suffix('.json').read_text())
    home_catalog = PORT / 'settings-transfer-home-localization.json'
    home_labels = json.loads(home_catalog.read_text())
    home_view = 'submodules/SettingsUI/Sources/NagramiXTransferHome.swift'
    home_inputs = {transfer_controller: font_plan['outputs'][transfer_controller], home_view: None}
    home_prefix = 'NagramiX.SettingsTransfer.Home.'
    if (hashlib.sha256(home_patch.read_bytes()).hexdigest() != home_plan['patch_sha256']
            or hashlib.sha256(home_catalog.read_bytes()).hexdigest() != home_plan['localization_sha256']
            or home_plan['upstream_pin'] != plan['target_pin']
            or home_plan['base_tree'] != logo_plan['native_tree']
            or home_plan['inputs'] != home_inputs or home_plan['outputs'].keys() != home_inputs.keys()
            or home_labels.keys() != {home_prefix + key for key in ('Export', 'Import', 'ExportHint', 'ImportHint', 'Empty', 'Info')}
            or any(values.keys() != language_codes or not all(value.strip() for value in values.values())
                   for values in home_labels.values())
            or any(value.count('{total}') != 1 or len(value.splitlines()) != 2
                   for value in home_labels[home_prefix + 'Info'].values())):
        raise ValueError('Invalid settings transfer home checkpoint')

    recording_patch = PORT / 'screen-recording.patch'
    recording_plan = json.loads(recording_patch.with_suffix('.json').read_text())
    recording_catalog = PORT / 'screen-recording-localization.json'
    recording_labels = json.loads(recording_catalog.read_text())
    recording_ui = 'submodules/TelegramUI/Sources/'
    recording_new = {recording_ui + 'Chat/NagramiX' + name + '.swift' for name in
                     ('RecordingJournal', 'RecordingMedia', 'RecordingUI', 'ScreenRecording')}
    recording_paths = recording_new | {
        recording_ui + 'Chat/ChatControllerLoadDisplayNode.swift', recording_ui + 'ChatController.swift',
        recording_ui + 'ChatControllerOpenAttachmentMenu.swift', 'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift',
        'submodules/SettingsUI/Sources/NagramiXSettingsController.swift', transfer_controller,
        'submodules/SettingsUI/Sources/NagramiXTransferPreferences.swift'}
    recording_keys = {'NagramiX.ScreenRecording.' + key for key in
                      ('Title', 'Stop', 'Saved', 'Call', 'Local', 'Interrupted')}
    if (hashlib.sha256(recording_patch.read_bytes()).hexdigest() != recording_plan['patch_sha256']
            or hashlib.sha256(recording_catalog.read_bytes()).hexdigest() != recording_plan['localization_sha256']
            or recording_plan['upstream_pin'] != plan['target_pin']
            or recording_plan['base_tree'] != home_plan['native_tree']
            or recording_plan['inputs'].keys() != recording_paths or recording_plan['outputs'].keys() != recording_paths
            or {k for k, v in recording_plan['inputs'].items() if v is None} != recording_new
            or recording_plan['inputs'][transfer_controller] != home_plan['outputs'][transfer_controller]
            or recording_labels.keys() != recording_keys
            or any(values.keys() != language_codes or not all(value.strip() for value in values.values())
                   for values in recording_labels.values())):
        raise ValueError('Invalid screen recording checkpoint')

    recovery_patch = PORT / 'recording-recovery.patch'
    recovery_plan = json.loads(recovery_patch.with_suffix('.json').read_text())
    recovery_catalog = PORT / 'recording-recovery-localization.json'
    recovery_labels = json.loads(recovery_catalog.read_text())
    if (hashlib.sha256(recovery_patch.read_bytes()).hexdigest() != recovery_plan['patch_sha256']
            or hashlib.sha256(recovery_catalog.read_bytes()).hexdigest() != recovery_plan['localization_sha256']
            or recovery_plan['upstream_pin'] != plan['target_pin']
            or recovery_plan['base_tree'] != recording_plan['native_tree']
            or recovery_plan['inputs'] != {path: recording_plan['outputs'][path] for path in recording_new}
            or recovery_plan['outputs'].keys() != recording_new
            or recovery_labels.keys() != {'NagramiX.ScreenRecording.Partial', 'NagramiX.ScreenRecording.StopFailed'}
            or any(values.keys() != language_codes or not all(value.strip() for value in values.values())
                   for values in recovery_labels.values())):
        raise ValueError('Invalid recording recovery checkpoint')

    live_rows_patch = PORT / 'long-screenshot-live-rows.patch'
    live_rows = json.loads(live_rows_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(live_rows_patch.read_bytes()).hexdigest() != live_rows['patch_sha256']
            or live_rows['upstream_pin'] != plan['target_pin']
            or live_rows['base_tree'] != recovery_plan['native_tree']
            or live_rows['inputs'] != shot_png['outputs']
            or live_rows['outputs'].keys() != {shot_scroll_path}):
        raise ValueError('Invalid long screenshot live rows checkpoint')

    browser_patch = PORT / 'browser.patch'
    browser_plan = json.loads(browser_patch.with_suffix('.json').read_text())
    browser_catalog = PORT / 'browser-localization.json'
    browser_labels = json.loads(browser_catalog.read_text())
    browser_new = {'submodules/BrowserUI/Sources/NagramiXBrowser' + part + '.swift' for part in
                   ('Home', 'Protection', 'Rules', 'Sheet')}
    browser_paths = browser_new | {
        'submodules/BrowserUI/BUILD', 'submodules/SettingsUI/BUILD',
        'submodules/BrowserUI/Sources/BrowserScreen.swift', 'submodules/BrowserUI/Sources/BrowserWebContent.swift',
        'submodules/SettingsUI/Sources/Data and Storage/WebBrowserItem.swift',
        'submodules/SettingsUI/Sources/Data and Storage/WebBrowserSettingsController.swift',
        'submodules/TelegramUI/Sources/TelegramRootController.swift',
        'submodules/NagramiXCore/Sources/NagramiXTabOrder.swift', 'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift',
        'submodules/SettingsUI/Sources/NagramiXTabOrderController.swift',
        'submodules/SettingsUI/Sources/NagramiXSettingsController.swift', transfer_controller,
        'submodules/SettingsUI/Sources/NagramiXTransferPreferences.swift'}
    browser_keys = set('Open Search Blocking Block Base Tracking All Lists Rules Updates Ads Social Annoyances Security '
                       'Group Download New Auto Accepted Skipped Enable Bypass Frequency Wifi Update Site '
                       'Check UseRules NoScript OnePerLine'.split())
    if (hashlib.sha256(browser_patch.read_bytes()).hexdigest() != browser_plan['patch_sha256']
            or hashlib.sha256(browser_catalog.read_bytes()).hexdigest() != browser_plan['localization_sha256']
            or browser_plan['upstream_pin'] != plan['target_pin'] or browser_plan['base_tree'] != live_rows['native_tree']
            or browser_plan['inputs'].keys() != browser_paths or browser_plan['outputs'].keys() != browser_paths
            or {k for k, v in browser_plan['inputs'].items() if v is None} != browser_new
            or browser_labels.keys() != {'NagramiX.Browser.' + key for key in browser_keys}
            or any(values.keys() != language_codes or not all(value.strip() for value in values.values())
                   for values in browser_labels.values())):
        raise ValueError('Invalid browser checkpoint')

    browser_recovery_patch = PORT / 'browser-recovery.patch'
    browser_recovery = json.loads(browser_recovery_patch.with_suffix('.json').read_text())
    recovery_paths = {'submodules/BrowserUI/Sources/NagramiXBrowser' + part + '.swift'
                      for part in ('Home', 'Protection', 'Rules', 'Sheet')}
    if (hashlib.sha256(browser_recovery_patch.read_bytes()).hexdigest() != browser_recovery['patch_sha256']
            or browser_recovery['upstream_pin'] != plan['target_pin']
            or browser_recovery['base_tree'] != browser_plan['native_tree']
            or browser_recovery['inputs'] != {path: browser_plan['outputs'][path] for path in recovery_paths}
            or browser_recovery['outputs'].keys() != recovery_paths):
        raise ValueError('Invalid browser recovery checkpoint')

    recording_capture_patch = PORT / 'recording-recovery-capture.patch'
    capture_plan = json.loads(recording_capture_patch.with_suffix('.json').read_text())
    recording_session = recording_ui + 'Chat/NagramiXScreenRecording.swift'
    if (hashlib.sha256(recording_capture_patch.read_bytes()).hexdigest() != capture_plan['patch_sha256']
            or capture_plan['upstream_pin'] != plan['target_pin']
            or capture_plan['base_tree'] != browser_recovery['native_tree']
            or capture_plan['inputs'] != {recording_session: recovery_plan['outputs'][recording_session]}
            or capture_plan['outputs'].keys() != {recording_session}):
        raise ValueError('Invalid recording recovery capture checkpoint')

    segment_paths_patch = PORT / 'recording-segment-paths.patch'
    segment_paths = json.loads(segment_paths_patch.with_suffix('.json').read_text())
    recording_journal = recording_ui + 'Chat/NagramiXRecordingJournal.swift'
    if (hashlib.sha256(segment_paths_patch.read_bytes()).hexdigest() != segment_paths['patch_sha256']
            or segment_paths['upstream_pin'] != plan['target_pin']
            or segment_paths['base_tree'] != capture_plan['native_tree']
            or segment_paths['inputs'] != {recording_journal: recovery_plan['outputs'][recording_journal]}
            or segment_paths['outputs'].keys() != {recording_journal}):
        raise ValueError('Invalid recording segment paths checkpoint')

    update_labels_patch = PORT / 'browser-update-labels.patch'
    update_labels = json.loads(update_labels_patch.with_suffix('.json').read_text())
    browser_views = {'submodules/BrowserUI/Sources/NagramiXBrowser' + part + '.swift' for part in ('Home', 'Sheet')}
    if (hashlib.sha256(update_labels_patch.read_bytes()).hexdigest() != update_labels['patch_sha256']
            or update_labels['upstream_pin'] != plan['target_pin']
            or update_labels['base_tree'] != segment_paths['native_tree']
            or update_labels['inputs'] != {path: browser_recovery['outputs'][path] for path in browser_views}
            or update_labels['outputs'].keys() != browser_views):
        raise ValueError('Invalid browser update labels checkpoint')

    argument_order_patch = PORT / 'settings-argument-order.patch'
    argument_order = json.loads(argument_order_patch.with_suffix('.json').read_text())
    settings_controller_path = 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift'
    if (hashlib.sha256(argument_order_patch.read_bytes()).hexdigest() != argument_order['patch_sha256']
            or argument_order['upstream_pin'] != plan['target_pin']
            or argument_order['base_tree'] != update_labels['native_tree']
            or argument_order['inputs'] != {settings_controller_path: browser_plan['outputs'][settings_controller_path]}
            or argument_order['outputs'].keys() != {settings_controller_path}):
        raise ValueError('Invalid settings argument order checkpoint')

    start_patch = PORT / 'browser-start.patch'
    start_plan = json.loads(start_patch.with_suffix('.json').read_text())
    start_catalog = PORT / 'browser-start-localization.json'
    start_labels = json.loads(start_catalog.read_text())
    start_new = {'submodules/BrowserUI/Sources/NagramiXBrowser' + part + '.swift'
                 for part in ('Icon', 'Library', 'Panels', 'Start')}
    start_inputs = dict.fromkeys(start_new)
    start_inputs['submodules/BrowserUI/Sources/BrowserAddressBarComponent.swift'] = '2092f26c9369fc437533e0c214d4b6b33ad71154252420ef58a0001996f24dc9'
    for path, stage in (
            ('submodules/BrowserUI/Sources/NagramiXBrowserHome.swift', update_labels),
            ('submodules/BrowserUI/Sources/NagramiXBrowserRules.swift', browser_recovery),
            ('submodules/SettingsUI/Sources/Data and Storage/WebBrowserSettingsController.swift', browser_plan)):
        start_inputs[path] = stage['outputs'][path]
    start_keys = 'Engine AddEngine CustomEngine EditSite Name SiteAddress SearchAddress QueryPattern Wikipedia'.split()
    if (hashlib.sha256(start_patch.read_bytes()).hexdigest() != start_plan['patch_sha256']
            or hashlib.sha256(start_catalog.read_bytes()).hexdigest() != start_plan['localization_sha256']
            or start_plan['upstream_pin'] != plan['target_pin'] or start_plan['base_tree'] != argument_order['native_tree']
            or start_plan['inputs'] != start_inputs or start_plan['outputs'].keys() != start_inputs.keys()
            or start_labels.keys() != {'NagramiX.Browser.' + key for key in start_keys}
            or any(values.keys() != language_codes or not all(value.strip() for value in values.values())
                   for values in start_labels.values())
            or any(value.count('%s') != 1 for value in start_labels['NagramiX.Browser.QueryPattern'].values())):
        raise ValueError('Invalid browser start checkpoint')

    browser_icons_patch = PORT / 'browser-settings-icons.patch'
    browser_icons = json.loads(browser_icons_patch.with_suffix('.json').read_text())
    browser_settings = 'submodules/SettingsUI/Sources/Data and Storage/'
    browser_icon_inputs = {
        browser_settings + name: stage['outputs'][browser_settings + name]
        for name, stage in [('WebBrowserItem.swift', browser_plan), ('WebBrowserSettingsController.swift', start_plan)]
    }
    if (hashlib.sha256(browser_icons_patch.read_bytes()).hexdigest() != browser_icons['patch_sha256']
            or browser_icons['upstream_pin'] != plan['target_pin'] or browser_icons['base_tree'] != start_plan['native_tree']
            or browser_icons['inputs'] != browser_icon_inputs or browser_icons['outputs'].keys() != browser_icon_inputs.keys()):
        raise ValueError('Invalid browser settings icons checkpoint')

    language_cards_patch = PORT / 'language-voice-cards.patch'
    language_cards = json.loads(language_cards_patch.with_suffix('.json').read_text())
    language_card_inputs = {
        path: cards['outputs'][path] for path in (
            cards_helper, speech_prefs, 'submodules/TranslateUI/Sources/NagramiXTranslationPreferences.swift')
    }
    if (hashlib.sha256(language_cards_patch.read_bytes()).hexdigest() != language_cards['patch_sha256']
            or language_cards['upstream_pin'] != plan['target_pin']
            or language_cards['base_tree'] != browser_icons['native_tree']
            or language_cards['inputs'] != language_card_inputs
            or language_cards['outputs'].keys() != language_card_inputs.keys()):
        raise ValueError('Invalid translation and transcription cards checkpoint')

    attachment_recording_patch = PORT / 'attachment-recording.patch'
    attachment_recording = json.loads(attachment_recording_patch.with_suffix('.json').read_text())
    attachment_catalog = PORT / 'attachment-recording-localization.json'
    attachment_labels = json.loads(attachment_catalog.read_text())
    attachment_inputs = {
        'submodules/AttachmentUI/Sources/AttachmentController.swift': '87496d7f1c0f4b9d0ebb0152160ba1504e54f6b96694716fa8b37986f8bcfe75',
        'submodules/AttachmentUI/Sources/AttachmentPanel.swift': '352da49864f73678023dba0c39831de257d135731575a65c174965cef1b848c6',
        recording_session: capture_plan['outputs'][recording_session],
    }
    for path, stage in [('Chat/ChatControllerLoadDisplayNode.swift', recording_plan),
                        ('ChatControllerOpenAttachmentMenu.swift', recording_plan),
                        ('Chat/NagramiXRecordingUI.swift', recovery_plan)]:
        attachment_inputs[recording_ui + path] = stage['outputs'][recording_ui + path]
    if (hashlib.sha256(attachment_recording_patch.read_bytes()).hexdigest() != attachment_recording['patch_sha256']
            or hashlib.sha256(attachment_catalog.read_bytes()).hexdigest() != attachment_recording['localization_sha256']
            or attachment_recording['upstream_pin'] != plan['target_pin']
            or attachment_recording['base_tree'] != language_cards['native_tree']
            or attachment_recording['inputs'] != attachment_inputs
            or attachment_recording['outputs'].keys() != attachment_inputs.keys()
            or attachment_labels.keys() != {'NagramiX.ScreenRecording.Button'}
            or any(values.keys() != language_codes or not all(value.strip() for value in values.values())
                   for values in attachment_labels.values())):
        raise ValueError('Invalid attachment recording checkpoint')

    attachment_order_patch = PORT / 'attachment-order.patch'
    attachment_order = json.loads(attachment_order_patch.with_suffix('.json').read_text())
    order_inputs = {
        path: attachment_recording['outputs'][path] for path in (
            recording_ui + 'Chat/ChatControllerLoadDisplayNode.swift',
            recording_ui + 'ChatControllerOpenAttachmentMenu.swift')
    }
    if (hashlib.sha256(attachment_order_patch.read_bytes()).hexdigest() != attachment_order['patch_sha256']
            or attachment_order['upstream_pin'] != plan['target_pin']
            or attachment_order['base_tree'] != attachment_recording['native_tree']
            or attachment_order['inputs'] != order_inputs or attachment_order['outputs'].keys() != order_inputs.keys()):
        raise ValueError('Invalid attachment order checkpoint')

    round_patch = PORT / 'round-inline-preview.patch'
    round_plan = json.loads(round_patch.with_suffix('.json').read_text())
    round_page = 'submodules/SettingsUI/Sources/NagramiXRoundQualityController.swift'
    round_view = 'submodules/SettingsUI/Sources/NagramiXRoundPreview.swift'
    round_asset = 'Telegram/Telegram-iOS/Resources/NagramiXRoundPreview.mp4'
    round_movie = (PORT / Path(round_asset).name).read_bytes()
    if (hashlib.sha256(round_patch.read_bytes()).hexdigest() != round_plan['patch_sha256']
            or round_plan['upstream_pin'] != plan['target_pin']
            or round_plan['base_tree'] != attachment_order['native_tree']
            or round_plan['inputs'] != {round_page: cards['outputs'][round_page], round_view: None, round_asset: None}
            or round_plan['inputs'].keys() != round_plan['outputs'].keys()
            or hashlib.sha256(round_movie).hexdigest() != round_plan['outputs'][round_asset]):
        raise ValueError('Invalid round preview checkpoint')

    live_glass_patch = PORT / 'message-glass-live-layout.patch'
    live_glass = json.loads(live_glass_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(live_glass_patch.read_bytes()).hexdigest() != live_glass['patch_sha256']
            or live_glass['upstream_pin'] != plan['target_pin']
            or live_glass['base_tree'] != round_plan['native_tree']
            or live_glass['inputs'] != glass_first_display['outputs']
            or live_glass['outputs'].keys() != live_glass['inputs'].keys()):
        raise ValueError('Invalid live message glass layout checkpoint')

    export_confirmation_patch = PORT / 'settings-export-confirmation.patch'
    export_confirmation = json.loads(export_confirmation_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(export_confirmation_patch.read_bytes()).hexdigest() != export_confirmation['patch_sha256']
            or export_confirmation['upstream_pin'] != plan['target_pin']
            or export_confirmation['base_tree'] != live_glass['native_tree']
            or export_confirmation['inputs'] != {transfer_controller: browser_plan['outputs'][transfer_controller]}
            or export_confirmation['outputs'].keys() != {transfer_controller}):
        raise ValueError('Invalid settings export confirmation checkpoint')

    orbit_patch = PORT / 'onboarding-neon-orbits.patch'
    orbit_plan = json.loads(orbit_patch.with_suffix('.json').read_text())
    orbit_files = {f'Telegram/Telegram-iOS/Resources/NagramiXOrbit{i}.nxmotion':
                   (PORT / orbit_patch.stem / f'NagramiXOrbit{i}.nxmotion').read_bytes() for i in range(7)}
    orbit_inputs = dict(logo_plan['outputs'])
    for extension in ('h', 'm'):
        orbit_inputs[str(Path(intro_controller).with_name('NagramiXOrbitView.' + extension))] = None
    orbit_inputs.update(dict.fromkeys(orbit_files))
    if (hashlib.sha256(orbit_patch.read_bytes()).hexdigest() != orbit_plan['patch_sha256']
            or orbit_plan['upstream_pin'] != plan['target_pin']
            or orbit_plan['base_tree'] != export_confirmation['native_tree']
            or orbit_plan['inputs'] != orbit_inputs or orbit_plan['outputs'].keys() != orbit_inputs.keys()
            or any(hashlib.sha256(data).hexdigest() != orbit_plan['outputs'][path] for path, data in orbit_files.items())):
        raise ValueError('Invalid onboarding animation checkpoint')

    browser_tab_patch = PORT / 'browser-tab.patch'
    browser_tab = json.loads(browser_tab_patch.with_suffix('.json').read_text())
    tab_catalog = PORT / 'browser-tab-localization.json'
    tab_labels = json.loads(tab_catalog.read_text())
    globe_path = 'submodules/TelegramUI/Resources/Animations/NagramiXTabBrowser.tgs'
    globe = (PORT / Path(globe_path).name).read_bytes()
    browser_tab_inputs = {globe_path: None}
    for path, stage in [('submodules/BrowserUI/Sources/NagramiXBrowserHome.swift', start_plan),
                        ('submodules/TelegramUI/Sources/TelegramRootController.swift', browser_plan)]:
        browser_tab_inputs[path] = stage['outputs'][path]
    if (hashlib.sha256(browser_tab_patch.read_bytes()).hexdigest() != browser_tab['patch_sha256']
            or browser_tab['upstream_pin'] != plan['target_pin'] or browser_tab['base_tree'] != orbit_plan['native_tree']
            or browser_tab['inputs'] != browser_tab_inputs or browser_tab['outputs'].keys() != browser_tab_inputs.keys()
            or hashlib.sha256(globe).hexdigest() != browser_tab['outputs'][globe_path]
            or hashlib.sha256(tab_catalog.read_bytes()).hexdigest() != browser_tab['localization_sha256']
            or tab_labels.keys() != {'NagramiX.Tabs.HideBrowserAction'}
            or any(values.keys() != language_codes or not all(value.strip() for value in values.values())
                   for values in tab_labels.values())):
        raise ValueError('Invalid browser tab checkpoint')

    toolbar_patch = PORT / 'browser-toolbar.patch'
    toolbar_plan = json.loads(toolbar_patch.with_suffix('.json').read_text())
    browser_home = 'submodules/BrowserUI/Sources/NagramiXBrowserHome.swift'
    if (hashlib.sha256(toolbar_patch.read_bytes()).hexdigest() != toolbar_plan['patch_sha256']
            or toolbar_plan['upstream_pin'] != plan['target_pin']
            or toolbar_plan['base_tree'] != browser_tab['native_tree']
            or toolbar_plan['inputs'] != {browser_home: browser_tab['outputs'][browser_home]}
            or toolbar_plan['outputs'].keys() != {browser_home}):
        raise ValueError('Invalid browser toolbar checkpoint')

    protection_patch = PORT / 'browser-protection.patch'
    protection_plan = json.loads(protection_patch.with_suffix('.json').read_text())
    protection_catalog = PORT / 'browser-protection-localization.json'
    protection_labels = json.loads(protection_catalog.read_text())
    protection_inputs = {browser_home: toolbar_plan['outputs'][browser_home]}
    for filename, previous in [('Rules', start_plan), ('Protection', browser_recovery)]:
        path = f'submodules/BrowserUI/Sources/NagramiXBrowser{filename}.swift'
        protection_inputs[path] = previous['outputs'][path]
    if (hashlib.sha256(protection_patch.read_bytes()).hexdigest() != protection_plan['patch_sha256']
            or hashlib.sha256(protection_catalog.read_bytes()).hexdigest() != protection_plan['localization_sha256']
            or protection_plan['upstream_pin'] != plan['target_pin']
            or protection_plan['base_tree'] != toolbar_plan['native_tree']
            or protection_plan['inputs'] != protection_inputs
            or protection_plan['outputs'].keys() != protection_inputs.keys()
            or not protection_labels
            or any(not key.startswith('NagramiX.Browser.') or values.keys() != language_codes
                   or not all(value.strip() for value in values.values()) for key, values in protection_labels.items())):
        raise ValueError('Invalid browser protection checkpoint')

    browser_source_patch = PORT / 'browser-source-recovery.patch'
    browser_source_plan = json.loads(browser_source_patch.with_suffix('.json').read_text())
    protection_path = 'submodules/BrowserUI/Sources/NagramiXBrowserProtection.swift'
    if (hashlib.sha256(browser_source_patch.read_bytes()).hexdigest() != browser_source_plan['patch_sha256']
            or browser_source_plan['upstream_pin'] != plan['target_pin']
            or browser_source_plan['base_tree'] != protection_plan['native_tree']
            or browser_source_plan['inputs'] != {protection_path: protection_plan['outputs'][protection_path]}
            or browser_source_plan['outputs'].keys() != {protection_path}):
        raise ValueError('Invalid browser source recovery checkpoint')

    round_capture_patch = PORT / 'round-preview-capture.patch'
    round_capture = json.loads(round_capture_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(round_capture_patch.read_bytes()).hexdigest() != round_capture['patch_sha256']
            or round_capture['upstream_pin'] != plan['target_pin']
            or round_capture['base_tree'] != browser_source_plan['native_tree']
            or round_capture['inputs'] != {round_view: round_plan['outputs'][round_view]}
            or round_capture['outputs'].keys() != {round_view}):
        raise ValueError('Invalid round preview capture checkpoint')

    orbit_types_patch = PORT / 'orbit-scalar-types.patch'
    orbit_types = json.loads(orbit_types_patch.with_suffix('.json').read_text())
    orbit_view_path = str(Path(intro_controller).with_name('NagramiXOrbitView.m'))
    if (hashlib.sha256(orbit_types_patch.read_bytes()).hexdigest() != orbit_types['patch_sha256']
            or orbit_types['upstream_pin'] != plan['target_pin']
            or orbit_types['base_tree'] != round_capture['native_tree']
            or orbit_types['inputs'] != {orbit_view_path: orbit_plan['outputs'][orbit_view_path]}
            or orbit_types['outputs'].keys() != {orbit_view_path}):
        raise ValueError('Invalid Intro 1 scalar types checkpoint')

    glass_surface_patch = PORT / 'message-glass-surface-resize.patch'
    glass_surface = json.loads(glass_surface_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(glass_surface_patch.read_bytes()).hexdigest() != glass_surface['patch_sha256']
            or glass_surface['upstream_pin'] != plan['target_pin']
            or glass_surface['base_tree'] != orbit_types['native_tree']
            or glass_surface['inputs'] != live_glass['outputs']
            or glass_surface['outputs'].keys() != glass_surface['inputs'].keys()):
        raise ValueError('Invalid message glass surface resize checkpoint')

    shot_render_patch = PORT / 'long-screenshot-rendering.patch'
    shot_render = json.loads(shot_render_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(shot_render_patch.read_bytes()).hexdigest() != shot_render['patch_sha256']
            or shot_render['upstream_pin'] != plan['target_pin']
            or shot_render['base_tree'] != glass_surface['native_tree']
            or shot_render['inputs'] != live_rows['outputs']
            or shot_render['outputs'].keys() != {shot_scroll_path}):
        raise ValueError('Invalid long screenshot rendering checkpoint')

    glass_layout_patch = PORT / 'message-glass-final-layout.patch'
    glass_layout = json.loads(glass_layout_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(glass_layout_patch.read_bytes()).hexdigest() != glass_layout['patch_sha256']
            or glass_layout['upstream_pin'] != plan['target_pin']
            or glass_layout['base_tree'] != shot_render['native_tree']
            or glass_layout['inputs'] != glass_surface['outputs']
            or glass_layout['outputs'].keys() != glass_layout['inputs'].keys()):
        raise ValueError('Invalid message glass final layout checkpoint')

    alert_path = 'submodules/Display/Source/NativeWindowHostView.swift'
    alert_patch = PORT / 'native-alert-word-wrap.patch'
    alert_plan = json.loads(alert_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(alert_patch.read_bytes()).hexdigest() != alert_plan['patch_sha256']
            or alert_plan['upstream_pin'] != plan['target_pin']
            or alert_plan['base_tree'] != glass_layout['native_tree']
            or alert_plan['inputs'].keys() != {alert_path}
            or alert_plan['outputs'].keys() != {alert_path}):
        raise ValueError('Invalid native alert word wrap checkpoint')

    presenters_patch = PORT / 'native-alert-presenters.patch'
    presenters = json.loads(presenters_patch.with_suffix('.json').read_text())
    presenter_paths = {
        alert_path, shot_scroll_path,
        'submodules/MediaPickerUI/Sources/NagramiXAlbumEditorController.swift',
        'submodules/TelegramUI/Sources/Chat/NagramiXHiddenChatSession.swift',
        'submodules/TelegramUI/Sources/Chat/NagramiXRecordingUI.swift',
    }
    if (hashlib.sha256(presenters_patch.read_bytes()).hexdigest() != presenters['patch_sha256']
            or presenters['upstream_pin'] != plan['target_pin']
            or presenters['base_tree'] != alert_plan['native_tree']
            or presenters['inputs'].keys() != presenter_paths
            or presenters['outputs'].keys() != presenter_paths
            or presenters['inputs'][alert_path] != alert_plan['outputs'][alert_path]
            or presenters['inputs'][shot_scroll_path] != shot_render['outputs'][shot_scroll_path]):
        raise ValueError('Invalid native alert presenters checkpoint')

    engine_panel = 'submodules/BrowserUI/Sources/NagramiXBrowserPanels.swift'
    engine_check_patch = PORT / 'browser-engine-checkmark.patch'
    engine_check = json.loads(engine_check_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(engine_check_patch.read_bytes()).hexdigest() != engine_check['patch_sha256']
            or engine_check['upstream_pin'] != plan['target_pin']
            or engine_check['base_tree'] != presenters['native_tree']
            or engine_check['inputs'] != {engine_panel: start_plan['outputs'][engine_panel]}
            or engine_check['outputs'].keys() != {engine_panel}):
        raise ValueError('Invalid browser engine checkmark checkpoint')

    rec_edit_patch = PORT / 'recording-editor.patch'
    rec_edit = json.loads(rec_edit_patch.with_suffix('.json').read_text())
    rec_catalog = PORT / 'recording-editor-localization.json'
    rec_labels = json.loads(rec_catalog.read_text())
    rec_root = 'submodules/TelegramUI/'
    rec_chat = rec_root + 'Sources/Chat/NagramiX'
    rec_new = {rec_chat + 'Recording' + kind + '.swift' for kind in ('Edit', 'Editor', 'Library', 'Render')}
    rec_paths = rec_new | {
        rec_root + 'Sources/AccountContext.swift', rec_root + 'Sources/ChatController.swift',
        rec_root + 'Components/PeerInfo/PeerInfoPaneNode/Sources/PeerInfoPaneNode.swift',
        rec_root + 'Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreen.swift',
        rec_root + 'Components/PeerInfo/ProfileScreen/Sources/ProfilePaneInteraction.swift',
        rec_root + 'Components/PeerInfo/ProfileScreen/Sources/Actions/ProfileMessageActions.swift',
        rec_root + 'Components/PeerInfo/PeerInfoPanes/Sources/PeerInfoPaneContainerNode.swift',
        rec_root + 'Components/PeerInfo/PeerInfoData/Sources/PeerInfoData.swift',
        rec_chat + 'RecordingJournal.swift', rec_chat + 'RecordingMedia.swift',
        rec_chat + 'RecordingUI.swift', rec_chat + 'ScreenRecording.swift',
    }
    if (hashlib.sha256(rec_edit_patch.read_bytes()).hexdigest() != rec_edit['patch_sha256']
            or hashlib.sha256(rec_catalog.read_bytes()).hexdigest() != rec_edit['localization_sha256']
            or rec_edit['upstream_pin'] != plan['target_pin'] or rec_edit['base_tree'] != engine_check['native_tree']
            or rec_edit['inputs'].keys() != rec_paths or rec_edit['outputs'].keys() != rec_paths
            or {path for path, digest in rec_edit['inputs'].items() if digest is None} != rec_new
            or rec_edit['inputs'][rec_chat + 'RecordingUI.swift'] != presenters['outputs'][rec_chat + 'RecordingUI.swift']
            or len(rec_labels) != 10 or any(set(values) != language_codes or not all(values.values()) for values in rec_labels.values())):
        raise ValueError('Invalid recording editor checkpoint')

    compact_patch = PORT / 'browser-compact.patch'
    compact = json.loads(compact_patch.with_suffix('.json').read_text())
    compact_catalog = PORT / 'browser-compact-localization.json'
    compact_labels = json.loads(compact_catalog.read_text())
    compact_inputs = {}
    for filename, previous in [('BrowserScreen', browser_plan), ('NagramiXBrowserSheet', update_labels),
                               ('NagramiXBrowserLibrary', start_plan), ('NagramiXBrowserStart', start_plan)]:
        path = f'submodules/BrowserUI/Sources/{filename}.swift'
        compact_inputs[path] = previous['outputs'][path]
    if (hashlib.sha256(compact_patch.read_bytes()).hexdigest() != compact['patch_sha256']
            or hashlib.sha256(compact_catalog.read_bytes()).hexdigest() != compact['localization_sha256']
            or compact['upstream_pin'] != plan['target_pin'] or compact['base_tree'] != rec_edit['native_tree']
            or compact['inputs'] != compact_inputs or compact['outputs'].keys() != compact_inputs.keys()
            or compact_labels.keys() != {'NagramiX.Browser.BlockingSettings'}
            or any(set(values) != language_codes or not all(values.values()) for values in compact_labels.values())):
        raise ValueError('Invalid compact browser checkpoint')

    resources_patch = PORT / 'recording-engine-resources.patch'
    resources_plan = json.loads(resources_patch.with_suffix('.json').read_text())
    engine_path = 'submodules/TelegramCore/Sources/TelegramEngine/Resources/TelegramEngineResources.swift'
    library_path = rec_chat + 'RecordingLibrary.swift'
    if (hashlib.sha256(resources_patch.read_bytes()).hexdigest() != resources_plan['patch_sha256']
            or resources_plan['upstream_pin'] != plan['target_pin']
            or resources_plan['base_tree'] != compact['native_tree']
            or resources_plan['inputs'].keys() != {engine_path, library_path}
            or resources_plan['outputs'].keys() != resources_plan['inputs'].keys()
            or resources_plan['inputs'][library_path] != rec_edit['outputs'][library_path]):
        raise ValueError('Invalid recording engine resources checkpoint')

    share_capture_patch = PORT / 'recording-share-capture.patch'
    share_capture = json.loads(share_capture_patch.with_suffix('.json').read_text())
    recording_ui = rec_chat + 'RecordingUI.swift'
    if (hashlib.sha256(share_capture_patch.read_bytes()).hexdigest() != share_capture['patch_sha256']
            or share_capture['upstream_pin'] != plan['target_pin']
            or share_capture['base_tree'] != resources_plan['native_tree']
            or share_capture['inputs'] != {recording_ui: rec_edit['outputs'][recording_ui]}
            or share_capture['outputs'].keys() != {recording_ui}):
        raise ValueError('Invalid recording share capture checkpoint')

    bookmarks_patch = PORT / 'browser-bookmarks.patch'
    bookmarks = json.loads(bookmarks_patch.with_suffix('.json').read_text())
    bookmarks_catalog = PORT / 'browser-bookmarks-localization.json'
    bookmarks_labels = json.loads(bookmarks_catalog.read_text())
    bookmarks_inputs = {}
    for component, previous in [('Home', protection_plan), ('Library', compact), ('Start', compact)]:
        path = f'submodules/BrowserUI/Sources/NagramiXBrowser{component}.swift'
        bookmarks_inputs[path] = previous['outputs'][path]
    if (hashlib.sha256(bookmarks_patch.read_bytes()).hexdigest() != bookmarks['patch_sha256']
            or hashlib.sha256(bookmarks_catalog.read_bytes()).hexdigest() != bookmarks['localization_sha256']
            or bookmarks['upstream_pin'] != plan['target_pin'] or bookmarks['base_tree'] != share_capture['native_tree']
            or bookmarks['inputs'] != bookmarks_inputs or bookmarks['outputs'].keys() != bookmarks_inputs.keys()
            or bookmarks_labels.keys() != {'NagramiX.Browser.DeleteBookmarkPrompt'}
            or any(set(values) != language_codes or not all(values.values()) for values in bookmarks_labels.values())):
        raise ValueError('Invalid browser bookmarks checkpoint')

    shield_patch = PORT / 'browser-protection-icon.patch'
    shield_plan = json.loads(shield_patch.with_suffix('.json').read_text())
    shield_inputs = {}
    for component, previous in [('BrowserScreen', compact), ('NagramiXBrowserHome', bookmarks)]:
        path = f'submodules/BrowserUI/Sources/{component}.swift'
        shield_inputs[path] = previous['outputs'][path]
    if (hashlib.sha256(shield_patch.read_bytes()).hexdigest() != shield_plan['patch_sha256']
            or shield_plan['upstream_pin'] != plan['target_pin'] or shield_plan['base_tree'] != bookmarks['native_tree']
            or shield_plan['inputs'] != shield_inputs or shield_plan['outputs'].keys() != shield_inputs.keys()):
        raise ValueError('Invalid browser protection icon checkpoint')

    search_patch = PORT / 'browser-search-field.patch'
    search_plan = json.loads(search_patch.with_suffix('.json').read_text())
    search_inputs = {}
    for component, previous in [('Home', shield_plan), ('Library', bookmarks), ('Start', bookmarks)]:
        path = f'submodules/BrowserUI/Sources/NagramiXBrowser{component}.swift'
        search_inputs[path] = previous['outputs'][path]
    if (hashlib.sha256(search_patch.read_bytes()).hexdigest() != search_plan['patch_sha256']
            or search_plan['upstream_pin'] != plan['target_pin'] or search_plan['base_tree'] != shield_plan['native_tree']
            or search_plan['inputs'] != search_inputs or search_plan['outputs'].keys() != search_inputs.keys()):
        raise ValueError('Invalid browser search field checkpoint')

    offline_patch = PORT / 'appearance-offline.patch'
    offline = json.loads(offline_patch.with_suffix('.json').read_text())
    root_controller = 'submodules/TelegramUI/Sources/TelegramRootController.swift'
    sync_path = 'submodules/TelegramCore/Sources/NagramiXAppearanceSync.swift'
    offline_inputs = {
        **appearance['outputs'],
        root_controller: browser_tab['outputs'][root_controller],
        sync_path: None,
        'submodules/TelegramCore/Sources/TelegramEngine/AccountData/UpdateAccountPeerName.swift':
            '8e9bbb4ab846c478f93f77985f437f5d3f753559844633e5d8a62776c384d854',
    }
    if (hashlib.sha256(offline_patch.read_bytes()).hexdigest() != offline['patch_sha256']
            or offline['upstream_pin'] != plan['target_pin'] or offline['base_tree'] != search_plan['native_tree']
            or offline['inputs'] != offline_inputs or offline['outputs'].keys() != offline_inputs.keys()):
        raise ValueError('Invalid offline appearance reset checkpoint')

    layout_patch = PORT / 'native-alert-layout.patch'
    alert_layout = json.loads(layout_patch.with_suffix('.json').read_text())
    layout_catalog = PORT / 'native-alert-layout-localization.json'
    alert_edits = json.loads(layout_catalog.read_bytes())
    reset_info = 'NagramiX.Appearance.Reset.Info'
    if (hashlib.sha256(layout_patch.read_bytes()).hexdigest() != alert_layout['patch_sha256']
            or hashlib.sha256(layout_catalog.read_bytes()).hexdigest() != alert_layout['localization_sha256']
            or alert_layout['upstream_pin'] != plan['target_pin'] or alert_layout['base_tree'] != offline['native_tree']
            or alert_layout['inputs'] != {alert_path: presenters['outputs'][alert_path]}
            or alert_layout['outputs'].keys() != {alert_path}
            or alert_edits.keys() != {reset_info} or not alert_edits[reset_info]
            or not alert_edits[reset_info].keys() <= appearance_labels[reset_info].keys()
            or any(len(text.splitlines()) != 2 or '%' in text or not all(line.strip() for line in text.splitlines())
                   for text in alert_edits[reset_info].values())):
        raise ValueError('Invalid native alert layout checkpoint')

    coverage_patch = PORT / 'alert-text-coverage.patch'
    coverage = json.loads(coverage_patch.with_suffix('.json').read_text())
    alert_sources = {
        'submodules/AlertUI/Sources/TextAlertWithEntitiesController.swift',
        'submodules/ArchivedStickerPacksNotice/Sources/ArchivedStickerPacksNoticeController.swift',
        'submodules/BotPaymentsUI/Sources/TipEditController.swift',
        'submodules/BrowserUI/Sources/BrowserExceptionDomainAlertContentNode.swift',
        'submodules/Display/Source/ActionSheetTextItem.swift',
        'submodules/Display/Source/TextAlertController.swift',
        'submodules/LanguageSuggestionUI/Sources/LanguageSuggestionController.swift',
        'submodules/PromptUI/Sources/PromptController.swift',
        'submodules/TelegramUI/Components/AlertComponent/Sources/AlertContent.swift',
        'submodules/TelegramUI/Components/Stickers/StickerPackEditTitleController/Sources/StickerPackEditTitleController.swift',
        'submodules/TelegramUI/Components/SuggestedPostApproveAlert/Sources/SuggestedPostApproveAlert.swift',
        'submodules/TelegramUI/Sources/ChatMessageActionUrlAuthController.swift',
    }
    if (hashlib.sha256(coverage_patch.read_bytes()).hexdigest() != coverage['patch_sha256']
            or coverage['upstream_pin'] != plan['target_pin'] or coverage['base_tree'] != alert_layout['native_tree']
            or coverage['inputs'].keys() != alert_sources | {alert_path, recording_ui}
            or coverage['inputs'][alert_path] != alert_layout['outputs'][alert_path]
            or coverage['inputs'][recording_ui] != share_capture['outputs'][recording_ui]
            or coverage['outputs'].keys() != coverage['inputs'].keys()):
        raise ValueError('Invalid alert text coverage checkpoint')

    precision_patch = PORT / 'long-screenshot-precision.patch'
    precision = json.loads(precision_patch.with_suffix('.json').read_text())
    precision_catalog = PORT / 'long-screenshot-precision-localization.json'
    precision_labels = json.loads(precision_catalog.read_bytes())
    if (hashlib.sha256(precision_patch.read_bytes()).hexdigest() != precision['patch_sha256']
            or hashlib.sha256(precision_catalog.read_bytes()).hexdigest() != precision['localization_sha256']
            or precision['upstream_pin'] != plan['target_pin'] or precision['base_tree'] != coverage['native_tree']
            or precision['inputs'] != {shot_scroll_path: presenters['outputs'][shot_scroll_path]}
            or precision['outputs'].keys() != {shot_scroll_path}
            or precision_labels.keys() != {'NagramiX.LongScreenshot.' + k for k in ('ResumePNG', 'Precise', 'Missing')}
            or any(t.keys() != language_codes or not all(v.strip() and '%' not in v for v in t.values())
                   for t in precision_labels.values())):
        raise ValueError('Invalid long screenshot precision checkpoint')

    tails_patch = PORT / 'message-glass-tails.patch'
    tails = json.loads(tails_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(tails_patch.read_bytes()).hexdigest() != tails['patch_sha256']
            or tails['upstream_pin'] != plan['target_pin']
            or tails['base_tree'] != precision['native_tree']
            or tails['inputs'] != glass_layout['outputs']
            or tails['outputs'].keys() != tails['inputs'].keys()):
        raise ValueError('Invalid message glass tail checkpoint')

    send_patch = PORT / 'long-screenshot-send.patch'
    send_plan = json.loads(send_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(send_patch.read_bytes()).hexdigest() != send_plan['patch_sha256']
            or send_plan['upstream_pin'] != plan['target_pin']
            or send_plan['base_tree'] != tails['native_tree']
            or send_plan['inputs'] != precision['outputs']
            or send_plan['outputs'].keys() != {shot_scroll_path}):
        raise ValueError('Invalid long screenshot send checkpoint')

    transcription_glass_patch = PORT / 'message-glass-transcription.patch'
    transcription_glass = json.loads(transcription_glass_patch.with_suffix('.json').read_text())
    bounds_source = 'submodules/Display/Source/ContainedViewLayoutTransition.swift'
    if (hashlib.sha256(transcription_glass_patch.read_bytes()).hexdigest() != transcription_glass['patch_sha256']
            or transcription_glass['upstream_pin'] != plan['target_pin']
            or transcription_glass['base_tree'] != send_plan['native_tree']
            or transcription_glass['inputs'] != {
                **tails['outputs'],
                bounds_source: 'b8e26e807f79314823177f556ef268dc996dcb2c7a243d7175dcc8d9fd4630ae',
            }
            or transcription_glass['outputs'].keys() != transcription_glass['inputs'].keys()):
        raise ValueError('Invalid message glass transcription checkpoint')

    motion_patch = PORT / 'transcription-motion.patch'
    motion = json.loads(motion_patch.with_suffix('.json').read_text())
    chat_components = 'submodules/TelegramUI/Components/Chat/'
    voice_node = chat_components + 'ChatMessageInteractiveFileNode/Sources/ChatMessageInteractiveFileNode.swift'
    video_node = chat_components + 'ChatMessageInteractiveInstantVideoNode/Sources/ChatMessageInteractiveInstantVideoNode.swift'
    video_bubble = chat_components + 'ChatMessageInstantVideoBubbleContentNode/Sources/ChatMessageInstantVideoBubbleContentNode.swift'
    if (hashlib.sha256(motion_patch.read_bytes()).hexdigest() != motion['patch_sha256']
            or motion['upstream_pin'] != plan['target_pin']
            or motion['base_tree'] != transcription_glass['native_tree']
            or motion['inputs'] != {
                voice_node: retained_audio_plan['outputs'][voice_node],
                video_node: round_result_plan['outputs'][video_node],
                video_bubble: message_plan['outputs'][video_bubble],
                bubble_item_path: glass_long_send['outputs'][bubble_item_path],
            }
            or motion['outputs'].keys() != motion['inputs'].keys()):
        raise ValueError('Invalid transcription motion checkpoint')

    glass_mask_patch = PORT / 'message-glass-mask.patch'
    glass_mask = json.loads(glass_mask_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(glass_mask_patch.read_bytes()).hexdigest() != glass_mask['patch_sha256']
            or glass_mask['upstream_pin'] != plan['target_pin']
            or glass_mask['base_tree'] != motion['native_tree']
            or glass_mask['inputs'] != {
                **{path: transcription_glass['outputs'][path] for path in tails['outputs']},
                video_bubble: motion['outputs'][video_bubble],
                bubble_item_path: motion['outputs'][bubble_item_path],
            }
            or glass_mask['outputs'].keys() != glass_mask['inputs'].keys()):
        raise ValueError('Invalid message glass mask checkpoint')

    performance_patch = PORT / 'launch-chat-performance.patch'
    performance = json.loads(performance_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(performance_patch.read_bytes()).hexdigest() != performance['patch_sha256']
            or performance['upstream_pin'] != plan['target_pin']
            or performance['base_tree'] != glass_mask['native_tree']
            or performance['inputs'][bubble_item_path] != glass_mask['outputs'][bubble_item_path]
            or performance['outputs'].keys() != performance['inputs'].keys()):
        raise ValueError('Invalid launch and chat performance checkpoint')

    media_performance_patch = PORT / 'media-performance.patch'
    media_performance = json.loads(media_performance_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(media_performance_patch.read_bytes()).hexdigest() != media_performance['patch_sha256']
            or media_performance['upstream_pin'] != plan['target_pin']
            or media_performance['base_tree'] != performance['native_tree']
            or media_performance['inputs'][bubble_item_path] != performance['outputs'][bubble_item_path]
            or media_performance['outputs'].keys() != media_performance['inputs'].keys()):
        raise ValueError('Invalid media performance checkpoint')

    home_buttons_patch = PORT / 'browser-home-buttons.patch'
    home_buttons = json.loads(home_buttons_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(home_buttons_patch.read_bytes()).hexdigest() != home_buttons['patch_sha256']
            or home_buttons['upstream_pin'] != plan['target_pin']
            or home_buttons['base_tree'] != media_performance['native_tree']
            or home_buttons['inputs'] != {browser_home: media_performance['outputs'][browser_home]}
            or home_buttons['outputs'].keys() != {browser_home}):
        raise ValueError('Invalid browser home buttons checkpoint')

    folder_bar_patch = PORT / 'chat-folder-bar.patch'
    folder_bar = json.loads(folder_bar_patch.with_suffix('.json').read_text())
    folder_bar_paths = {
        'submodules/TelegramUI/Components/ChatList/ChatListV2ListHost/Sources/ChatListV2ListView.swift',
        'submodules/TelegramUI/Components/ChatListHeaderComponent/Sources/ChatListNavigationBar.swift',
    }
    if (hashlib.sha256(folder_bar_patch.read_bytes()).hexdigest() != folder_bar['patch_sha256']
            or folder_bar['upstream_pin'] != plan['target_pin']
            or folder_bar['base_tree'] != home_buttons['native_tree']
            or folder_bar['inputs'].keys() != folder_bar_paths
            or folder_bar['outputs'].keys() != folder_bar_paths):
        raise ValueError('Invalid chat folder bar checkpoint')

    unified_shot_patch = PORT / 'long-screenshot-unified.patch'
    unified_shot = json.loads(unified_shot_patch.with_suffix('.json').read_text())
    unified_shot_paths = {
        'submodules/AnimatedAvatarSetNode/Sources/AnimatedAvatarSetNode.swift',
        'submodules/TelegramUI/Components/EmojiTextAttachmentView/Sources/EmojiTextAttachmentView.swift',
        'submodules/TelegramUI/Sources/Chat/NagramiXLongScreenshot.swift',
    }
    if (hashlib.sha256(unified_shot_patch.read_bytes()).hexdigest() != unified_shot['patch_sha256']
            or unified_shot['upstream_pin'] != plan['target_pin']
            or unified_shot['base_tree'] != folder_bar['native_tree']
            or unified_shot['inputs'].keys() != unified_shot_paths
            or unified_shot['outputs'].keys() != unified_shot_paths):
        raise ValueError('Invalid unified long screenshot checkpoint')

    tabs_patch = PORT / 'long-screenshot-tabs.patch'
    tabs_plan = json.loads(tabs_patch.with_suffix('.json').read_text())
    tabs_catalog = PORT / 'long-screenshot-tabs-localization.json'
    tabs_labels = json.loads(tabs_catalog.read_bytes())
    if (hashlib.sha256(tabs_patch.read_bytes()).hexdigest() != tabs_plan['patch_sha256']
            or hashlib.sha256(tabs_catalog.read_bytes()).hexdigest() != tabs_plan['localization_sha256']
            or tabs_plan['upstream_pin'] != plan['target_pin']
            or tabs_plan['base_tree'] != unified_shot['native_tree']
            or tabs_plan['inputs'] != {shot_scroll_path: unified_shot['outputs'][shot_scroll_path]}
            or tabs_plan['outputs'].keys() != {shot_scroll_path}
            or tabs_labels.keys() != {'NagramiX.LongScreenshot.Screen', 'NagramiX.LongScreenshot.FullPage'}
            or any(t.keys() != language_codes or not all(v.strip() and '%' not in v for v in t.values())
                   for t in tabs_labels.values())):
        raise ValueError('Invalid long screenshot tabs checkpoint')

    captures_patch = PORT / 'apple-swift-captures.patch'
    captures = json.loads(captures_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(captures_patch.read_bytes()).hexdigest() != captures['patch_sha256']
            or captures['upstream_pin'] != plan['target_pin']
            or captures['base_tree'] != tabs_plan['native_tree']
            or captures['inputs'] != {protection_path: media_performance['outputs'][protection_path]}
            or captures['outputs'].keys() != {protection_path}):
        raise ValueError('Invalid browser rule queue capture checkpoint')

    shot_cache_patch = PORT / 'long-screenshot-cache.patch'
    shot_cache = json.loads(shot_cache_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(shot_cache_patch.read_bytes()).hexdigest() != shot_cache['patch_sha256']
            or shot_cache['upstream_pin'] != plan['target_pin']
            or shot_cache['base_tree'] != captures['native_tree']
            or shot_cache['inputs'] != {shot_scroll_path: tabs_plan['outputs'][shot_scroll_path]}
            or shot_cache['outputs'].keys() != {shot_scroll_path}):
        raise ValueError('Invalid long screenshot cache checkpoint')

    glass_coverage_patch = PORT / 'message-glass-coverage.patch'
    glass_coverage = json.loads(glass_coverage_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(glass_coverage_patch.read_bytes()).hexdigest() != glass_coverage['patch_sha256']
            or glass_coverage['upstream_pin'] != plan['target_pin']
            or glass_coverage['base_tree'] != shot_cache['native_tree']
            or glass_coverage['inputs'] != {
                message_glass_path: media_performance['outputs'][message_glass_path],
                panel_test_path: glass_mask['outputs'][panel_test_path],
                bubble_item_path: media_performance['outputs'][bubble_item_path],
            }
            or glass_coverage['outputs'].keys() != glass_coverage['inputs'].keys()):
        raise ValueError('Invalid message glass coverage checkpoint')

    glass_sequence_patch = PORT / 'message-glass-sequence.patch'
    glass_sequence = json.loads(glass_sequence_patch.with_suffix('.json').read_text())
    if (hashlib.sha256(glass_sequence_patch.read_bytes()).hexdigest() != glass_sequence['patch_sha256']
            or glass_sequence['upstream_pin'] != plan['target_pin']
            or glass_sequence['base_tree'] != glass_coverage['native_tree']
            or glass_sequence['inputs'] != {message_glass_path: glass_coverage['outputs'][message_glass_path]}
            or glass_sequence['outputs'].keys() != {message_glass_path}):
        raise ValueError('Invalid message glass sequence checkpoint')

    mic_patch = PORT / 'recording-microphone.patch'
    mic_plan = json.loads(mic_patch.with_suffix('.json').read_text())
    recording_media = rec_chat + 'RecordingMedia.swift'
    if (hashlib.sha256(mic_patch.read_bytes()).hexdigest() != mic_plan['patch_sha256']
            or mic_plan['upstream_pin'] != plan['target_pin']
            or mic_plan['base_tree'] != glass_sequence['native_tree']
            or mic_plan['inputs'] != {
                recording_media: rec_edit['outputs'][recording_media],
                recording_session: rec_edit['outputs'][recording_session],
                recording_ui: coverage['outputs'][recording_ui],
            }
            or mic_plan['outputs'].keys() != mic_plan['inputs'].keys()):
        raise ValueError('Invalid screen recording microphone checkpoint')

    controls_patch = PORT / 'recording-controls.patch'
    controls_plan = json.loads(controls_patch.with_suffix('.json').read_text())
    controls_catalog = PORT / 'recording-controls-localization.json'
    controls_labels = json.loads(controls_catalog.read_text())
    recording_editor = rec_chat + 'RecordingEditor.swift'
    if (hashlib.sha256(controls_patch.read_bytes()).hexdigest() != controls_plan['patch_sha256']
            or hashlib.sha256(controls_catalog.read_bytes()).hexdigest() != controls_plan['localization_sha256']
            or controls_plan['upstream_pin'] != plan['target_pin']
            or controls_plan['base_tree'] != mic_plan['native_tree']
            or controls_plan['inputs'] != {recording_editor: media_performance['outputs'][recording_editor]}
            or controls_plan['outputs'].keys() != controls_plan['inputs'].keys()
            or controls_labels.keys() != {'NagramiX.Recording.RestoreSound'}
            or any(set(values) != language_codes or not all(values.values()) for values in controls_labels.values())):
        raise ValueError('Invalid recording editor controls checkpoint')

    complete_patch = PORT / 'long-screenshot-complete.patch'
    complete_plan = json.loads(complete_patch.with_suffix('.json').read_text())
    complete_inputs = {
        shot_scroll_path: shot_cache['outputs'][shot_scroll_path],
        shot_menu_path: shot_setting['outputs'][shot_menu_path],
        'submodules/TelegramUI/Sources/OpenChatMessage.swift': '5a93412199c84980560c3a375c5c2b8c71b97bb7f47d24c77cd1ba1624f48c68',
    }
    if (hashlib.sha256(complete_patch.read_bytes()).hexdigest() != complete_plan['patch_sha256']
            or complete_plan['upstream_pin'] != plan['target_pin']
            or complete_plan['base_tree'] != controls_plan['native_tree']
            or complete_plan['inputs'] != complete_inputs
            or complete_plan['outputs'].keys() != complete_inputs.keys()):
        raise ValueError('Invalid long screenshot export and viewer checkpoint')

    shared_mask_patch = PORT / 'message-glass-shared-mask.patch'
    shared_mask = json.loads(shared_mask_patch.with_suffix('.json').read_text())
    glass_component = 'submodules/TelegramUI/Components/GlassBackgroundComponent/Sources/'
    shared_inputs = {
        **glass_coverage['outputs'],
        **glass_sequence['outputs'],
        bounds_source: transcription_glass['outputs'][bounds_source],
        send_transition_path: glass_long_send['outputs'][send_transition_path],
        glass_component + 'GlassBackgroundComponent.swift': '49edb7e87410a1eb52e7de7d7333338f88c24103e303374c1d409871ec6847b4',
        glass_component + 'LegacyGlassView.swift': '48949eb87daa1dcbfb1f673d7e8fd4edffb67f4717d20f0489c931ef933e51e6',
    }
    if (hashlib.sha256(shared_mask_patch.read_bytes()).hexdigest() != shared_mask['patch_sha256']
            or shared_mask['upstream_pin'] != plan['target_pin']
            or shared_mask['base_tree'] != complete_plan['native_tree']
            or shared_mask['inputs'] != shared_inputs
            or shared_mask['outputs'].keys() != shared_inputs.keys()
            or shared_mask['outputs'][bounds_source] != transcription_glass['inputs'][bounds_source]
            or shared_mask['outputs'][send_transition_path] != glass_long_send['inputs'][send_transition_path]):
        raise ValueError('Invalid shared message mask checkpoint')

    voice_display_patch = PORT / 'voice-transcript-display.patch'
    voice_display = json.loads(voice_display_patch.with_suffix('.json').read_text())
    caption_node = chat_components + 'ChatMessageTextBubbleContentNode/Sources/ChatMessageTextBubbleContentNode.swift'
    voice_display_inputs = {
        chat_components + 'ChatMessageItemCommon/Sources/ChatMessageItemCommon.swift': '1e3afdf13ed3058960f9a2338b66a2325a6fc1979a2b32c7a6bf07777c7726f6',
        bubble_item_path: shared_mask['outputs'][bubble_item_path],
        voice_node: motion['outputs'][voice_node],
        caption_node: message_geometry['outputs'][caption_node],
        shot_menu_path: complete_plan['outputs'][shot_menu_path],
    }
    if (hashlib.sha256(voice_display_patch.read_bytes()).hexdigest() != voice_display['patch_sha256']
            or voice_display['upstream_pin'] != plan['target_pin']
            or voice_display['base_tree'] != shared_mask['native_tree']
            or voice_display['inputs'] != voice_display_inputs
            or voice_display['outputs'].keys() != voice_display_inputs.keys()):
        raise ValueError('Invalid voice transcript display checkpoint')

    glass_preview_patch = PORT / 'long-screenshot-glass-preview.patch'
    glass_preview = json.loads(glass_preview_patch.with_suffix('.json').read_text())
    glass_preview_inputs = {
        shot_file: complete_plan['outputs'][shot_file],
        selection_path: rec_edit['outputs'][selection_path],
    }
    if (hashlib.sha256(glass_preview_patch.read_bytes()).hexdigest() != glass_preview['patch_sha256']
            or glass_preview['upstream_pin'] != plan['target_pin']
            or glass_preview['base_tree'] != voice_display['native_tree']
            or glass_preview['inputs'] != glass_preview_inputs
            or glass_preview['outputs'].keys() != glass_preview_inputs.keys()):
        raise ValueError('Invalid long screenshot glass preview checkpoint')

    source_trees = json.loads((PORT / 'source-tree-checkpoints.json').read_text())

    def git(*args, env=None, data=None):
        return subprocess.run(['git', '-C', str(source), *args], input=data, env=env,
                              stdout=subprocess.PIPE, check=True).stdout

    def catalog_entries(labels, language):
        return ''.join(
            f'{json.dumps(key, ensure_ascii=False)} = {json.dumps(translations[language], ensure_ascii=False)};\n'
            for key, translations in labels.items()
        ).encode()

    def append_catalog_labels(stage, labels, env, replaced_tail=None):
        entries = bytearray()
        for language in sorted(language_codes):
            name = f'submodules/NagramiXCore/Resources/{language}.lproj/Localizable.strings'
            data = git('show', ':' + name, env=env)
            if replaced_tail is not None:
                previous = catalog_entries(replaced_tail, language)
                if not data.endswith(previous):
                    raise ValueError(f'Unexpected {stage.stem} previous catalog: {name}')
                data = data.removesuffix(previous)
            if any(key.encode() in data for key in labels) or not data.endswith(b'\n'):
                raise ValueError(f'Unexpected {stage.stem} catalog: {name}')
            blob = git('hash-object', '-w', '--stdin', data=data + catalog_entries(labels, language), env=env).decode().strip()
            entries.extend(f'100644 {blob}\t{name}\0'.encode())
        git('update-index', '-z', '--index-info', data=entries, env=env)

    def verify_source_tree(stage, checkpoint, env):
        expected = source_trees[checkpoint['native_tree']]
        actual = git('write-tree', env=env).decode().strip()
        if actual != expected:
            raise ValueError(f'{stage.stem} source tree mismatch: expected {expected}, got {actual}')

    pin = plan['target_pin']
    if git('rev-parse', 'HEAD').decode().strip() != pin or Path(git('rev-parse', '--show-toplevel').decode().strip()) != source:
        raise ValueError('Expected the root of the pinned Telegram iOS 13.5 checkout')

    # Compose the candidate in a private index. The final git apply checks every
    # destination and installs the entire patch in the real checkout in one operation.
    with tempfile.TemporaryDirectory(prefix='nagramix-13-5-') as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / 'index'))
        git('read-tree', pin, env=env)
        git('apply', '--cached', '--whitespace=nowarn', *(str(PORT / p) for p in PATCHES), env=env)
        occupied = set(git('ls-files', '-z', env=env).decode().split('\0'))
        entries = bytearray()
        for name, item in templates.items():
            dest = Path(name)
            template = (OVERLAY.parent / item['template']).resolve(strict=True)
            if dest.is_absolute() or '..' in dest.parts or '.git' in dest.parts or name in occupied:
                raise ValueError(f'Invalid template destination {name}')
            if not template.is_relative_to(OVERLAY) or not template.is_file():
                raise ValueError(f'Invalid template for {name}')
            blob = git('hash-object', '-w', '--no-filters', str(template)).decode().strip()
            if blob != item['blob']:
                raise ValueError(f'Template contents changed for {name}')
            if item.get('catalog'):
                data = settings_catalog(template.read_bytes(), dest.parent.stem, catalog_labels)
                blob = git('hash-object', '-w', '--stdin', data=data).decode().strip()
            entries.extend(f'100644 {blob}\t{name}\0'.encode())
        git('update-index', '-z', '--index-info', data=entries, env=env)
        git('apply', '--cached', '--whitespace=nowarn', str(PORT / 'ordinary-read-mode.patch'),
            str(PORT / 'original-video-send.patch'), str(PORT / 'story-download.patch'),
            str(PORT / 'free-content-restoration.patch'), str(PORT / 'sdk-story-privacy-imports.patch'), env=env)
        occupied = set(git('ls-files', '-z', env=env).decode().split('\0'))
        for name, expected in message_plan['inputs'].items():
            dest = Path(name)
            if dest.is_absolute() or '..' in dest.parts or '.git' in dest.parts or dest.as_posix() != name:
                raise ValueError(f'Invalid message restoration path {name}')
            if expected is None:
                if name in occupied:
                    raise ValueError(f'Message helper already exists: {name}')
            elif hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Message restoration input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(message_patch), env=env)
        for name, expected in message_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Message restoration output changed: {name}')
        for name, expected in consume_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Temporary consume input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(consume_patch), env=env)
        for name, expected in consume_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Temporary consume output changed: {name}')
        for name, expected in chat_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Chat message input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(chat_patch), env=env)
        for name, expected in chat_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Chat message output changed: {name}')
        for name, expected in selection_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Text selection input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(selection_patch), env=env)
        for name, expected in selection_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Text selection output changed: {name}')
        for name, expected in clipboard_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Post clipboard input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(clipboard_patch), env=env)
        for name, expected in clipboard_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Post clipboard output changed: {name}')
        for name, expected in interaction_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Interaction argument input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(interaction_patch), env=env)
        for name, expected in interaction_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Interaction argument output changed: {name}')
        for name, expected in parity_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Message and media patch input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(parity_patch), env=env)
        for name, expected in parity_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Message and media patch output changed: {name}')
        for name, expected in startup_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Startup localization input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(startup_patch), env=env)
        for name, expected in startup_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Startup localization output changed: {name}')
        for name, expected in bot_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'V2 bot deletion input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(bot_patch), env=env)
        for name, expected in bot_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'V2 bot deletion output changed: {name}')
        for name, expected in avatar_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'V2 avatar preview input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(avatar_patch), env=env)
        for name, expected in avatar_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'V2 avatar preview output changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(avatar_editing_patch), env=env)
        if hashlib.sha256(git('show', ':' + avatar_item, env=env)).hexdigest() != avatar_editing_plan['outputs'][avatar_item]:
            raise ValueError(f'V2 avatar row editing output changed: {avatar_item}')
        for name, expected in deleted_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Deleted media interaction input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(deleted_patch), env=env)
        for name, expected in deleted_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Deleted media interaction output changed: {name}')
        for name, expected in voice_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Voice Files export input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(voice_patch), env=env)
        for name, expected in voice_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Voice Files export output changed: {name}')
        for name, expected in proxy_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'V2 proxy button input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(proxy_patch), env=env)
        for name, expected in proxy_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'V2 proxy button output changed: {name}')
        for name, expected in activation_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Proxy activation icon input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(activation_patch), env=env)
        for name, expected in activation_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Proxy activation icon output changed: {name}')
        for name, expected in interface_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'V2 interface settings input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(interface_patch), env=env)
        for name, expected in interface_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'V2 interface settings output changed: {name}')
        for name, expected in features_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Features runtime input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(features_patch), env=env)
        for name, expected in features_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Features runtime output changed: {name}')
        for name, expected in session_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'iOS session platform input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(session_patch), env=env)
        for name, expected in session_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'iOS session platform output changed: {name}')
        for name, expected in other_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Other runtime input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(other_patch), env=env)
        for name, expected in other_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Other runtime output changed: {name}')
        for name, expected in crash_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Postbox single value input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(crash_patch), env=env)
        for name, expected in crash_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Postbox single value output changed: {name}')
        for name, expected in speech_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Voice transcription input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(speech_patch), env=env)
        for name, expected in speech_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Voice transcription output changed: {name}')
        for name, expected in replacement_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Attachment replacement input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(replacement_patch), env=env)
        for name, expected in replacement_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Attachment replacement output changed: {name}')
        for name, expected in tab_order_plan["inputs"].items():
            if expected is None:
                if git("ls-files", "--", name, env=env):
                    raise ValueError(f"Tab order settings path already exists: {name}")
            elif hashlib.sha256(git("show", ":" + name, env=env)).hexdigest() != expected:
                raise ValueError(f"Tab order settings input changed: {name}")
        git("apply", "--cached", "--whitespace=nowarn", str(tab_order_patch), env=env)
        for name, expected in tab_order_plan["outputs"].items():
            if hashlib.sha256(git("show", ":" + name, env=env)).hexdigest() != expected:
                raise ValueError(f"Tab order settings output changed: {name}")
        git("apply", "--cached", "--whitespace=nowarn", str(tab_news_patch), env=env)
        if hashlib.sha256(git("show", ":" + tab_news_screen, env=env)).hexdigest() != tab_news_plan["outputs"][tab_news_screen]:
            raise ValueError(f"Tab order news configuration output changed: {tab_news_screen}")
        git('apply', '--cached', '--whitespace=nowarn', str(edit_controller_patch), env=env)
        if hashlib.sha256(git('show', ':' + accessory_panel, env=env)).hexdigest() != edit_controller_plan['outputs'][accessory_panel]:
            raise ValueError(f'Attachment replacement controller API output changed: {accessory_panel}')
        for name, expected in retained_audio_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Retained audio input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(retained_audio_patch), env=env)
        for name, expected in retained_audio_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Retained audio output changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(closed_channel_patch), env=env)
        if hashlib.sha256(git('show', ':' + context_menu, env=env)).hexdigest() != closed_channel_plan['outputs'][context_menu]:
            raise ValueError(f'Closed channel repost output changed: {context_menu}')
        for name, expected in settings_v2_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Settings V2 input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(settings_v2_patch), env=env)
        for name, expected in settings_v2_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Settings V2 output changed: {name}')
        for name, expected in round_transcription_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Round video transcription input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(round_transcription_patch), env=env)
        for name, expected in round_transcription_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Round video transcription output changed: {name}')
        for name, expected in round_result_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Round video transcription result input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(round_result_patch), env=env)
        for name, expected in round_result_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Round video transcription result output changed: {name}')
        for name, expected in pip_completion_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Background PiP completion input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(pip_completion_patch), env=env)
        for name, expected in pip_completion_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Background PiP completion output changed: {name}')
        if hashlib.sha256(git('show', ':' + chunk_player, env=env)).hexdigest() != audio_resume_plan['inputs'][chunk_player]:
            raise ValueError(f'Background video audio resume input changed: {chunk_player}')
        git('apply', '--cached', '--whitespace=nowarn', str(audio_resume_patch), env=env)
        if hashlib.sha256(git('show', ':' + chunk_player, env=env)).hexdigest() != audio_resume_plan['outputs'][chunk_player]:
            raise ValueError(f'Background video audio resume output changed: {chunk_player}')
        for name, expected in profile_birthday_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Profile birthday format input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(profile_birthday_patch), env=env)
        for name, expected in profile_birthday_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Profile birthday format output changed: {name}')
        for name, expected in article_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Article media delivery input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(article_patch), env=env)
        for name, expected in article_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                raise ValueError(f'Article media delivery output changed: {name}')
        for stage, checkpoint, labels in (
            (profile_effect_patch, profile_effect_plan, profile_effect_labels),
            (chat_wallpaper_patch, chat_wallpaper_plan, chat_wallpaper_labels),
        ):
            for name, expected in checkpoint['inputs'].items():
                if expected is None:
                    if git('ls-files', '--', name, env=env):
                        raise ValueError(f'{stage.stem} path already exists: {name}')
                elif hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                    raise ValueError(f'{stage.stem} input changed: {name}')
            git('apply', '--cached', '--whitespace=nowarn', str(stage), env=env)
            for name, expected in checkpoint['outputs'].items():
                if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != expected:
                    raise ValueError(f'{stage.stem} output changed: {name}')
            append_catalog_labels(stage, labels, env)
        if hashlib.sha256(git('show', ':' + tab_news_screen, env=env)).hexdigest() != tab_preview_plan['inputs'][tab_news_screen]:
            raise ValueError('Tab order chat preview input changed')
        git('apply', '--cached', '--whitespace=nowarn', str(tab_preview_patch), env=env)
        if hashlib.sha256(git('show', ':' + tab_news_screen, env=env)).hexdigest() != tab_preview_plan['outputs'][tab_news_screen]:
            raise ValueError('Tab order chat preview output changed')
        if hashlib.sha256(git('show', ':' + picker_menu, env=env)).hexdigest() != picker_draft_plan['inputs'][picker_menu]:
            raise ValueError('Picker caption draft input changed')
        git('apply', '--cached', '--whitespace=nowarn', str(picker_draft_patch), env=env)
        if hashlib.sha256(git('show', ':' + picker_menu, env=env)).hexdigest() != picker_draft_plan['outputs'][picker_menu]:
            raise ValueError('Picker caption draft output changed')
        for name, digest in wallpaper_presentation_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Chat wallpaper presentation input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(wallpaper_presentation_patch), env=env)
        for name, digest in wallpaper_presentation_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Chat wallpaper presentation output changed: {name}')
        for name, digest in gradient_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Chat wallpaper gradient input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(gradient_patch), env=env)
        for name, digest in gradient_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Chat wallpaper gradient output changed: {name}')
        append_catalog_labels(gradient_patch, gradient_labels, env)
        for name, digest in video_wallpaper_plan['inputs'].items():
            if digest is None:
                if git('ls-files', '--', name, env=env):
                    raise ValueError(f'Native video wallpaper path already exists: {name}')
            elif hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Native video wallpaper input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(video_wallpaper_patch), env=env)
        for name, digest in video_wallpaper_plan['outputs'].items():
            if digest is None:
                if git('ls-files', '--', name, env=env):
                    raise ValueError(f'Retired wallpaper path is still present: {name}')
            elif hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Native video wallpaper output changed: {name}')
        append_catalog_labels(video_wallpaper_patch, video_wallpaper_labels, env)
        for name, digest in drafts_plan['inputs'].items():
            if digest is None:
                if git('ls-files', '--', name, env=env):
                    raise ValueError(f'Message drafts path already exists: {name}')
            elif hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Message drafts input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(drafts_patch), env=env)
        for name, digest in drafts_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Message drafts output changed: {name}')
        append_catalog_labels(drafts_patch, drafts_labels, env)
        verify_source_tree(drafts_patch, drafts_plan, env)
        for name, digest in storage_plan['inputs'].items():
            if digest is None:
                if git('ls-files', '--', name, env=env):
                    raise ValueError(f'Storage management path already exists: {name}')
            elif hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Storage management input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(storage_patch), env=env)
        for name, digest in storage_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Storage management output changed: {name}')
        append_catalog_labels(storage_patch, storage_labels, env)
        verify_source_tree(storage_patch, storage_plan, env)
        for stage, checkpoint in (
            (drafts_engine_patch, drafts_engine_plan),
            (drafts_range_patch, drafts_range_plan),
            (media_time_patch, media_time_plan),
            (storage_size_patch, storage_size_plan),
            (wallpaper_sdk_patch, wallpaper_sdk_plan),
            (crash_name_patch, crash_name_plan),
            (tab_preview_layout_patch, tab_preview_layout_plan),
            (app_icon_patch, app_icon_plan),
            (blocked_previews_patch, blocked_previews_plan),
        ):
            for name, digest in checkpoint['inputs'].items():
                if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                    raise ValueError(f'{stage.stem} input changed: {name}')
            git('apply', '--cached', '--whitespace=nowarn', str(stage), env=env)
            for name, digest in checkpoint['outputs'].items():
                if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                    raise ValueError(f'{stage.stem} output changed: {name}')
            if stage == app_icon_patch:
                append_catalog_labels(stage, app_icon_labels, env)
            verify_source_tree(stage, checkpoint, env)
        for name, digest in transfer_checkpoint['inputs'].items():
            if digest is None:
                if git('ls-files', '--', name, env=env):
                    raise ValueError(f'Settings transfer path already exists: {name}')
            elif hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(transfer_patch), env=env)
        for name, digest in transfer_checkpoint['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer output changed: {name}')
        append_catalog_labels(transfer_patch, transfer_labels, env)
        verify_source_tree(transfer_patch, transfer_checkpoint, env)
        for name, digest in transfer_recovery_plan['inputs'].items():
            if digest is None:
                if git('ls-files', '--', name, env=env):
                    raise ValueError(f'Settings transfer recovery path already exists: {name}')
            elif hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer recovery input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(transfer_recovery_patch), env=env)
        for name, digest in transfer_recovery_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer recovery output changed: {name}')
        verify_source_tree(transfer_recovery_patch, transfer_recovery_plan, env)
        for name, digest in album_plan['inputs'].items():
            if digest is None:
                if git('ls-files', '--', name, env=env):
                    raise ValueError(f'Album editor path already exists: {name}')
            elif hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Album editor input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(album_patch), env=env)
        for name, digest in album_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Album editor output changed: {name}')
        append_catalog_labels(album_patch, album_labels, env)
        verify_source_tree(album_patch, album_plan, env)
        for name, digest in transfer_album_fixes['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer and album fixes input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(transfer_album_fixes_patch), env=env)
        for name, digest in transfer_album_fixes['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer and album fixes output changed: {name}')
        verify_source_tree(transfer_album_fixes_patch, transfer_album_fixes, env)
        for name, digest in transfer_album_sdk['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer and album SDK input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(transfer_album_sdk_patch), env=env)
        for name, digest in transfer_album_sdk['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer and album SDK output changed: {name}')
        verify_source_tree(transfer_album_sdk_patch, transfer_album_sdk, env)
        for name, digest in transfer_ui_sdk['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer UI SDK input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(transfer_ui_sdk_patch), env=env)
        for name, digest in transfer_ui_sdk['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer UI SDK output changed: {name}')
        verify_source_tree(transfer_ui_sdk_patch, transfer_ui_sdk, env)
        if hashlib.sha256(git('show', ':' + album_editor_path, env=env)).hexdigest() != album_ui_sdk['inputs'][album_editor_path]:
            raise ValueError(f'Published album UI SDK input changed: {album_editor_path}')
        git('apply', '--cached', '--whitespace=nowarn', str(album_ui_sdk_patch), env=env)
        if hashlib.sha256(git('show', ':' + album_editor_path, env=env)).hexdigest() != album_ui_sdk['outputs'][album_editor_path]:
            raise ValueError(f'Published album UI SDK output changed: {album_editor_path}')
        verify_source_tree(album_ui_sdk_patch, album_ui_sdk, env)
        for name, digest in transfer_presentation['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer presentation input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(transfer_presentation_patch), env=env)
        for name, digest in transfer_presentation['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer presentation output changed: {name}')
        append_catalog_labels(transfer_presentation_patch, transfer_presentation_labels, env)
        verify_source_tree(transfer_presentation_patch, transfer_presentation, env)
        for name, digest in inline_album['inputs'].items():
            if digest is None:
                if git('ls-files', '--', name, env=env):
                    raise ValueError(f'Inline album preview path already exists: {name}')
            elif hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Inline album preview input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(inline_album_patch), env=env)
        for name, digest in inline_album['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Inline album preview output changed: {name}')
        append_catalog_labels(inline_album_patch, inline_album_labels, env)
        verify_source_tree(inline_album_patch, inline_album, env)
        for name, digest in published_album['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Published album preview input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(published_album_patch), env=env)
        for name, digest in published_album['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Published album preview output changed: {name}')
        append_catalog_labels(published_album_patch, published_album_labels, env)
        verify_source_tree(published_album_patch, published_album, env)
        for name, digest in published_batch['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Published album batch input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(published_batch_patch), env=env)
        for name, digest in published_batch['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Published album batch output changed: {name}')
        append_catalog_labels(published_batch_patch, published_batch_labels, env)
        verify_source_tree(published_batch_patch, published_batch, env)
        for name, digest in transfer_export['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer export input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(transfer_export_patch), env=env)
        for name, digest in transfer_export['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer export output changed: {name}')
        verify_source_tree(transfer_export_patch, transfer_export, env)
        for name, digest in transfer_layout['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer layout input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(transfer_layout_patch), env=env)
        for name, digest in transfer_layout['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer layout output changed: {name}')
        append_catalog_labels(transfer_layout_patch, transfer_layout_labels, env)
        verify_source_tree(transfer_layout_patch, transfer_layout, env)
        if hashlib.sha256(git('show', ':' + motion_bake_path, env=env)).hexdigest() != motion_bake['inputs'][motion_bake_path]:
            raise ValueError('MotionBake CPU clock input changed')
        git('apply', '--cached', '--whitespace=nowarn', str(motion_bake_patch), env=env)
        if hashlib.sha256(git('show', ':' + motion_bake_path, env=env)).hexdigest() != motion_bake['outputs'][motion_bake_path]:
            raise ValueError('MotionBake CPU clock output changed')
        verify_source_tree(motion_bake_patch, motion_bake, env)
        tracked = set(git('ls-files', '-z', env=env).decode().split('\0'))
        for name, digest in hidden_chats['inputs'].items():
            current = hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() if name in tracked else None
            if current != digest:
                raise ValueError(f'Hidden chats input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(hidden_chats_patch), env=env)
        for name, digest in hidden_chats['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Hidden chats output changed: {name}')
        append_catalog_labels(hidden_chats_patch, hidden_chats_labels, env)
        verify_source_tree(hidden_chats_patch, hidden_chats, env)
        for name, digest in hidden_search['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Hidden chat search input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(hidden_search_patch), env=env)
        for name, digest in hidden_search['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Hidden chat search output changed: {name}')
        verify_source_tree(hidden_search_patch, hidden_search, env)
        for name, digest in preview_actions['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Preview message actions input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(preview_actions_patch), env=env)
        for name, digest in preview_actions['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Preview message actions output changed: {name}')
        verify_source_tree(preview_actions_patch, preview_actions, env)
        for name, digest in hidden_form['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Hidden chat form input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(hidden_form_patch), env=env)
        for name, digest in hidden_form['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Hidden chat form output changed: {name}')
        append_catalog_labels(hidden_form_patch, hidden_form_labels, env)
        verify_source_tree(hidden_form_patch, hidden_form, env)
        if hashlib.sha256(git('show', ':' + hidden_restore_icon_path, env=env)).hexdigest() != hidden_restore_icon['inputs'][hidden_restore_icon_path]:
            raise ValueError('Hidden chat restore icon input changed')
        git('apply', '--cached', '--whitespace=nowarn', str(hidden_restore_icon_patch), env=env)
        if hashlib.sha256(git('show', ':' + hidden_restore_icon_path, env=env)).hexdigest() != hidden_restore_icon['outputs'][hidden_restore_icon_path]:
            raise ValueError('Hidden chat restore icon output changed')
        verify_source_tree(hidden_restore_icon_patch, hidden_restore_icon, env)
        for name, digest in hidden_avatar['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Hidden chat avatar input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(hidden_avatar_patch), env=env)
        for name, digest in hidden_avatar['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Hidden chat avatar output changed: {name}')
        verify_source_tree(hidden_avatar_patch, hidden_avatar, env)
        for name, digest in hidden_search_submit['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Hidden chat search submission input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(hidden_search_submit_patch), env=env)
        for name, digest in hidden_search_submit['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Hidden chat search submission output changed: {name}')
        append_catalog_labels(hidden_search_submit_patch, hidden_search_submit_labels, env)
        verify_source_tree(hidden_search_submit_patch, hidden_search_submit, env)
        for name, digest in transfer_ringtone_refresh['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer ringtone refresh input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(transfer_ringtone_refresh_patch), env=env)
        for name, digest in transfer_ringtone_refresh['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer ringtone refresh output changed: {name}')
        verify_source_tree(transfer_ringtone_refresh_patch, transfer_ringtone_refresh, env)
        if hashlib.sha256(git('show', ':' + hidden_search_capture_path, env=env)).hexdigest() != hidden_search_capture['inputs'][hidden_search_capture_path]:
            raise ValueError('Hidden chat search capture input changed')
        git('apply', '--cached', '--whitespace=nowarn', str(hidden_search_capture_patch), env=env)
        if hashlib.sha256(git('show', ':' + hidden_search_capture_path, env=env)).hexdigest() != hidden_search_capture['outputs'][hidden_search_capture_path]:
            raise ValueError('Hidden chat search capture output changed')
        verify_source_tree(hidden_search_capture_patch, hidden_search_capture, env)
        if hashlib.sha256(git('show', ':' + hidden_code_visibility_path, env=env)).hexdigest() != hidden_code_visibility['inputs'][hidden_code_visibility_path]:
            raise ValueError('Hidden chat code visibility input changed')
        git('apply', '--cached', '--whitespace=nowarn', str(hidden_code_visibility_patch), env=env)
        if hashlib.sha256(git('show', ':' + hidden_code_visibility_path, env=env)).hexdigest() != hidden_code_visibility['outputs'][hidden_code_visibility_path]:
            raise ValueError('Hidden chat code visibility output changed')
        verify_source_tree(hidden_code_visibility_patch, hidden_code_visibility, env)
        if hashlib.sha256(git('show', ':' + rich_edit_path, env=env)).hexdigest() != rich_edit['inputs'][rich_edit_path]:
            raise ValueError('Rich edit acknowledgment input changed')
        git('apply', '--cached', '--whitespace=nowarn', str(rich_edit_patch), env=env)
        if hashlib.sha256(git('show', ':' + rich_edit_path, env=env)).hexdigest() != rich_edit['outputs'][rich_edit_path]:
            raise ValueError('Rich edit acknowledgment output changed')
        verify_source_tree(rich_edit_patch, rich_edit, env)
        for name, digest in square_avatars['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Square chat avatars input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(square_avatars_patch), env=env)
        for name, digest in square_avatars['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Square chat avatars output changed: {name}')
        append_catalog_labels(square_avatars_patch, square_avatars_labels, env)
        verify_source_tree(square_avatars_patch, square_avatars, env)
        for name, digest in message_translucency['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Message translucency input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(message_translucency_patch), env=env)
        for name, digest in message_translucency['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Message translucency output changed: {name}')
        append_catalog_labels(message_translucency_patch, message_translucency_labels, env)
        verify_source_tree(message_translucency_patch, message_translucency, env)
        for name, digest in glass_messages['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Glass messages input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(glass_messages_patch), env=env)
        for name, digest in glass_messages['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Glass messages output changed: {name}')
        append_catalog_labels(glass_messages_patch, glass_messages_labels, env, replaced_tail=message_translucency_labels)
        verify_source_tree(glass_messages_patch, glass_messages, env)
        if git('ls-files', '--', new_photo_metadata_path, env=env):
            raise ValueError(f'Photo metadata helper already exists: {new_photo_metadata_path}')
        for name, digest in photo_metadata['inputs'].items():
            if digest is not None and hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Photo metadata input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(photo_metadata_patch), env=env)
        for name, digest in photo_metadata['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Photo metadata output changed: {name}')
        append_catalog_labels(photo_metadata_patch, photo_metadata_labels, env)
        verify_source_tree(photo_metadata_patch, photo_metadata, env)
        for name, digest in pip_end_recovery['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'PiP end recovery input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(pip_end_recovery_patch), env=env)
        for name, digest in pip_end_recovery['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'PiP end recovery output changed: {name}')
        verify_source_tree(pip_end_recovery_patch, pip_end_recovery, env)
        git('apply', '--cached', '--whitespace=nowarn', str(pip_restore_patch), env=env)
        if hashlib.sha256(git('show', ':' + pip_restore_path, env=env)).hexdigest() != pip_restore['outputs'][pip_restore_path]:
            raise ValueError(f'Completed PiP gallery restore output changed: {pip_restore_path}')
        verify_source_tree(pip_restore_patch, pip_restore, env)
        for name, digest in transfer_icons['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer icons input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(transfer_icons_patch), env=env)
        for name, digest in transfer_icons['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer icons output changed: {name}')
        verify_source_tree(transfer_icons_patch, transfer_icons, env)
        for name, digest in message_materials['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Message background materials input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(message_materials_patch), env=env)
        for name, digest in message_materials['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Message background materials output changed: {name}')
        verify_source_tree(message_materials_patch, message_materials, env)
        git('apply', '--cached', '--whitespace=nowarn', str(message_glass_patch), env=env)
        if hashlib.sha256(git('show', ':' + message_glass_path, env=env)).hexdigest() != message_glass['outputs'][message_glass_path]:
            raise ValueError(f'Message glass output changed: {message_glass_path}')
        verify_source_tree(message_glass_patch, message_glass, env)
        for name, digest in wallpaper_grid['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Wallpaper grid input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(wallpaper_grid_patch), env=env)
        for name, digest in wallpaper_grid['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Wallpaper grid output changed: {name}')
        verify_source_tree(wallpaper_grid_patch, wallpaper_grid, env)
        for name, digest in message_geometry['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Message bubble geometry input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(message_geometry_patch), env=env)
        for name, digest in message_geometry['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Message bubble geometry output changed: {name}')
        verify_source_tree(message_geometry_patch, message_geometry, env)
        if hashlib.sha256(git('show', ':' + reaction_footer_path, env=env)).hexdigest() != reaction_footer['inputs'][reaction_footer_path]:
            raise ValueError(f'Reaction footer height input changed: {reaction_footer_path}')
        git('apply', '--cached', '--whitespace=nowarn', str(reaction_footer_patch), env=env)
        if hashlib.sha256(git('show', ':' + reaction_footer_path, env=env)).hexdigest() != reaction_footer['outputs'][reaction_footer_path]:
            raise ValueError(f'Reaction footer height output changed: {reaction_footer_path}')
        verify_source_tree(reaction_footer_patch, reaction_footer, env)
        if hashlib.sha256(git('show', ':' + transfer_controller, env=env)).hexdigest() != transfer_typography['inputs'][transfer_controller]:
            raise ValueError(f'Settings transfer typography input changed: {transfer_controller}')
        git('apply', '--cached', '--whitespace=nowarn', str(transfer_typography_patch), env=env)
        if hashlib.sha256(git('show', ':' + transfer_controller, env=env)).hexdigest() != transfer_typography['outputs'][transfer_controller]:
            raise ValueError(f'Settings transfer typography output changed: {transfer_controller}')
        append_catalog_labels(transfer_typography_patch, transfer_typography_labels, env)
        verify_source_tree(transfer_typography_patch, transfer_typography, env)
        for name, digest in transfer_preview['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings import preview input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(transfer_preview_patch), env=env)
        for name, digest in transfer_preview['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings import preview output changed: {name}')
        append_catalog_labels(transfer_preview_patch, transfer_preview_labels, env)
        verify_source_tree(transfer_preview_patch, transfer_preview, env)
        for name, digest in transfer_wallpaper['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings import wallpaper comparison input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(transfer_wallpaper_patch), env=env)
        for name, digest in transfer_wallpaper['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings import wallpaper comparison output changed: {name}')
        verify_source_tree(transfer_wallpaper_patch, transfer_wallpaper, env)
        if hashlib.sha256(git('show', ':' + web_proxy_delegate_path, env=env)).hexdigest() != web_proxy_delegate['inputs'][web_proxy_delegate_path]:
            raise ValueError(f'WebProxy delegate lifecycle input changed: {web_proxy_delegate_path}')
        git('apply', '--cached', '--whitespace=nowarn', str(web_proxy_delegate_patch), env=env)
        if hashlib.sha256(git('show', ':' + web_proxy_delegate_path, env=env)).hexdigest() != web_proxy_delegate['outputs'][web_proxy_delegate_path]:
            raise ValueError(f'WebProxy delegate lifecycle output changed: {web_proxy_delegate_path}')
        verify_source_tree(web_proxy_delegate_patch, web_proxy_delegate, env)
        for name, digest in transfer_inline['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Inline import comparison input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(transfer_inline_patch), env=env)
        for name, digest in transfer_inline['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Inline import comparison output changed: {name}')
        verify_source_tree(transfer_inline_patch, transfer_inline, env)
        if hashlib.sha256(git('show', ':' + message_glass_path, env=env)).hexdigest() != glass_rim['inputs'][message_glass_path]:
            raise ValueError(f'Message glass rim input changed: {message_glass_path}')
        git('apply', '--cached', '--whitespace=nowarn', str(glass_rim_patch), env=env)
        if hashlib.sha256(git('show', ':' + message_glass_path, env=env)).hexdigest() != glass_rim['outputs'][message_glass_path]:
            raise ValueError(f'Message glass rim output changed: {message_glass_path}')
        verify_source_tree(glass_rim_patch, glass_rim, env)
        for name, digest in panel_glass['inputs'].items():
            if digest is None:
                if git('ls-files', '--', name, env=env):
                    raise ValueError(f'Message panel test already exists: {name}')
            elif hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Message panel glass input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(panel_glass_patch), env=env)
        for name, digest in panel_glass['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Message panel glass output changed: {name}')
        verify_source_tree(panel_glass_patch, panel_glass, env)
        for name, digest in appearance['inputs'].items():
            if digest is None:
                if git('ls-files', '--', name, env=env):
                    raise ValueError(f'Appearance reset helper already exists: {name}')
            elif hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Appearance reset input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(appearance_patch), env=env)
        for name, digest in appearance['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Appearance reset output changed: {name}')
        append_catalog_labels(appearance_patch, appearance_labels, env)
        verify_source_tree(appearance_patch, appearance, env)
        for name, digest in review['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer review input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(review_patch), env=env)
        for name, digest in review['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer review output changed: {name}')
        append_catalog_labels(review_patch, review_labels, env)
        verify_source_tree(review_patch, review, env)
        for name, digest in undo['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings import undo input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(undo_patch), env=env)
        for name, digest in undo['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings import undo output changed: {name}')
        append_catalog_labels(undo_patch, undo_labels, env)
        verify_source_tree(undo_patch, undo, env)
        if git('ls-files', '--', shot_file, env=env):
            raise ValueError('Long screenshot source already exists')
        for name in shot_paths - {shot_file}:
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != shot['inputs'][name]:
                raise ValueError(f'Long screenshot input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(shot_patch), env=env)
        for name, digest in shot['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Long screenshot output changed: {name}')
        append_catalog_labels(shot_patch, shot_labels, env)
        verify_source_tree(shot_patch, shot, env)
        if hashlib.sha256(git('show', ':' + shot_file, env=env)).hexdigest() != continuation['inputs'][shot_file]:
            raise ValueError('Long screenshot continuation input changed')
        git('apply', '--cached', '--whitespace=nowarn', str(continuation_patch), env=env)
        if hashlib.sha256(git('show', ':' + shot_file, env=env)).hexdigest() != continuation['outputs'][shot_file]:
            raise ValueError('Long screenshot continuation output changed')
        verify_source_tree(continuation_patch, continuation, env)
        if hashlib.sha256(git('show', ':' + archive_file, env=env)).hexdigest() != archive_refresh['inputs'][archive_file]:
            raise ValueError('Settings archive input changed')
        git('apply', '--cached', '--whitespace=nowarn', str(archive_refresh_patch), env=env)
        if hashlib.sha256(git('show', ':' + archive_file, env=env)).hexdigest() != archive_refresh['outputs'][archive_file]:
            raise ValueError('Settings archive output changed')
        verify_source_tree(archive_refresh_patch, archive_refresh, env)
        if hashlib.sha256(git('show', ':' + shot_file, env=env)).hexdigest() != indicator['inputs'][shot_file]:
            raise ValueError('Long screenshot indicator input changed')
        git('apply', '--cached', '--whitespace=nowarn', str(indicator_patch), env=env)
        if hashlib.sha256(git('show', ':' + shot_file, env=env)).hexdigest() != indicator['outputs'][shot_file]:
            raise ValueError('Long screenshot indicator output changed')
        verify_source_tree(indicator_patch, indicator, env)
        for name, digest in capture['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Long screenshot capture input changed: {name}')
        git('apply', '--cached', '--whitespace=nowarn', str(capture_patch), env=env)
        for name, digest in capture['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Long screenshot capture output changed: {name}')
        append_catalog_labels(capture_patch, capture_labels, env)
        verify_source_tree(capture_patch, capture, env)
        if hashlib.sha256(git('show', ':' + shot_file, env=env)).hexdigest() != scene_delegate['inputs'][shot_file]:
            raise ValueError('Long screenshot scene delegate input changed')
        git('apply', '--cached', '--whitespace=nowarn', str(scene_delegate_patch), env=env)
        if hashlib.sha256(git('show', ':' + shot_file, env=env)).hexdigest() != scene_delegate['outputs'][shot_file]:
            raise ValueError('Long screenshot scene delegate output changed')
        verify_source_tree(scene_delegate_patch, scene_delegate, env)
        for path, digest in glass_resize['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Glass message resize input changed: {path}')
        git('apply', '--cached', '--whitespace=nowarn', str(glass_resize_patch), env=env)
        for path, digest in glass_resize['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Glass message resize output changed: {path}')
        verify_source_tree(glass_resize_patch, glass_resize, env)
        for path, digest in glass_long_send['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Long glass message send input changed: {path}')
        git('apply', '--cached', '--whitespace=nowarn', str(glass_long_send_patch), env=env)
        for path, digest in glass_long_send['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Long glass message send output changed: {path}')
        verify_source_tree(glass_long_send_patch, glass_long_send, env)
        if hashlib.sha256(git('show', ':' + shot_file, env=env)).hexdigest() != shot_timer['inputs'][shot_file]:
            raise ValueError('Long screenshot Foundation timer input changed')
        git('apply', '--cached', '--whitespace=nowarn', str(shot_timer_patch), env=env)
        if hashlib.sha256(git('show', ':' + shot_file, env=env)).hexdigest() != shot_timer['outputs'][shot_file]:
            raise ValueError('Long screenshot Foundation timer output changed')
        verify_source_tree(shot_timer_patch, shot_timer, env)
        for path, digest in profile_avatar['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Profile avatar visibility input changed: {path}')
        git('apply', '--cached', '--whitespace=nowarn', str(profile_avatar_patch), env=env)
        for path, digest in profile_avatar['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Profile avatar visibility output changed: {path}')
        verify_source_tree(profile_avatar_patch, profile_avatar, env)
        if hashlib.sha256(git('show', ':' + shot_menu_path, env=env)).hexdigest() != shot_icon['inputs'][shot_menu_path]:
            raise ValueError('Screenshot menu icon transparency input changed')
        git('apply', '--cached', '--whitespace=nowarn', str(shot_icon_patch), env=env)
        if hashlib.sha256(git('show', ':' + shot_menu_path, env=env)).hexdigest() != shot_icon['outputs'][shot_menu_path]:
            raise ValueError('Screenshot menu icon transparency output changed')
        verify_source_tree(shot_icon_patch, shot_icon, env)
        if hashlib.sha256(git('show', ':' + transfer_controller_path, env=env)).hexdigest() != transfer_navigation['inputs'][transfer_controller_path]:
            raise ValueError('Settings transfer navigation actions input changed')
        git('apply', '--cached', '--whitespace=nowarn', str(transfer_navigation_patch), env=env)
        if hashlib.sha256(git('show', ':' + transfer_controller_path, env=env)).hexdigest() != transfer_navigation['outputs'][transfer_controller_path]:
            raise ValueError('Settings transfer navigation actions output changed')
        verify_source_tree(transfer_navigation_patch, transfer_navigation, env)
        for path, digest in album_selection['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Album item selection input changed: {path}')
        git('apply', '--cached', '--whitespace=nowarn', str(album_selection_patch), env=env)
        for path, digest in album_selection['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Album item selection output changed: {path}')
        verify_source_tree(album_selection_patch, album_selection, env)
        for path, digest in glass_first_display['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Message glass first display input changed: {path}')
        git('apply', '--cached', '--whitespace=nowarn', str(glass_first_display_patch), env=env)
        for path, digest in glass_first_display['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Message glass first display output changed: {path}')
        verify_source_tree(glass_first_display_patch, glass_first_display, env)
        for path, digest in system_share['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'System share extension input changed: {path}')
        git('apply', '--cached', '--whitespace=nowarn', str(system_share_patch), env=env)
        for path, digest in system_share['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'System share extension output changed: {path}')
        verify_source_tree(system_share_patch, system_share, env)
        for path, digest in share_resigning['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'System Share re-signing input changed: {path}')
        git('apply', '--cached', '--whitespace=nowarn', str(share_resigning_patch), env=env)
        for path, digest in share_resigning['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'System Share re-signing output changed: {path}')
        verify_source_tree(share_resigning_patch, share_resigning, env)
        for path, digest in share_handoff['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'System Share handoff input changed: {path}')
        git('apply', '--cached', '--whitespace=nowarn', str(share_handoff_patch), env=env)
        for path, digest in share_handoff['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'System Share handoff output changed: {path}')
        verify_source_tree(share_handoff_patch, share_handoff, env)
        for path, digest in shot_setting['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Long screenshot menu setting input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(shot_setting_patch), env=env)
        for path, digest in shot_setting['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Long screenshot menu setting output changed: {path}')
        verify_source_tree(shot_setting_patch, shot_setting, env)
        if hashlib.sha256(git('show', ':' + shot_scroll_path, env=env)).hexdigest() != shot_scroll['inputs'][shot_scroll_path]:
            raise ValueError(f'Long screenshot scroll capture input changed: {shot_scroll_path}')
        git('apply', '--cached', '--whitespace=error', str(shot_scroll_patch), env=env)
        if hashlib.sha256(git('show', ':' + shot_scroll_path, env=env)).hexdigest() != shot_scroll['outputs'][shot_scroll_path]:
            raise ValueError(f'Long screenshot scroll capture output changed: {shot_scroll_path}')
        verify_source_tree(shot_scroll_patch, shot_scroll, env)
        if hashlib.sha256(git('show', ':' + shot_scroll_path, env=env)).hexdigest() != shot_png['inputs'][shot_scroll_path]:
            raise ValueError(f'Long screenshot PNG option input changed: {shot_scroll_path}')
        git('apply', '--cached', '--whitespace=error', str(shot_png_patch), env=env)
        if hashlib.sha256(git('show', ':' + shot_scroll_path, env=env)).hexdigest() != shot_png['outputs'][shot_scroll_path]:
            raise ValueError(f'Long screenshot PNG option output changed: {shot_scroll_path}')
        verify_source_tree(shot_png_patch, shot_png, env)
        for path, digest in share_standard_inputs.items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Standard system Share input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(share_standard_patch), env=env)
        for path, digest in share_standard['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Standard system Share output changed: {path}')
        verify_source_tree(share_standard_patch, share_standard, env)
        if hashlib.sha256(git('show', ':' + undo_store_path, env=env)).hexdigest() != undo_postbox['inputs'][undo_store_path]:
            raise ValueError(f'Settings undo Postbox input changed: {undo_store_path}')
        git('apply', '--cached', '--whitespace=error', str(undo_postbox_patch), env=env)
        if hashlib.sha256(git('show', ':' + undo_store_path, env=env)).hexdigest() != undo_postbox['outputs'][undo_store_path]:
            raise ValueError(f'Settings undo Postbox output changed: {undo_store_path}')
        verify_source_tree(undo_postbox_patch, undo_postbox, env)
        if hashlib.sha256(git('show', ':' + tab_news_screen, env=env)).hexdigest() != tab_insets['inputs'][tab_news_screen]:
            raise ValueError(f'Tab order row insets input changed: {tab_news_screen}')
        git('apply', '--cached', '--whitespace=error', str(tab_insets_patch), env=env)
        if hashlib.sha256(git('show', ':' + tab_news_screen, env=env)).hexdigest() != tab_insets['outputs'][tab_news_screen]:
            raise ValueError(f'Tab order row insets output changed: {tab_news_screen}')
        verify_source_tree(tab_insets_patch, tab_insets, env)
        if git('ls-files', '--', cards_helper, env=env):
            raise ValueError(f'Settings cards helper already exists: {cards_helper}')
        for path, digest in cards_inputs.items():
            if digest is not None and hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings cards input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(cards_patch), env=env)
        for path, digest in cards['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings cards output changed: {path}')
        verify_source_tree(cards_patch, cards, env)
        for path, digest in font_inputs.items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Default font input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(font_patch), env=env)
        for path, digest in font_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Default font output changed: {path}')
        verify_source_tree(font_patch, font_plan, env)
        if hashlib.sha256(git('show', ':' + intro_controller, env=env)).hexdigest() != logo_plan['inputs'][intro_controller]:
            raise ValueError('Onboarding transition logo input changed')
        git('apply', '--cached', '--whitespace=error', str(logo_patch), env=env)
        if hashlib.sha256(git('show', ':' + intro_controller, env=env)).hexdigest() != logo_plan['outputs'][intro_controller]:
            raise ValueError('Onboarding transition logo output changed')
        verify_source_tree(logo_patch, logo_plan, env)
        if git('ls-files', '--', home_view, env=env):
            raise ValueError(f'Settings transfer home view already exists: {home_view}')
        if hashlib.sha256(git('show', ':' + transfer_controller, env=env)).hexdigest() != home_inputs[transfer_controller]:
            raise ValueError('Settings transfer home input changed')
        git('apply', '--cached', '--whitespace=error', str(home_patch), env=env)
        for path, digest in home_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings transfer home output changed: {path}')
        append_catalog_labels(home_patch, home_labels, env)
        verify_source_tree(home_patch, home_plan, env)
        for path, digest in recording_plan['inputs'].items():
            if digest is None:
                if git('ls-files', '--', path, env=env):
                    raise ValueError(f'Unexpected recording source: {path}')
            elif hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Screen recording input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(recording_patch), env=env)
        for path, digest in recording_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Screen recording output changed: {path}')
        append_catalog_labels(recording_patch, recording_labels, env)
        verify_source_tree(recording_patch, recording_plan, env)
        for path, digest in recovery_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Recording recovery input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(recovery_patch), env=env)
        for path, digest in recovery_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Recording recovery output changed: {path}')
        append_catalog_labels(recovery_patch, recovery_labels, env)
        verify_source_tree(recovery_patch, recovery_plan, env)
        if hashlib.sha256(git('show', ':' + shot_scroll_path, env=env)).hexdigest() != live_rows['inputs'][shot_scroll_path]:
            raise ValueError(f'Long screenshot live rows input changed: {shot_scroll_path}')
        git('apply', '--cached', '--whitespace=error', str(live_rows_patch), env=env)
        if hashlib.sha256(git('show', ':' + shot_scroll_path, env=env)).hexdigest() != live_rows['outputs'][shot_scroll_path]:
            raise ValueError(f'Long screenshot live rows output changed: {shot_scroll_path}')
        verify_source_tree(live_rows_patch, live_rows, env)
        for path, digest in browser_plan['inputs'].items():
            if digest is None:
                if git('ls-files', '--', path, env=env):
                    raise ValueError(f'Browser path collision: {path}')
            elif hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Browser input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(browser_patch), env=env)
        for path, digest in browser_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Browser output changed: {path}')
        append_catalog_labels(browser_patch, browser_labels, env)
        verify_source_tree(browser_patch, browser_plan, env)
        git('apply', '--cached', '--whitespace=error', str(browser_recovery_patch), env=env)
        for path, digest in browser_recovery['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Browser recovery output changed: {path}')
        verify_source_tree(browser_recovery_patch, browser_recovery, env)
        git('apply', '--cached', '--whitespace=error', str(recording_capture_patch), env=env)
        if hashlib.sha256(git('show', ':' + recording_session, env=env)).hexdigest() != capture_plan['outputs'][recording_session]:
            raise ValueError('Recording recovery capture output changed')
        verify_source_tree(recording_capture_patch, capture_plan, env)
        git('apply', '--cached', '--whitespace=error', str(segment_paths_patch), env=env)
        if hashlib.sha256(git('show', ':' + recording_journal, env=env)).hexdigest() != segment_paths['outputs'][recording_journal]:
            raise ValueError('Recording segment paths output changed')
        verify_source_tree(segment_paths_patch, segment_paths, env)
        git('apply', '--cached', '--whitespace=error', str(update_labels_patch), env=env)
        for path, digest in update_labels['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Browser update labels output changed: {path}')
        verify_source_tree(update_labels_patch, update_labels, env)
        git('apply', '--cached', '--whitespace=error', str(argument_order_patch), env=env)
        for path, digest in argument_order['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Settings argument order output changed: {path}')
        verify_source_tree(argument_order_patch, argument_order, env)
        for path, digest in start_inputs.items():
            if digest is None:
                if git('ls-files', '--', path, env=env):
                    raise ValueError(f'Browser start path collision: {path}')
            elif hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Browser start input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(start_patch), env=env)
        for path, digest in start_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Browser start output changed: {path}')
        append_catalog_labels(start_patch, start_labels, env)
        verify_source_tree(start_patch, start_plan, env)
        for path, digest in browser_icon_inputs.items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Browser settings icon input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(browser_icons_patch), env=env)
        for path, digest in browser_icons['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Browser settings icon output changed: {path}')
        verify_source_tree(browser_icons_patch, browser_icons, env)
        for path, digest in language_card_inputs.items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Translation or transcription card input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(language_cards_patch), env=env)
        for path, digest in language_cards['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Translation or transcription card output changed: {path}')
        verify_source_tree(language_cards_patch, language_cards, env)
        for path, digest in attachment_inputs.items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Attachment recording input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(attachment_recording_patch), env=env)
        for path, digest in attachment_recording['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Attachment recording output changed: {path}')
        append_catalog_labels(attachment_recording_patch, attachment_labels, env)
        verify_source_tree(attachment_recording_patch, attachment_recording, env)
        git('apply', '--cached', '--whitespace=error', str(attachment_order_patch), env=env)
        for path, digest in attachment_order['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Attachment order output changed: {path}')
        verify_source_tree(attachment_order_patch, attachment_order, env)
        if git('ls-files', '--', round_asset, round_view, env=env):
            raise ValueError('Round preview source or movie already present')
        git('apply', '--cached', '--whitespace=error', str(round_patch), env=env)
        blob = git('hash-object', '-w', '--stdin', data=round_movie, env=env).decode().strip()
        git('update-index', '--add', '--cacheinfo', '100644', blob, round_asset, env=env)
        for path, digest in round_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Round preview output changed: {path}')
        verify_source_tree(round_patch, round_plan, env)
        for path, digest in live_glass['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Live message glass layout input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(live_glass_patch), env=env)
        for path, digest in live_glass['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Live message glass layout output changed: {path}')
        verify_source_tree(live_glass_patch, live_glass, env)
        if hashlib.sha256(git('show', ':' + transfer_controller, env=env)).hexdigest() != export_confirmation['inputs'][transfer_controller]:
            raise ValueError('Settings export confirmation input changed')
        git('apply', '--cached', '--whitespace=error', str(export_confirmation_patch), env=env)
        if hashlib.sha256(git('show', ':' + transfer_controller, env=env)).hexdigest() != export_confirmation['outputs'][transfer_controller]:
            raise ValueError('Settings export confirmation output changed')
        verify_source_tree(export_confirmation_patch, export_confirmation, env)
        if (git('ls-files', '--', *(path for path, sha in orbit_inputs.items() if sha is None), env=env)
                or hashlib.sha256(git('show', ':' + intro_controller, env=env)).hexdigest() != orbit_inputs[intro_controller]):
            raise ValueError('Unexpected onboarding animation input')
        git('apply', '--cached', '--whitespace=error', str(orbit_patch), env=env)
        for path, data in orbit_files.items():
            blob = git('hash-object', '-w', '--stdin', data=data, env=env).decode().strip()
            git('update-index', '--add', '--cacheinfo', '100644', blob, path, env=env)
        for path, digest in orbit_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Onboarding animation output changed: {path}')
        verify_source_tree(orbit_patch, orbit_plan, env)
        for path, digest in browser_tab_inputs.items():
            if digest is None:
                if git('ls-files', '--', path, env=env):
                    raise ValueError(f'Browser tab resource already exists: {path}')
            elif hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Unexpected browser tab input: {path}')
        git('apply', '--cached', '--whitespace=error', str(browser_tab_patch), env=env)
        blob = git('hash-object', '-w', '--stdin', data=globe, env=env).decode().strip()
        git('update-index', '--add', '--cacheinfo', '100644', blob, globe_path, env=env)
        for path, digest in browser_tab['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Browser tab output changed: {path}')
        append_catalog_labels(browser_tab_patch, tab_labels, env)
        verify_source_tree(browser_tab_patch, browser_tab, env)
        git('apply', '--cached', '--whitespace=error', str(toolbar_patch), env=env)
        if hashlib.sha256(git('show', ':' + browser_home, env=env)).hexdigest() != toolbar_plan['outputs'][browser_home]:
            raise ValueError('Browser toolbar output changed')
        verify_source_tree(toolbar_patch, toolbar_plan, env)
        for path, digest in protection_inputs.items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Browser protection input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(protection_patch), env=env)
        append_catalog_labels(protection_patch, protection_labels, env)
        for path, digest in protection_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Browser protection output changed: {path}')
        verify_source_tree(protection_patch, protection_plan, env)
        if hashlib.sha256(git('show', ':' + protection_path, env=env)).hexdigest() != browser_source_plan['inputs'][protection_path]:
            raise ValueError('Browser source recovery input changed')
        git('apply', '--cached', '--whitespace=error', str(browser_source_patch), env=env)
        if hashlib.sha256(git('show', ':' + protection_path, env=env)).hexdigest() != browser_source_plan['outputs'][protection_path]:
            raise ValueError('Browser source recovery output changed')
        verify_source_tree(browser_source_patch, browser_source_plan, env)
        if hashlib.sha256(git('show', ':' + round_view, env=env)).hexdigest() != round_capture['inputs'][round_view]:
            raise ValueError('Round preview capture input changed')
        git('apply', '--cached', '--whitespace=error', str(round_capture_patch), env=env)
        if hashlib.sha256(git('show', ':' + round_view, env=env)).hexdigest() != round_capture['outputs'][round_view]:
            raise ValueError('Round preview capture output changed')
        verify_source_tree(round_capture_patch, round_capture, env)
        if hashlib.sha256(git('show', ':' + orbit_view_path, env=env)).hexdigest() != orbit_types['inputs'][orbit_view_path]:
            raise ValueError('Intro 1 scalar types input changed')
        git('apply', '--cached', '--whitespace=error', str(orbit_types_patch), env=env)
        if hashlib.sha256(git('show', ':' + orbit_view_path, env=env)).hexdigest() != orbit_types['outputs'][orbit_view_path]:
            raise ValueError('Intro 1 scalar types output changed')
        verify_source_tree(orbit_types_patch, orbit_types, env)
        for path, digest in glass_surface['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Message glass surface resize input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(glass_surface_patch), env=env)
        for path, digest in glass_surface['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Message glass surface resize output changed: {path}')
        verify_source_tree(glass_surface_patch, glass_surface, env)
        if hashlib.sha256(git('show', ':' + shot_scroll_path, env=env)).hexdigest() != shot_render['inputs'][shot_scroll_path]:
            raise ValueError('Long screenshot rendering input changed')
        git('apply', '--cached', '--whitespace=error', str(shot_render_patch), env=env)
        if hashlib.sha256(git('show', ':' + shot_scroll_path, env=env)).hexdigest() != shot_render['outputs'][shot_scroll_path]:
            raise ValueError('Long screenshot rendering output changed')
        verify_source_tree(shot_render_patch, shot_render, env)
        for path, digest in glass_layout['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Message glass final layout input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(glass_layout_patch), env=env)
        for path, digest in glass_layout['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Message glass final layout output changed: {path}')
        verify_source_tree(glass_layout_patch, glass_layout, env)
        if hashlib.sha256(git('show', ':' + alert_path, env=env)).hexdigest() != alert_plan['inputs'][alert_path]:
            raise ValueError('Native alert word wrap input changed')
        git('apply', '--cached', '--whitespace=error', str(alert_patch), env=env)
        if hashlib.sha256(git('show', ':' + alert_path, env=env)).hexdigest() != alert_plan['outputs'][alert_path]:
            raise ValueError('Native alert word wrap output changed')
        verify_source_tree(alert_patch, alert_plan, env)
        for path, digest in presenters['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Native alert presenter input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(presenters_patch), env=env)
        for path, digest in presenters['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Native alert presenter output changed: {path}')
        verify_source_tree(presenters_patch, presenters, env)
        if hashlib.sha256(git('show', ':' + engine_panel, env=env)).hexdigest() != engine_check['inputs'][engine_panel]:
            raise ValueError('Browser engine checkmark input changed')
        git('apply', '--cached', '--whitespace=error', str(engine_check_patch), env=env)
        if hashlib.sha256(git('show', ':' + engine_panel, env=env)).hexdigest() != engine_check['outputs'][engine_panel]:
            raise ValueError('Browser engine checkmark output changed')
        verify_source_tree(engine_check_patch, engine_check, env)
        if git('ls-files', '--', *sorted(rec_new), env=env) or any(
                hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != rec_edit['inputs'][path]
                for path in rec_paths - rec_new):
            raise ValueError('Recording editor inputs changed')
        git('apply', '--cached', '--whitespace=error', str(rec_edit_patch), env=env)
        if any(hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest
               for path, digest in rec_edit['outputs'].items()):
            raise ValueError('Recording editor outputs changed')
        append_catalog_labels(rec_edit_patch, rec_labels, env)
        verify_source_tree(rec_edit_patch, rec_edit, env)
        for path, digest in compact_inputs.items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Compact browser input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(compact_patch), env=env)
        for path, digest in compact['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Compact browser output changed: {path}')
        append_catalog_labels(compact_patch, compact_labels, env)
        verify_source_tree(compact_patch, compact, env)
        if hashlib.sha256(git('show', pin + ':' + engine_path, env=env)).hexdigest() != resources_plan['inputs'][engine_path]:
            raise ValueError('Unexpected upstream TelegramEngine resources')
        for path, digest in resources_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Recording engine input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(resources_patch), env=env)
        for path, digest in resources_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Recording engine output changed: {path}')
        verify_source_tree(resources_patch, resources_plan, env)
        if hashlib.sha256(git('show', ':' + recording_ui, env=env)).hexdigest() != share_capture['inputs'][recording_ui]:
            raise ValueError('Recording share input changed')
        git('apply', '--cached', '--whitespace=error', str(share_capture_patch), env=env)
        if hashlib.sha256(git('show', ':' + recording_ui, env=env)).hexdigest() != share_capture['outputs'][recording_ui]:
            raise ValueError('Recording share output changed')
        verify_source_tree(share_capture_patch, share_capture, env)
        for path, digest in bookmarks['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Bookmark input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(bookmarks_patch), env=env)
        for path, digest in bookmarks['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Bookmark output changed: {path}')
        append_catalog_labels(bookmarks_patch, bookmarks_labels, env)
        verify_source_tree(bookmarks_patch, bookmarks, env)
        for path, digest in shield_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Browser shield input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(shield_patch), env=env)
        for path, digest in shield_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Browser shield output changed: {path}')
        verify_source_tree(shield_patch, shield_plan, env)
        for path, digest in search_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Browser search field input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(search_patch), env=env)
        for path, digest in search_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Browser search field output changed: {path}')
        verify_source_tree(search_patch, search_plan, env)
        if git('ls-files', '--', sync_path, env=env):
            raise ValueError('Appearance sync already exists in base tree')
        for path, digest in offline_inputs.items():
            if digest is not None and hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Offline appearance reset input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(offline_patch), env=env)
        for path, digest in offline['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Offline appearance reset output changed: {path}')
        verify_source_tree(offline_patch, offline, env)
        if hashlib.sha256(git('show', ':' + alert_path, env=env)).hexdigest() != alert_layout['inputs'][alert_path]:
            raise ValueError('Native alert layout input changed')
        git('apply', '--cached', '--whitespace=error', str(layout_patch), env=env)
        if hashlib.sha256(git('show', ':' + alert_path, env=env)).hexdigest() != alert_layout['outputs'][alert_path]:
            raise ValueError('Native alert layout output changed')
        # Correct only existing translations, preserving the original 71-language checkpoint.
        for language in alert_edits[reset_info]:
            name = f'submodules/NagramiXCore/Resources/{language}.lproj/Localizable.strings'
            data = git('show', ':' + name, env=env)
            before = catalog_entries({reset_info: appearance_labels[reset_info]}, language)
            if data.count(before) != 1:
                raise ValueError(f'Unexpected appearance confirmation: {name}')
            updated = data.replace(before, catalog_entries(alert_edits, language))
            blob = git('hash-object', '-w', '--stdin', data=updated, env=env).decode().strip()
            git('update-index', '--cacheinfo', '100644', blob, name, env=env)
        verify_source_tree(layout_patch, alert_layout, env)
        for name, digest in coverage['inputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Unexpected alert text input: {name}')
        git('apply', '--cached', '--whitespace=error', str(coverage_patch), env=env)
        for name, digest in coverage['outputs'].items():
            if hashlib.sha256(git('show', ':' + name, env=env)).hexdigest() != digest:
                raise ValueError(f'Unexpected alert text output: {name}')
        verify_source_tree(coverage_patch, coverage, env)
        if hashlib.sha256(git('show', ':' + shot_scroll_path, env=env)).hexdigest() != precision['inputs'][shot_scroll_path]:
            raise ValueError('Long screenshot precision input changed')
        git('apply', '--cached', '--whitespace=error', str(precision_patch), env=env)
        append_catalog_labels(precision_patch, precision_labels, env)
        if hashlib.sha256(git('show', ':' + shot_scroll_path, env=env)).hexdigest() != precision['outputs'][shot_scroll_path]:
            raise ValueError('Long screenshot precision output changed')
        verify_source_tree(precision_patch, precision, env)
        for path, digest in tails['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Message glass tail input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(tails_patch), env=env)
        for path, digest in tails['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Message glass tail output changed: {path}')
        verify_source_tree(tails_patch, tails, env)
        if hashlib.sha256(git('show', ':' + shot_scroll_path, env=env)).hexdigest() != send_plan['inputs'][shot_scroll_path]:
            raise ValueError('Long screenshot send input changed')
        git('apply', '--cached', '--whitespace=error', str(send_patch), env=env)
        if hashlib.sha256(git('show', ':' + shot_scroll_path, env=env)).hexdigest() != send_plan['outputs'][shot_scroll_path]:
            raise ValueError('Long screenshot send output changed')
        verify_source_tree(send_patch, send_plan, env)
        for path, digest in transcription_glass['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Message glass transcription input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(transcription_glass_patch), env=env)
        for path, digest in transcription_glass['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Message glass transcription output changed: {path}')
        verify_source_tree(transcription_glass_patch, transcription_glass, env)
        for path, digest in motion['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Transcription motion input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(motion_patch), env=env)
        for path, digest in motion['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Transcription motion output changed: {path}')
        verify_source_tree(motion_patch, motion, env)
        for path, digest in glass_mask['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Message glass mask input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(glass_mask_patch), env=env)
        for path, digest in glass_mask['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Message glass mask output changed: {path}')
        verify_source_tree(glass_mask_patch, glass_mask, env)
        for path, digest in performance['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Launch and chat performance input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(performance_patch), env=env)
        for path, digest in performance['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Launch and chat performance output changed: {path}')
        verify_source_tree(performance_patch, performance, env)
        for path, digest in media_performance['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Media performance input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(media_performance_patch), env=env)
        for path, digest in media_performance['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Media performance output changed: {path}')
        verify_source_tree(media_performance_patch, media_performance, env)
        git('apply', '--cached', '--whitespace=error', str(home_buttons_patch), env=env)
        if hashlib.sha256(git('show', ':' + browser_home, env=env)).hexdigest() != home_buttons['outputs'][browser_home]:
            raise ValueError('Browser home buttons output changed')
        verify_source_tree(home_buttons_patch, home_buttons, env)
        for path, digest in folder_bar['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Chat folder bar input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(folder_bar_patch), env=env)
        for path, digest in folder_bar['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Chat folder bar output changed: {path}')
        verify_source_tree(folder_bar_patch, folder_bar, env)
        for path, digest in unified_shot['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Unified long screenshot input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(unified_shot_patch), env=env)
        for path, digest in unified_shot['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Unified long screenshot output changed: {path}')
        verify_source_tree(unified_shot_patch, unified_shot, env)
        if hashlib.sha256(git('show', ':' + shot_scroll_path, env=env)).hexdigest() != tabs_plan['inputs'][shot_scroll_path]:
            raise ValueError('Long screenshot tabs input changed')
        git('apply', '--cached', '--whitespace=error', str(tabs_patch), env=env)
        append_catalog_labels(tabs_patch, tabs_labels, env)
        if hashlib.sha256(git('show', ':' + shot_scroll_path, env=env)).hexdigest() != tabs_plan['outputs'][shot_scroll_path]:
            raise ValueError('Long screenshot tabs output changed')
        verify_source_tree(tabs_patch, tabs_plan, env)
        if hashlib.sha256(git('show', ':' + protection_path, env=env)).hexdigest() != captures['inputs'][protection_path]:
            raise ValueError('Browser rule queue capture input changed')
        git('apply', '--cached', '--whitespace=error', str(captures_patch), env=env)
        if hashlib.sha256(git('show', ':' + protection_path, env=env)).hexdigest() != captures['outputs'][protection_path]:
            raise ValueError('Browser rule queue capture output changed')
        verify_source_tree(captures_patch, captures, env)
        if hashlib.sha256(git('show', ':' + shot_scroll_path, env=env)).hexdigest() != shot_cache['inputs'][shot_scroll_path]:
            raise ValueError('Long screenshot cache input changed')
        git('apply', '--cached', '--whitespace=error', str(shot_cache_patch), env=env)
        if hashlib.sha256(git('show', ':' + shot_scroll_path, env=env)).hexdigest() != shot_cache['outputs'][shot_scroll_path]:
            raise ValueError('Long screenshot cache output changed')
        verify_source_tree(shot_cache_patch, shot_cache, env)
        for path, digest in glass_coverage['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Message glass coverage input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(glass_coverage_patch), env=env)
        for path, digest in glass_coverage['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Message glass coverage output changed: {path}')
        verify_source_tree(glass_coverage_patch, glass_coverage, env)
        git('apply', '--cached', '--whitespace=error', str(glass_sequence_patch), env=env)
        if hashlib.sha256(git('show', ':' + message_glass_path, env=env)).hexdigest() != glass_sequence['outputs'][message_glass_path]:
            raise ValueError('Message glass sequence output changed')
        verify_source_tree(glass_sequence_patch, glass_sequence, env)
        for path, digest in mic_plan['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Screen recording microphone input changed: {path}')
        git('apply', '--cached', '--whitespace=error', str(mic_patch), env=env)
        for path, digest in mic_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Screen recording microphone output changed: {path}')
        verify_source_tree(mic_patch, mic_plan, env)
        if hashlib.sha256(git('show', ':' + recording_editor, env=env)).hexdigest() != controls_plan['inputs'][recording_editor]:
            raise ValueError('Unexpected recording editor controls input')
        git('apply', '--cached', '--whitespace=error', str(controls_patch), env=env)
        if hashlib.sha256(git('show', ':' + recording_editor, env=env)).hexdigest() != controls_plan['outputs'][recording_editor]:
            raise ValueError('Recording editor controls output changed')
        append_catalog_labels(controls_patch, controls_labels, env)
        verify_source_tree(controls_patch, controls_plan, env)
        for path, digest in complete_inputs.items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Unexpected long screenshot input {path}')
        git('apply', '--cached', '--whitespace=error', str(complete_patch), env=env)
        for path, digest in complete_plan['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Long screenshot output changed {path}')
        verify_source_tree(complete_patch, complete_plan, env)
        for path, digest in shared_inputs.items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Unexpected message mask input {path}')
        git('apply', '--cached', '--whitespace=error', str(shared_mask_patch), env=env)
        for path, digest in shared_mask['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Message mask output changed {path}')
        verify_source_tree(shared_mask_patch, shared_mask, env)
        for path, digest in voice_display_inputs.items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Unexpected voice transcript display input {path}')
        git('apply', '--cached', '--whitespace=error', str(voice_display_patch), env=env)
        for path, digest in voice_display['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Voice transcript display output changed {path}')
        verify_source_tree(voice_display_patch, voice_display, env)
        for path, digest in glass_preview['inputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Unexpected screenshot editor input {path}')
        git('apply', '--cached', '--whitespace=error', str(glass_preview_patch), env=env)
        for path, digest in glass_preview['outputs'].items():
            if hashlib.sha256(git('show', ':' + path, env=env)).hexdigest() != digest:
                raise ValueError(f'Screenshot glass preview output changed {path}')
        verify_source_tree(glass_preview_patch, glass_preview, env)
        # macOS and Linux can encode the generated PNGs differently. Add the
        # icons after checking the source trees. CI still compares the complete
        # native tree, including these assets, before compiling.
        icon_root = Path(tmp) / 'icons'
        generate_app_icons(icon_root, icon_count=12)
        occupied = set(git('ls-files', '-z', env=env).decode().split('\0'))
        entries = bytearray()
        for icon in sorted(icon_root.rglob('*')):
            if icon.is_file():
                name = icon.relative_to(icon_root).as_posix()
                if name in occupied:
                    raise ValueError(f'App icon collides with existing file {name}')
                blob = git('hash-object', '-w', '--no-filters', str(icon)).decode().strip()
                entries.extend(f'100644 {blob}\t{name}\0'.encode())
        git('update-index', '-z', '--index-info', data=entries, env=env)
        patch = git('diff', '--cached', '--binary', '--full-index', '--no-ext-diff', pin, env=env)

    # A fully applied port can be reused. Partial changes or unrelated edits to
    # its files still fail the complete forward/reverse check.
    args = ['git', '-C', str(source), 'apply', '--index', '--whitespace=nowarn']
    if subprocess.run([*args, '--check', '--reverse', '-'], input=patch, capture_output=True).returncode == 0:
        return
    subprocess.run([*args, '-'], input=patch, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--configuration', type=Path)
    args = parser.parse_args()
    configuration = build_configuration() if args.configuration else None
    apply(args.source)
    if args.configuration:
        args.configuration.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=args.configuration.parent,
                                         delete=False) as output:
            temporary = Path(output.name)
            try:
                output.write(json.dumps(configuration, indent=2) + '\n')
                output.close()
                temporary.replace(args.configuration)
            finally:
                temporary.unlink(missing_ok=True)
