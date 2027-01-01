"""Run production fallback, audio release and wallpaper scheduling code against deterministic UI/AV boundaries."""
from pathlib import Path
import tempfile

from validate_local_copy_delivery import execute
from validate_quick_format import block


def validate(source, swiftc):
    root = source / 'submodules'
    def read(path):
        return (root / path).read_text()
    audio = read('TelegramAudio/Sources/ManagedAudioSession.swift')
    release = block(audio, 'private func applyNone()')
    setup = block(audio, 'private func setup(type: ManagedAudioSessionType,')
    assert 'Thread.sleep' not in release and release.count('self.queue.after(') == 1
    cancel = setup[setup.index('self.nagramiXReleaseGeneration'):setup.index('self.deactivateTimer?.invalidate()')]
    assert all(line.strip() in block(audio, 'public func callKitActivatedAudioSession()') for line in cancel.splitlines())
    wallpaper = read('WallpaperBackgroundNode/Sources/NagramiXChatWallpaperView.swift')
    load = block(wallpaper, 'private enum NagramiXWallpaperPoster')
    show = block(wallpaper, 'public func show(_ video:')
    assert 'posterRequest?.cancel()' in block(wallpaper, 'deinit {')
    assert 'contentsOfFile' not in show and 'fileExists' not in block(wallpaper, 'private func startVideo(')
    assert 'self.movieAvailable' in block(wallpaper, 'private func startVideo(')
    assert 'DispatchQueue.main.async' in load and 'self.queue.async(execute: work)' in load
    background = read('ChatMessageBackground/Sources/ChatMessageBackground.swift')
    bubble = read('TelegramUI/Components/Chat/ChatMessageBubbleItemNode/Sources/ChatMessageBubbleItemNode.swift')
    shot = read('TelegramUI/Sources/Chat/NagramiXLongScreenshot.swift')
    snapshot = block(shot, 'private func snapshot(_ node:')
    assert 'withAlphaComponent(0.82)' not in snapshot and 'cornerRadius' not in snapshot
    assert 'nagramiXPrepareScreenshot()' in snapshot and 'nagramiXRenderScreenshot(in: output.cgContext)' in snapshot
    assert 'hasBubbleImage: self.backgroundNode.hasImage' in bubble and 'nagramiXRenderSnapshotLayer' in bubble
    methods = '\n'.join(block(background, marker) for marker in (
        'public func nagramiXPrepareScreenshot(', 'public func nagramiXRenderSnapshotLayer('))
    test = (Path(__file__).parent / 'tests/NagramiXSnapshotAudioWallpaper.swift').read_text()
    test = test.replace('// RELEASE', release).replace('// CANCEL', cancel).replace('// SHOT', methods)
    test = test.replace('// SHOW', show).replace('// LOAD', load.replace('autoreleasepool {', 'pool {'))
    with tempfile.TemporaryDirectory(prefix='snapshot-audio-wallpaper-') as name:
        for result in execute(swiftc, Path(name), 'SnapshotAudioWallpaper', test):
            print(result['mode'], result['output'], flush=True)
