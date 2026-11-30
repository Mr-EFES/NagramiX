#!/usr/bin/env python3
"""Exercise the MP4 player's real commands with delayed audio, seek and buffer callbacks."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

from validate_local_copy_delivery import run
from validate_quick_format import block
from validate_release_095_apple_preflight import canonical_projection
from validate_upstream_13_2_release import OVERLAY, checked_plan, digest, guard_checks

STAGE = 'system_video_start_intent'
SYSTEM = 'submodules/TelegramUniversalVideoContent/Sources/SystemVideoContent.swift'
MEDIA = 'submodules/MediaPlayer/Sources/MediaPlayer.swift'
TESTS = Path(__file__).with_name('tests')


def host(source, media, previous=False, apple=False):
    base = (TESTS / 'NagramiXVideoReplaySystem.swift').read_text()
    fixture = (TESTS / 'NagramiXSystemVideoStartIntent.swift').read_text()
    if apple:
        fixture = fixture.split('// RUNTIME_TESTS')[0]
    def shared(markers):
        return '\n'.join(block(base, marker) for marker in markers)
    fixture = fixture.replace('// END_NOTIFICATIONS', shared(('final class Observation:', 'final class NotificationCenter {', 'extension Notification.Name {')))
    fixture = fixture.replace('// MEDIA_TIME', block(base, 'struct CMTime {'))
    fixture = fixture.replace('// MEDIA_STATUS', '\n'.join(block(media, marker) for marker in
                              ('public enum MediaPlayerPlaybackStatus:', 'public struct MediaPlayerStatus:')))
    fixture = fixture.replace('// SCHEDULED_CALLBACKS', shared(('final class Scheduler {', 'enum Queue {', 'final class Listeners {', 'final class Preroll {')))

    state = source[source.index('    private var hasAudioSession'):source.index('    private var statusValue')]
    state = state.replace('    private let playbackCompletedListeners = Bag<() -> Void>()', '')
    markers = ['private func nagramiXObservePlaybackEnd()', '    func play()', '    func pause()',
               '    func togglePlayPause()', '    func seek(_ timestamp:']
    if previous:
        state += '\n' + next(line for line in source.splitlines() if 'var didBeginPlaying =' in line)
        observation = block(source, '    override func observeValue(')
        methods = '    func updateObservedStatus(_ keyPath: String?) ' + observation[observation.index('{'):]
    else:
        markers.extend(('private func startPlaybackIfReady()', 'private func seekPlayer(to timestamp:',
                        'private func updateObservedStatus(', 'private func updatePlaybackStatus()'))
        methods = block(source, '    override func observeValue(') if apple else ''
    methods += '\n' + '\n'.join(block(source, marker) for marker in markers)
    return fixture.replace('// PRODUCTION_STATE', state).replace('// PRODUCTION_METHODS', methods)


def validate(source, swiftc, work, stage=STAGE):
    plan = checked_plan(stage)
    for name, value in {**plan['guards'], **plan['outputs']}.items():
        assert digest(source / name) == value, name
    run([swiftc, '-frontend', '-parse', source / SYSTEM])
    print('Guard checks:', len(guard_checks(source, stage, plan, work / 'guards')), flush=True)
    current = (source / SYSTEM).read_text()
    media = (source / MEDIA).read_text()
    before = (OVERLAY / plan['previous'][SYSTEM]).read_text()
    if stage == STAGE:
        regressions = [('--seek-only', 'pending Play lost during seek'),
                       ('--pause-only', 'buffer readiness overrode explicit pause')]
        options = []
    else:
        regressions = [('--rewind-pending', 'Play duplicated the pending rewind'),
                       ('--rewind-finished', 'Play repeated a completed rewind')]
        options = ['--check-rewind']
    for previous, text in [(True, before), (False, current)]:
        path = work / 'Playback.swift'
        path.write_text(host(text, media, previous=previous and stage == STAGE))
        for mode, flags in [('debug', []), ('optimized', ['-O'])]:
            binary = work / 'playback'
            run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors',
                 '-module-cache-path', work / 'cache', *flags, path, '-o', binary])
            if previous:
                for option, failure in regressions:
                    result = subprocess.run([binary, option], capture_output=True, text=True, timeout=30)
                    assert result.returncode == 91 and failure in result.stderr, (option, result)
                    print(mode, 'reproduced:', failure, flush=True)
            else:
                print(mode, run([binary, *options], timeout=30).stdout.strip(), flush=True)
    if sys.platform == 'darwin':
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path']).stdout.strip()
        path = work / 'AVPlayerStartup.swift'
        path.write_text(host(current, media, apple=True))
        run([swiftc, '-swift-version', '5', '-warnings-as-errors', '-typecheck', '-D', 'NAGRAMIX_APPLE_TYPECHECK',
             '-sdk', sdk, '-target', 'arm64-apple-ios15.0', '-module-cache-path', work / 'cache-ios', path])


def main(stage=STAGE):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--source', type=Path)
    mode.add_argument('--canonical', action='store_true')
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='system-video-start-') as folder:
        work = Path(folder)
        source = args.source
        if args.canonical:
            source = work / 'source'
            canonical_projection(source, stage)
        validate(source, args.swiftc, work, stage)


if __name__ == '__main__':
    main()
