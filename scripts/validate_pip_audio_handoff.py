#!/usr/bin/env python3
"""Exercise two V2 audio clients and gallery/PiP handoff with controlled system callbacks."""
import argparse
from pathlib import Path
import tempfile

from validate_local_copy_delivery import execute, run
from validate_quick_format import block
from validate_release_095_apple_preflight import canonical_projection
from validate_upstream_13_2_release import OVERLAY, checked_plan, digest, guard_checks
from validate_video_replay_completion import CHUNK, GALLERY, TESTS, full_gallery_host

STAGE = 'pip_audio_handoff'


def audio_host(chunk):
    request = chunk[chunk.index('        if self.isSoundEnabled && self.hasSound'):
                    chunk.index('        if self.isSoundEnabled && self.hasSound && self.hasAudioSession {')]
    rate = chunk[chunk.index('        let isTooShortToPlay ='):chunk.index('        if !isBuffering {')]
    commands = ('private func nagramiXRestartCompletedPlayback()', 'public func play()',
                'public func playOnceWithSound(', 'public func continuePlayingWithoutSound(',
                'public func pause()', 'public func setKeepAudioSessionWhilePaused(')
    return ((TESTS / 'NagramiXPiPAudioHandoff.swift').read_text()
            .replace('// PRODUCTION_SESSION', request)
            .replace('// PRODUCTION_RATE', rate)
            .replace('// PRODUCTION_COMMANDS', '\n'.join(block(chunk, marker) for marker in commands)))


def paused_query_host(gallery):
    paused = block(gallery, 'private var playbackIsPaused:')
    query = block(gallery, 'public func pictureInPictureControllerIsPlaybackPaused(')
    return '''
import Foundation
enum State { case playing, paused, buffering(Bool, Bool, Double, Bool) }
struct MediaPlayerStatus { let status: State }
class AVPictureInPictureController {}
class Delegate {
    var status: MediaPlayerStatus?
''' + paused + '\n' + query + '''
}
@main struct PausedQueryTests {
    static func main() {
        let delegate = Delegate(), pip = AVPictureInPictureController()
        let cases: [(State?, Bool)] = [(nil, true), (.paused, true), (.playing, false),
            (.buffering(false, true, 0, false), false), (.buffering(false, false, 0, true), true)]
        for (state, paused) in cases {
            delegate.status = state.map { MediaPlayerStatus(status: $0) }
            precondition(delegate.pictureInPictureControllerIsPlaybackPaused(pip) == paused)
        }
        print("AVKit paused query matches playback intent during buffering")
    }
}
'''


def validate(source, swiftc, work):
    plan = checked_plan(STAGE)
    for name, expected in {**plan['guards'], **plan['outputs']}.items():
        assert digest(source / name) == expected, name
    for name in plan['outputs']:
        run([swiftc, '-frontend', '-parse', source / name])
    print('Guard checks:', len(guard_checks(source, STAGE, plan, work / 'guards')), flush=True)
    chunk = (source / CHUNK).read_text()
    gallery = (source / GALLERY).read_text()
    old_chunk = (OVERLAY / plan['previous'][CHUNK]).read_text()
    host = full_gallery_host(source).replace('        checkEndDuringPiPEntry()',
                                             '        checkRestoredFocus()\n        checkEndDuringPiPEntry()')
    host += '\n' + (TESTS / 'NagramiXPiPRestoreFocus.swift').read_text()
    for name, code, failure in [
        ('PreviousAudioHandoff', audio_host(old_chunk), 'PiP Play must advance the first clock again'),
        ('AudioHandoff', audio_host(chunk), None),
        ('GalleryFocus', host, None),
        ('PausedQuery', paused_query_host(gallery), None),
    ]:
        for result in execute(swiftc, work, name, code, failure):
            print(result['mode'], name, result['output'], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--source', type=Path)
    mode.add_argument('--canonical', action='store_true')
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='pip-audio-handoff-') as folder:
        work = Path(folder)
        source = args.source
        if args.canonical:
            source = work / 'source'
            canonical_projection(source, STAGE)
        validate(source, args.swiftc, work)


if __name__ == '__main__':
    main()
