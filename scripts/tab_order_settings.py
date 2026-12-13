"""Verify and, where needed, read sources before the tab order settings layer."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from profile_background_effect import peel as peel_profile_background, previous_bytes as before_profile_background
from retained_audio_on_device import peel_stages

ROOT = Path(__file__).resolve().parents[1]
PORT = ROOT / 'ios/upstream_13_5'
PATCH = PORT / 'tab-order-settings.patch'
NEWS_PATCH = PORT / 'tab-order-news-configuration.patch'
PREVIEW_PATCH = PORT / 'tab-order-chat-preview.patch'
PREVIEW_LAYOUT_PATCH = PORT / 'tab-order-preview-layout.patch'
SCREEN = 'submodules/SettingsUI/Sources/NagramiXTabOrderController.swift'


def checked_plan():
    plan = json.loads((PORT / 'tab-order-settings.json').read_bytes())
    assert plan['upstream_pin'] == '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
    assert plan['inputs'].keys() == plan['outputs'].keys()
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    assert hashlib.sha256((PORT / 'tab-order-localization.json').read_bytes()).hexdigest() == plan['localization_sha256']
    return plan


def checked_news_plan(tab_order):
    plan = json.loads(NEWS_PATCH.with_suffix('.json').read_bytes())
    assert plan['upstream_pin'] == tab_order['upstream_pin']
    assert plan['base_tree'] == tab_order['native_tree']
    assert plan['inputs'] == {SCREEN: tab_order['outputs'][SCREEN]}
    assert set(plan['outputs']) == {SCREEN}
    assert hashlib.sha256(NEWS_PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def checked_preview_plan():
    plan = json.loads(PREVIEW_PATCH.with_suffix('.json').read_bytes())
    wallpaper = json.loads((PORT / 'chat-wallpaper.json').read_bytes())
    news = checked_news_plan(checked_plan())
    assert plan['upstream_pin'] == news['upstream_pin'] and plan['base_tree'] == wallpaper['native_tree']
    assert plan['inputs'] == news['outputs'] and set(plan['outputs']) == {SCREEN}
    assert hashlib.sha256(PREVIEW_PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def checked_preview_layout_plan():
    plan = json.loads(PREVIEW_LAYOUT_PATCH.with_suffix('.json').read_bytes())
    base = json.loads((PORT / 'crash-report-archive-name.json').read_bytes())
    assert plan['upstream_pin'] == base['upstream_pin'] and plan['base_tree'] == base['native_tree']
    assert plan['inputs'] == checked_preview_plan()['outputs'] and set(plan['outputs']) == {SCREEN}
    assert hashlib.sha256(PREVIEW_LAYOUT_PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def peel(source, env, paths):
    plan = checked_plan()
    selected = set(paths) & plan['outputs'].keys()
    if not selected:
        return {}
    peel_profile_background(source, env, selected)

    def git(*args):
        return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)

    if SCREEN in selected and git('ls-files', '--', SCREEN):
        peel_stages(source, env, [SCREEN], [
            (checked_preview_layout_plan(), PREVIEW_LAYOUT_PATCH),
            (checked_preview_plan(), PREVIEW_PATCH),
        ])
        news_plan = checked_news_plan(plan)
        if hashlib.sha256(git('show', ':' + SCREEN)).hexdigest() == news_plan['outputs'][SCREEN]:
            git('apply', '--cached', '--reverse', '--whitespace=nowarn', NEWS_PATCH)
            assert hashlib.sha256(git('show', ':' + SCREEN)).hexdigest() == news_plan['inputs'][SCREEN]

    changed = [
        path for path in sorted(selected)
        if git('ls-files', '--', path)
        and hashlib.sha256(git('show', ':' + path)).hexdigest() == plan['outputs'][path]
    ]
    if changed:
        git('apply', '--cached', '--reverse', '--whitespace=nowarn',
            *['--include=' + path for path in changed], PATCH)
    previous = {}
    for path in changed:
        if plan['inputs'][path] is None:
            assert not git('ls-files', '--', path), path
        else:
            data = git('show', ':' + path)
            assert hashlib.sha256(data).hexdigest() == plan['inputs'][path], path
            previous[path] = data
    return previous


def previous_bytes(source, path):
    data = before_profile_background(source, path, (source / path).read_bytes())
    plan = checked_plan()
    if path not in plan['outputs'] or hashlib.sha256(data).hexdigest() == plan['inputs'][path]:
        return data
    assert hashlib.sha256(data).hexdigest() == plan['outputs'][path] and plan['inputs'][path] is not None, path
    with tempfile.TemporaryDirectory(prefix='before-tab-order-settings-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        blob = subprocess.check_output(['git', 'hash-object', '-w', '--stdin'], input=data, cwd=source, env=env).decode().strip()
        subprocess.run(['git', 'update-index', '--add', '--cacheinfo', '100644', blob, path], cwd=source, env=env, check=True)
        return peel(source, env, [path])[path]
