"""Reconstruct the native source before the unified attachment replacement."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from article_media_delivery import peel as peel_article, previous_bytes as before_article
from profile_background_effect import peel as peel_profile_background, previous_bytes as before_profile_background
from tab_order_settings import checked_news_plan, checked_plan as checked_tab_order_plan
from tab_order_settings import peel as peel_tab_order, previous_bytes as before_tab_order
from retained_audio_on_device import peel as peel_retained_audio, previous_bytes as before_retained_audio
from retained_audio_on_device import peel_stages

ROOT = Path(__file__).resolve().parents[1]
STAGE = 'unified-attachment-replacement'
PORT = ROOT / 'ios/upstream_13_5'
PATCH = PORT / (STAGE + '.patch')
CONTROLLER_PATCH = PORT / 'attachment-replacement-controller-api.patch'
ACCESSORY_PANEL = 'submodules/TelegramUI/Sources/ChatInterfaceStateAccessoryPanels.swift'
PICKER_MENU = 'submodules/TelegramUI/Sources/ChatControllerOpenAttachmentMenu.swift'
PICKER_DRAFT_PATCH = PORT / 'picker-caption-draft.patch'


def checked_plan():
    plan = json.loads((PORT / (STAGE + '.json')).read_text())
    assert plan['upstream_pin'] == '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
    assert plan['inputs'] and plan['inputs'].keys() == plan['outputs'].keys()
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def checked_controller_plan(unified):
    plan = json.loads(CONTROLLER_PATCH.with_suffix('.json').read_text())
    assert plan['upstream_pin'] == unified['upstream_pin']
    assert plan['base_tree'] == checked_news_plan(checked_tab_order_plan())['native_tree']
    assert plan['inputs'] == {ACCESSORY_PANEL: unified['outputs'][ACCESSORY_PANEL]}
    assert set(plan['outputs']) == {ACCESSORY_PANEL}
    assert hashlib.sha256(CONTROLLER_PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def checked_picker_draft_plan():
    plan = json.loads(PICKER_DRAFT_PATCH.with_suffix('.json').read_text())
    base = json.loads((PORT / 'tab-order-chat-preview.json').read_text())
    assert plan['upstream_pin'] == base['upstream_pin'] and plan['base_tree'] == base['native_tree']
    assert plan['inputs'] == {PICKER_MENU: checked_plan()['outputs'][PICKER_MENU]}
    assert set(plan['outputs']) == {PICKER_MENU}
    assert hashlib.sha256(PICKER_DRAFT_PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def peel(source, env, paths=None):
    plan = checked_plan()
    paths = plan['outputs'].keys() if paths is None else paths
    peel_profile_background(source, env, set(paths) - checked_tab_order_plan()['outputs'].keys())
    peel_article(source, env, paths)
    peel_retained_audio(source, env, paths)
    # Later menu changes (including recording) must be reversed before the draft.
    peel_stages(source, env, paths, [(checked_picker_draft_plan(), PICKER_DRAFT_PATCH)])
    peel_tab_order(source, env, paths)
    selected = set(paths) & plan['outputs'].keys()

    def git(*args):
        return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)

    current = {path: git('show', ':' + path) for path in sorted(selected)}
    if ACCESSORY_PANEL in current:
        controller_plan = checked_controller_plan(plan)
        if hashlib.sha256(current[ACCESSORY_PANEL]).hexdigest() == controller_plan['outputs'][ACCESSORY_PANEL]:
            git('apply', '--cached', '--reverse', '--whitespace=nowarn', CONTROLLER_PATCH)
            current[ACCESSORY_PANEL] = git('show', ':' + ACCESSORY_PANEL)
            assert hashlib.sha256(current[ACCESSORY_PANEL]).hexdigest() == controller_plan['inputs'][ACCESSORY_PANEL]
    changed = []
    for path, data in current.items():
        digest = hashlib.sha256(data).hexdigest()
        if digest == plan['outputs'][path]:
            changed.append(path)
    if changed:
        git('apply', '--cached', '--reverse', '--whitespace=nowarn',
            *['--include=' + path for path in changed], PATCH)
    for path in changed:
        current[path] = git('show', ':' + path)
        assert hashlib.sha256(current[path]).hexdigest() == plan['inputs'][path], path
    return current


def previous_bytes(source, path):
    data = before_profile_background(source, path, before_article(source, path, before_retained_audio(source, path)))
    if path in checked_tab_order_plan()['outputs']:
        data = before_tab_order(source, path)
    plan = checked_plan()
    if path not in plan['outputs'] or hashlib.sha256(data).hexdigest() == plan['inputs'][path]:
        return data
    expected = {plan['outputs'][path]}
    if path == PICKER_MENU:
        expected.add(checked_picker_draft_plan()['outputs'][path])
    if path == ACCESSORY_PANEL:
        expected.add(checked_controller_plan(plan)['outputs'][path])
    assert hashlib.sha256(data).hexdigest() in expected, path
    with tempfile.TemporaryDirectory(prefix='before-attachment-replacement-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        blob = subprocess.check_output(['git', 'hash-object', '-w', '--stdin'], input=data, cwd=source, env=env).decode().strip()
        subprocess.run(['git', 'update-index', '--add', '--cacheinfo', '100644', blob, path], cwd=source, env=env, check=True)
        return peel(source, env, [path])[path]
