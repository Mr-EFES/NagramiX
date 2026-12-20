"""Verify audio recovery in the video player shared by the gallery and native PiP."""
import hashlib
import json
import os
from pathlib import Path
import tempfile

from album_editor import stage_plan
from pip_background_completion import RECOVERY_PATCH
from retained_audio_on_device import PORT, peel_stages
from validate_local_copy_delivery import execute, run
from validate_quick_format import block

CHUNK = 'submodules/MediaPlayer/Sources/ChunkMediaPlayerV2.swift'
PATCH = PORT / 'video-background-audio-resume.patch'
TESTS = Path(__file__).with_name('tests')


def plan():
    checkpoint = json.loads(PATCH.with_suffix('.json').read_text())
    assert set(checkpoint['inputs']) == set(checkpoint['outputs']) == {CHUNK}
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == checkpoint['patch_sha256']
    return checkpoint


def previous_sources(source):
    checkpoint = plan()
    recovery = stage_plan(RECOVERY_PATCH.stem)
    assert recovery['inputs'][CHUNK] == checkpoint['outputs'][CHUNK]
    path = source / CHUNK
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() not in (
            checkpoint['outputs'][CHUNK], recovery['outputs'][CHUNK]):
        return {}
    with tempfile.TemporaryDirectory(prefix='before-video-audio-resume-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        run(['git', 'add', '--', CHUNK], cwd=source, env=env)
        return peel_stages(source, env, [CHUNK], [(recovery, RECOVERY_PATCH), (checkpoint, PATCH)])


def fixture(player):
    request = player[player.index('        if self.isSoundEnabled && self.hasSound'):
                     player.index('        if !self.didSeekOnce {')]
    rate = player[player.index('        let isTooShortToPlay ='):player.index('        if !isBuffering {')]
    audio_callback = block(player, '        if !self.audioIsRequestingMediaData, now >= self.audioRearmNotBefore')
    starvation = block(audio_callback, '                        Queue.mainQueue().async {')
    # The production closure inherits a weak self from the outer renderer callback.
    starvation = starvation.replace('Queue.mainQueue().async {', 'Queue.mainQueue().async { [weak self] in', 1)
    commands = ['private func nagramiXRestartCompletedPlayback()', 'public func play()',
                'public func playOnceWithSound(', 'public func continuePlayingWithoutSound(',
                'public func pause()', 'public func setKeepAudioSessionWhilePaused(']
    if 'private func nagramiXAudioSessionActivated()' in player:
        commands.append('private func nagramiXAudioSessionActivated()')
    has_end_recovery = 'public func nagramiXCheckPlaybackEnd()' in player
    if has_end_recovery:
        commands.extend(('public func nagramiXCheckPlaybackEnd()', 'private func nagramiXHandlePlaybackEnd('))
    session = (TESTS / 'NagramiXPiPAudioHandoff.swift').read_text().split('struct Parts', 1)[0]
    session = session.replace('    let manualActivate:', '    let restartsAudioOnActivation: Bool\n    let manualActivate:')
    probe = (TESTS / 'NagramiXBackgroundVideoAudioResume.swift').read_text()
    if not has_end_recovery:
        start = probe.index('        // BEGIN_END_RECOVERY_CASES')
        end = probe.index('        print("Background video audio resume', start)
        probe = probe[:start] + probe[end:]
    return session + (probe.replace('// SESSION_AND_RENDERER', request)
                      .replace('// CLOCK_GATE', rate)
                      .replace('// AUDIO_RENDERER_CALLBACK', starvation)
                      .replace('// PLAYBACK_COMMANDS', '\n'.join(block(player, marker) for marker in commands)))


def validate(source, swiftc, work):
    before = previous_sources(source)
    assert before.keys() == {CHUNK}, 'Background audio recovery must be present in the final player'
    target = source / CHUNK
    run([swiftc, '-frontend', '-parse', target])
    for result in execute(swiftc, work, 'PreviousVideoAudioResume', fixture(before[CHUNK].decode()),
                          'Play must replace the renderer from the previous audio session'):
        print(result['mode'], 'stale audio renderer reproduced', flush=True)
    for result in execute(swiftc, work, 'VideoAudioResume', fixture(target.read_text())):
        print(result['mode'], result['output'], flush=True)
