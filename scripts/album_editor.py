"""Recover exact pre-album sources for validators of earlier source stages."""
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1] / 'ios/upstream_13_5'


@lru_cache(maxsize=1)
def stages():
    previous = json.loads((PORT / 'settings-transfer-recovery.json').read_text())
    result = []
    for name in ('album-editor', 'settings-transfer-album-fixes', 'settings-transfer-album-sdk-compile',
                 'settings-transfer-ui-sdk-compile', 'published-album-ui-sdk-compile',
                 'settings-transfer-presentation', 'album-inline-preview', 'published-album-preview',
                 'published-album-batch', 'settings-transfer-export', 'settings-transfer-layout',
                 'motion-bake-cpu-clock', 'hidden-chats', 'hidden-chat-search-follow-up',
                 'preview-message-actions', 'hidden-chat-form', 'hidden-chat-restore-icon', 'hidden-chat-avatar',
                 'hidden-chat-search-submit', 'settings-transfer-ringtone-refresh', 'hidden-chat-search-capture',
                 'hidden-chat-code-visibility', 'rich-edit-acknowledgment', 'square-chat-avatars',
                 'message-translucency', 'glass-messages', 'photo-metadata', 'pip-end-recovery',
                 'pip-completed-gallery-restore', 'settings-transfer-icons', 'message-background-materials',
                 'message-glass-refinement', 'wallpaper-grid-deduplication', 'message-bubble-geometry',
                 'message-reaction-footer-height', 'settings-transfer-typography', 'settings-import-preview',
                 'settings-import-wallpaper-match', 'web-proxy-delegate-lifecycle', 'settings-import-inline-comparison',
                 'message-glass-rim', 'message-panel-glass', 'appearance-reset', 'settings-transfer-review', 'settings-import-undo',
                 'long-screenshot', 'long-screenshot-continuation', 'settings-archive-refresh',
                 'long-screenshot-indicator', 'long-screenshot-capture', 'long-screenshot-scene-delegate',
                 'message-glass-resize', 'message-glass-long-send', 'long-screenshot-foundation-timer',
                 'profile-avatar-visibility', 'screenshot-menu-icon-transparency', 'settings-transfer-navigation-actions',
                 'album-item-selection', 'message-glass-first-display', 'system-share-extension',
                 'system-share-resigning', 'system-share-handoff', 'long-screenshot-menu-setting',
                 'long-screenshot-scroll-capture', 'long-screenshot-png-option',
                 'system-share-standard-id', 'settings-undo-postbox', 'tab-order-row-insets', 'settings-cards',
                 'default-font', 'onboarding-transition-logo', 'settings-transfer-home', 'screen-recording', 'recording-recovery',
                 'long-screenshot-live-rows', 'browser', 'browser-recovery', 'recording-recovery-capture',
                 'recording-segment-paths', 'browser-update-labels', 'settings-argument-order', 'browser-start',
                 'browser-settings-icons', 'language-voice-cards', 'attachment-recording', 'attachment-order',
                 'round-inline-preview', 'message-glass-live-layout', 'settings-export-confirmation',
                 'onboarding-neon-orbits', 'browser-tab', 'browser-toolbar', 'browser-protection',
                 'browser-source-recovery', 'round-preview-capture', 'orbit-scalar-types',
                 'message-glass-surface-resize', 'long-screenshot-rendering', 'message-glass-final-layout',
                 'native-alert-word-wrap', 'native-alert-presenters', 'browser-engine-checkmark', 'recording-editor',
                 'browser-compact', 'recording-engine-resources', 'recording-share-capture', 'browser-bookmarks',
                 'browser-protection-icon', 'browser-search-field', 'appearance-offline', 'native-alert-layout',
                 'alert-text-coverage', 'long-screenshot-precision', 'message-glass-tails', 'long-screenshot-send',
                 'message-glass-transcription', 'transcription-motion', 'message-glass-mask',
                 'launch-chat-performance', 'media-performance', 'browser-home-buttons', 'chat-folder-bar',
                 'long-screenshot-unified', 'long-screenshot-tabs', 'apple-swift-captures', 'long-screenshot-cache',
                 'message-glass-coverage', 'message-glass-sequence', 'recording-microphone', 'recording-controls',
                 'long-screenshot-complete', 'message-glass-shared-mask', 'voice-transcript-display',
                 'long-screenshot-glass-preview'):
        patch = PORT / (name + '.patch')
        plan = json.loads(patch.with_suffix('.json').read_text())
        assert plan['upstream_pin'] == previous['upstream_pin']
        assert plan['base_tree'] == previous['native_tree']
        assert plan['inputs'].keys() == plan['outputs'].keys()
        assert hashlib.sha256(patch.read_bytes()).hexdigest() == plan['patch_sha256']
        result.insert(0, (plan, patch))
        previous = plan
    return tuple(result)


def stage_plan(name):
    return next(plan for plan, patch in stages() if patch.stem == name)


def verify_stage_outputs(source, name):
    ordered = list(reversed(stages()))
    start = next(index for index, (_, patch) in enumerate(ordered) if patch.stem == name)
    plan = ordered[start][0]
    expected = dict(plan['outputs'])
    for successor, _ in ordered[start + 1:]:
        for path in expected.keys() & successor['inputs'].keys():
            assert expected[path] == successor['inputs'][path], path
            expected[path] = successor['outputs'][path]
    for path, digest in expected.items():
        assert hashlib.sha256((source / path).read_bytes()).hexdigest() == digest, path
    return plan


def peel(source, env, paths):
    from retained_audio_on_device import peel_stages
    result = {}
    paths = set(paths)
    for plan, patch in stages():
        existing = {path for path, digest in plan['inputs'].items() if digest is not None}
        result.update(peel_stages(source, env, paths & existing, [(plan, patch)]))
    return result


def previous_bytes(source, path, data):
    digest = hashlib.sha256(data).hexdigest()
    if not any(plan['inputs'].get(path) and digest == plan['outputs'][path] for plan, _ in stages()):
        return data
    with tempfile.TemporaryDirectory(prefix='before-album-editor-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        git = ['git', '-C', str(source)]
        blob = subprocess.check_output([*git, 'hash-object', '-w', '--stdin'], input=data, env=env).decode().strip()
        subprocess.run([*git, 'update-index', '--add', '--cacheinfo', '100644', blob, path], env=env, check=True)
        return peel(source, env, [path])[path]
