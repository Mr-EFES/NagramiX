#!/usr/bin/env python3
"""Check inset settings cards, nested preference screens and the video option rows."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile

from album_editor import PORT, previous_bytes, verify_stage_outputs
from round_bitrate_levels_runtime import M, ui_fixture
from round_quality_compact_runtime import fixture as controls
from round_quality_horizontal_apple import check as check_apple
from round_quality_horizontal_runtime import fixture as horizontal
from validate_local_copy_delivery import execute
from validate_quick_format import block

CARDS = 'submodules/NagramiXCore/Sources/NagramiXSettingsCards.swift'
TRANSLATION = 'submodules/TranslateUI/Sources/NagramiXTranslationPreferences.swift'
SPEECH = 'submodules/NagramiXTranscription/Sources/Preferences.swift'
VIDEO = 'submodules/SettingsUI/Sources/NagramiXRoundQualityController.swift'
PREVIEW = 'submodules/SettingsUI/Sources/NagramiXRoundPreview.swift'
MOVIE = 'Telegram/Telegram-iOS/Resources/NagramiXRoundPreview.mp4'


def before_nested_cards(source, plan):
    """Reconstruct the last shipped layout, including its page-aware initializers."""
    with tempfile.TemporaryDirectory(prefix='before-language-cards-') as name:
        work = Path(name)
        for path in plan['inputs']:
            (work / path).parent.mkdir(parents=True, exist_ok=True)
            (work / path).write_bytes((source / path).read_bytes())
        subprocess.run(['git', 'apply', '--reverse', PORT / 'language-voice-cards.patch'], cwd=work, check=True)
        result = {}
        for path, digest in plan['inputs'].items():
            data = (work / path).read_bytes()
            assert hashlib.sha256(data).hexdigest() == digest, path
            result[path] = data.decode()
        return result


def validate(source, swiftc):
    plan = verify_stage_outputs(source, 'settings-cards')
    preview_plan = verify_stage_outputs(source, 'round-inline-preview')
    assert preview_plan['inputs'] == {VIDEO: plan['outputs'][VIDEO], PREVIEW: None, MOVIE: None}
    assert (source / MOVIE).read_bytes() == (PORT / Path(MOVIE).name).read_bytes()
    build = (source / 'Telegram/BUILD').read_text()
    assert '"Telegram-iOS/Resources/**/*"' in build and '":AppResources"' in build
    verify_stage_outputs(source, 'round-preview-capture')
    preview = (source / PREVIEW).read_text()
    start = block(preview, 'func start(url: URL, profile: NagramiXRoundPreviewProfile,')
    assert 'Self.queue.async { [self] in' in start
    assert start.count('Self.queue.asyncAfter(') == start.count('[weak self]') == 2
    assert 'Bundle.main.url(forResource: "NagramiXRoundPreview", withExtension: "mp4")' in preview
    assert 'self.player.isMuted = true' in preview and 'self.encoder === encoder' in preview
    assert 'self.upcoming === candidate' in preview and 'next.layer.isReadyForDisplay' in preview
    for token in ['AVVideoAverageBitRateKey: profile.bitRate', 'AVVideoExpectedSourceFrameRateKey: profile.fps',
                  'profile.hevc ? .hevc : .h264', 'AVVideoWidthKey: profile.edge', 'AVVideoHeightKey: profile.edge']:
        assert token in preview, token
    assert not any(token in preview for token in ('AVCapture', 'AVAudioSession', 'URLSession', 'PHPhotoLibrary'))
    assert set(plan['outputs']) == {CARDS, TRANSLATION, SPEECH, VIDEO}
    nested = verify_stage_outputs(source, 'language-voice-cards')
    assert nested['inputs'] == {p: plan['outputs'][p] for p in (CARDS, TRANSLATION, SPEECH)}
    before_nested = before_nested_cards(source, nested)
    subprocess.run([swiftc, '-frontend', '-parse', *(source / path for path in plan['outputs'])], check=True)
    cards = (source / CARDS).read_text()

    for path in (TRANSLATION, SPEECH, VIDEO):
        raw = (source / path).read_bytes()
        page = raw.decode()
        prior = previous_bytes(source, path, raw).decode()
        assert 'NagramiXSettingsCards.makeTable()' in page
        assert 'NagramiXSettingsCards.frame(size: layout.size, safeInsets: layout.safeInsets)' in page
        cell = block(page, 'func tableView(_ tableView: UITableView, cellForRowAt')
        assert cell.count('NagramiXSettingsCards.style(cell, at:') == 1
        if path == VIDEO:
            assert 'preferenceRow:' not in cell
            assert '.checkmark' in block(page, 'private func configure(_ cell:')
            assert 'self.select(section, index: indexPath.row)' in page
            assert 'UIVisualEffectView' not in page and 'adjustsFontSizeToFitWidth' not in page
            assert 'case .quality, .frameRate, .codec:' in cell and 'self?.select(section, index: index)' in cell
            assert 'self.preview?.pause()' in page and 'self.table.tableHeaderView = header' in page
            assert 'self.preview?.update(NagramiXRoundVideoSettings.current)' in page
            assert 'self.selection.move(to:' in page and 'UIAccessibility.isReduceMotionEnabled' in page
            assert 'titleLabel' not in block(page, 'private final class NagramiXRoundBitRateCell:')
            unchanged = ['@objc private func sliderTrackingEnded()', 'private func select(',
                         'private func options(', 'private func commit(', 'private func updateBitRate(']
        else:
            baseline = before_nested[path]
            assert 'if case .settings = self.page' in block(baseline, 'func tableView(_ tableView: UITableView, cellForRowAt')
            assert 'style: .insetGrouped' in baseline
            assert block(page, 'private func show(') == block(baseline, 'private func show(')
            assert 'style: .insetGrouped' not in page and 'if case .settings = self.page' not in cell
            assert page.count('self.table.frame =') == 1 and page.count('self.table =') == 1
            assert 'in: tableView, preferenceRow: true)' in cell
            assert 'NagramiXSettingsCards.installField(' in cell and 'self.keyField.isSecureTextEntry = true' in page
            assert 'NagramiXSettingsCards.installTemperature(' in page
            assert '.checkmark' in cell and 'UISwitch()' in cell
            unchanged = ['func tableView(_ tableView: UITableView, didSelectRowAt', 'private func toggleChanged(',
                         'private func loadCatalog(', 'private func presentCatalog(',
                         'private func credentialEdited(', 'private func credentialEditingEnded(']
            if path == SPEECH:
                assert 'case .account, .key:' in cell and 'field = self.accountField' in cell
                assert 'UIProgressView(' in page and 'self.localModelDownloadProgress(' in page
                unchanged += ['private func makeSections(', 'private func saveCredential(', 'private func download(',
                              'func tableView(_ tableView: UITableView, trailingSwipeActionsConfigurationForRowAt']
            else:
                assert 'self.bounds.width - rect.width' in page
                unchanged += ['private func providerRow(', 'private func saveCredentials(', 'private func temperatureMoved(',
                              'func searchBar(_ searchBar: UISearchBar, textDidChange']
        for marker in unchanged:
            assert block(page, marker) == block(prior, marker), (path, marker)
            if path in before_nested:
                assert block(page, marker) == block(before_nested[path], marker), (path, marker)

    with tempfile.TemporaryDirectory(prefix='settings-cards-') as name:
        work = Path(name)
        quality = horizontal(source, 'NagramiXSettingsCards.swift')
        quality = quality.replace('final class CALayer {', 'final class CALayer { var maskedCorners: CACornerMask = []\n')
        quality = quality.replace('enum Alignment {case center}', 'enum Alignment {case center,right}')
        quality = quality.replace('let traitCollection=Traits()', 'var traitCollection=Traits()')
        quality = quality.replace('class UITableViewCell:UIView {', '''class UITableViewCell:UIView {
            var layoutMargins = UIEdgeInsets()
            var preservesSuperviewLayoutMargins = true''')
        quality = quality.replace('// CARDS', cards.replace('import UIKit', '').replace('public ', ''))
        profile = block(preview, 'struct NagramiXRoundPreviewProfile:')
        rows = controls(source, 'NagramiXRoundCardRows.swift').replace('// PREVIEW_PROFILE', profile)
        playback = (Path(__file__).parent / 'tests/NagramiXRoundPreviewPlayback.swift').read_text()
        callbacks = '\n'.join(block(preview, marker) for marker in (
            'func update(_ settings:', 'private func prepare()', '@objc private func toggle()',
            '@objc func pause()', 'private func ended(', 'private func tick()'))
        playback = playback.replace('// PREVIEW_PROFILE', (source / M).read_text() + '\n' + profile)
        playback = playback.replace('// CALLBACKS', callbacks.replace('@objc ', '').replace('private func ', 'func '))
        for label, probe in [('SettingsCards', quality), ('RoundCardRows', rows),
                             ('RoundPreviewPlayback', playback),
                             ('RoundInlineBitrate', ui_fixture(source, tests='NagramiXInlineBitrate.swift'))]:
            for result in execute(swiftc, work, label, probe):
                print(result['mode'], result['output'], flush=True)
        print(check_apple(source, swiftc, work / 'apple'), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--swiftc', type=Path, required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
