#!/usr/bin/env python3
"""Check the recording editor's display clock and revision-scoped preview cache."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from validate_local_copy_delivery import execute
from validate_quick_format import block


def validate(source, swiftc):
    chat = source / 'submodules/TelegramUI/Sources/Chat'
    files = [chat / ('NagramiXRecording' + name + '.swift') for name in ('Editor', 'Library', 'Render')]
    subprocess.run([swiftc, '-frontend', '-parse', *files], check=True)
    editor, library, render = (file.read_text() for file in files)
    driver = (source / 'submodules/Display/Source/DisplayLinkAnimator.swift').read_text()
    assert 'public typealias Link = SharedDisplayLinkDriverLink' in driver
    assert 'public func add(framesPerSecond: FramesPerSecond = .fps(60)' in driver
    assert 'requestPreview(' in block(editor, '@objc private func pan(')
    assert 'updates.cancel()' in block(editor, 'private func refresh(')
    assert editor.count('videoComposition =') == 1
    assert 'NXRecordingRender(self.edit, size: self.size).export(self.take)' in editor
    assert 'previous.overlays[index]' in render and 'Self.sameArtwork(' in render
    assert 'layer.position(seconds)' in render and 'layer.range.contains(seconds)' in render
    assert 'guard let cell, cell.request === request, !request.isCancelled' in library
    assert 'cell.request?.cancel()' in block(library, 'func tableView(_ tableView: UITableView, didEndDisplaying')
    assert 'reload(selectionOnly: true)' in block(library, 'func tableView(_ tableView: UITableView, didSelectRowAt')
    assert 'dequeueReusableCell(' in block(library, 'func tableView(_ tableView: UITableView, cellForRowAt')
    assert 'partial: $0.isPartial' in block(library, 'fileprivate static func rows(')
    assert 'isPartial' not in block(library, 'private func actions(')
    fixture = (Path(__file__).with_name('tests') / 'NagramiXRecordingPerformance.swift').read_text()
    fixture = fixture.replace('// PREVIEW_METHODS', '\n'.join(block(editor, marker) for marker in (
        'private func requestPreview(', 'private func seek(', 'private func scrub(')))
    fixture = fixture.replace('// ARTWORK', block(render, 'static func sameArtwork('))
    code = '\n'.join(((chat / 'NagramiXRecordingEdit.swift').read_text(),
                      block(editor, 'private final class NXRecordingUpdates {'),
                      block(library, 'private final class NXRecordingPosters {'), fixture))
    with tempfile.TemporaryDirectory() as work:
        for result in execute(swiftc, Path(work), 'RecordingPerformance', code):
            print(result['mode'], result['output'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True, type=Path)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
