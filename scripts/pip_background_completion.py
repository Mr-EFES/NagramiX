"""Verify terminal PiP handling against the final Telegram 13.5 sources."""
import hashlib
import json
import os
from pathlib import Path
import tempfile

from album_editor import stage_plan
from retained_audio_on_device import PORT, peel_stages
from system_web_picture_in_picture_runtime import GALLERY, WEB, script
from validate_local_copy_delivery import execute, run
from validate_quick_format import block
from youtube_background_continuity_js import harness

PATCH = PORT / 'pip-background-completion.patch'
RECOVERY_PATCH = PORT / 'pip-end-recovery.patch'
RESTORE_PATCH = PORT / 'pip-completed-gallery-restore.patch'
TESTS = Path(__file__).with_name('tests')


def plan():
    checkpoint = json.loads(PATCH.with_suffix('.json').read_text())
    assert set(checkpoint['inputs']) == set(checkpoint['outputs']) == {GALLERY, WEB}
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == checkpoint['patch_sha256']
    return checkpoint


def stages():
    return [(stage_plan(patch.stem), patch) for patch in (RESTORE_PATCH, RECOVERY_PATCH)] + [(plan(), PATCH)]


def peel(source, env, paths):
    return peel_stages(source, env, paths, stages())


def previous_sources(source):
    known = [stage['outputs'] for stage, _ in stages()]
    selected = [path for path in (GALLERY, WEB) if (source / path).is_file()
                and hashlib.sha256((source / path).read_bytes()).hexdigest() in {output.get(path) for output in known}]
    if not selected:
        return {}
    with tempfile.TemporaryDirectory(prefix='before-pip-background-completion-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        run(['git', 'add', '--', *selected], cwd=source, env=env)
        return peel(source, env, selected)


def check_web(source, work):
    code = harness().split('const policy=', 1)[0].replace('__SOURCE_JSON__',
        json.dumps(script(source).replace('__PIP_ENABLED__', 'true')))
    suite = work / 'pip-background-completion.cjs'
    suite.write_text(code + (TESTS / 'NagramiXPiPBackgroundCompletion.cjs').read_text())
    print(run(['node', suite], timeout=30).stdout.strip(), flush=True)


def validate(source, swiftc, work):
    restore, recovery, original = [stage for stage, _ in stages()]
    assert recovery['inputs'][GALLERY] == original['outputs'][GALLERY]
    assert restore['inputs'][GALLERY] == recovery['outputs'][GALLERY]
    for path, digest in {**original['outputs'], **recovery['outputs'], **restore['outputs']}.items():
        assert hashlib.sha256((source / path).read_bytes()).hexdigest() == digest, path
        run([swiftc, '-frontend', '-parse', source / path])

    gallery = (source / GALLERY).read_text()
    completion = block(gallery, '            videoNode.playbackCompleted = {')
    assert 'self.videoNode === videoNode' in completion
    assert 'self.nagramiXPlaybackCommandId.with({ $0 }) == command' in completion
    assert 'self.nagramiXConfirmPlaybackEnd(videoNode, command: command)' in completion
    assert 'NotificationCenter.default.removeObserver(observer)' in next(
        line for line in gallery.splitlines() if 'if let observer = self.nagramiXDidBecomeActiveObserver' in line)
    fixture = (TESTS / 'NagramiXPiPBackgroundCompletion.swift').read_text()
    fixture = fixture.replace('// FOREGROUND_OBSERVER', block(
        gallery, '        self.nagramiXDidBecomeActiveObserver = NotificationCenter.default.addObserver('))
    for method in ('nagramiXReconcilePlaybackEnd', 'nagramiXConfirmPlaybackEnd',
                   'nagramiXFinishPendingPlayback', 'nagramiXVisiblePlaybackGallery',
                   'nagramiXDismissCompletedPlayback', 'nagramiXStopCompletedPiP'):
        marker = '    func ' if method == 'nagramiXReconcilePlaybackEnd' else '    private func '
        body = block(gallery, marker + method + '(').replace('private func', 'func', 1)
        fixture = fixture.replace('// ' + method, body)
    for result in execute(swiftc, work, 'PiPBackgroundCompletion', fixture):
        print(result['mode'], result['output'], flush=True)
    check_web(source, work)
