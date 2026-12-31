"""Run the final appearance action with isolated preferences and account/network boundaries."""
import argparse
import json
from pathlib import Path
import tempfile

from album_editor import PORT, verify_stage_outputs
from original_video_mode_runtime import SIGNALS, signal_library
from validate_local_copy_delivery import execute, run
from validate_quick_format import block


def validate(source, swiftc):
    for stage in ('appearance-reset', 'appearance-offline'):
        plan = verify_stage_outputs(source, stage)
        run([swiftc, '-frontend', '-parse', *(source / name for name in plan['outputs'])])
    folder = source / 'submodules/SettingsUI/Sources/Themes'
    controller = (folder / 'ThemeSettingsController.swift').read_text()
    helper = (folder / 'NagramiXAppearanceReset.swift').read_text()
    entries = block(controller, 'private func themeSettingsControllerEntries(')
    assert 'showNextMediaOnTapInfo' not in controller and 'Appearance_ShowNextMediaOnTapInfo' not in controller
    assert entries.split('entries.append(.showNextMediaOnTap(')[1].splitlines()[1].strip().startswith(
        'entries.append(.resetAppearance(')
    assert 'return ThemeSettingsControllerSection.resetAppearance.rawValue' in controller
    assert 'attributedTitle: title, titleColor: .accent, label: "", sectionId: self.section' in controller
    assert 'style: .blocks, disclosureStyle: .none, action: arguments.resetAppearance' in controller
    disclosure = (source / 'submodules/ItemListUI/Sources/Items/ItemListDisclosureItem.swift').read_text()
    assert 'maximumNumberOfLines: item.attributedTitle != nil ? 0 : 1' in disclosure
    confirmation = block(controller, 'resetAppearanceImpl = {')
    assert 'preferredStyle: .alert' in helper
    assert 'UIAlertAction(title: strings.Common_Cancel, style: .cancel))' in helper
    assert 'arguments?.selectAppIcon(primary)' in confirmation and '$0.isDefault' in confirmation
    assert 'getAlternateIconName() != nil' in confirmation
    assert 'requestSetAlternateIconName(icon.isDefault ? nil : icon.name' in controller
    assert confirmation.index('NagramiXAppearanceReset.confirmation(') < confirmation.index('NagramiXAppearanceReset.apply(')
    assert 'UserDefaults' not in helper and 'setChatTheme(' not in helper and 'setChatWallpaper(' not in helper
    assert 'NagramiXAppearanceSync.enqueue(account: context.account)' in helper
    assert 'timeout(' not in helper and 'combineLatest(' not in helper and '.network' not in helper
    assert 'NagramiX.Appearance.Reset.Failed' not in controller + helper
    root = (source / 'submodules/TelegramUI/Sources/TelegramRootController.swift').read_text()
    assert 'self.appearanceSync = NagramiXAppearanceSync(account: context.account' in root
    assert 'titles.append(strings.Settings_ChatBackground)' in root and 'titles.append(strings.Settings_YourColor)' in root
    assert 'strings.Conversation_MessageDialogRetry, action: retry' in root
    assert 'NagramiX.Browser.UpdateFailed' in root and 'NagramiX.ChatWallpaper.Video' in confirmation
    labels = json.loads((PORT / 'appearance-reset-localization.json').read_text())
    for key, edits in json.loads((PORT / 'native-alert-layout-localization.json').read_text()).items():
        assert edits.keys() <= labels[key].keys()
        labels[key].update(edits)
    for file, key in [('browser-protection', 'NagramiX.Browser.UpdateFailed'), ('chat-wallpaper', 'NagramiX.ChatWallpaper.Video')]:
        labels[key] = json.loads((PORT / (file + '-localization.json')).read_text())[key]
    for key, translations in labels.items():
        assert len(translations) == 71 and all(translations.values())
        if key != 'NagramiX.Appearance.Reset.Failed':
            assert f'strings.nagramiXLocalized("{key}")' in controller + helper
        for code, text in translations.items():
            catalog = source / f'submodules/NagramiXCore/Resources/{code}.lproj/Localizable.strings'
            assert catalog.read_text().splitlines().count(f'"{key}" = {json.dumps(text, ensure_ascii=False)};') == 1

    # Use the same defaults and fields as the checked out Telegram version.
    prefs = source / 'submodules/TelegramUIPreferences/Sources'
    theme = (prefs / 'PresentationThemeSettings.swift').read_text()
    media = (prefs / 'MediaAutoDownloadSettings.swift').read_text()
    energy = block(media, 'public struct EnergyUsageSettings:')
    energy = energy[:energy.index('    public init(from decoder:')] + '}'
    energy = energy[:energy.index('        var length:')] + '        let isCapable = true\n' + energy[energy.index('        return EnergyUsageSettings('):]
    bubbles = block(theme, 'public struct PresentationChatBubbleSettings:')
    bubbles = bubbles[:bubbles.index('    public init(from decoder:')] + '}'
    defaults = block(theme, 'public static var defaultSettings: PresentationThemeSettings')
    assert '.builtin(.dayClassic)' in defaults and 'trigger: .system' in defaults and '.builtin(.night)' in defaults
    assert 'private static let defaultUseSystemFont = true' in theme
    fields = theme[theme.index('    public var theme: PresentationThemeReference\n    public var themePreferredBaseTheme:'):theme.index('    private func wallpaperResources(')]
    models = [energy.replace('Codable, ', ''), bubbles.replace('Codable, ', ''),
              'struct PresentationThemeSettings: Equatable {\n' + fields + 'static let defaultUseSystemFont = true\n' + defaults + '\n}']
    for name in ('StickerSettings', 'MediaDisplaySettings', 'ChatSettings'):
        code = (prefs / (name + '.swift')).read_text()
        models.append(code[code.index('public '):code.index('    public init(from decoder:')].replace('Codable, ', '') + '}')
    kit = source / SIGNALS
    signals = [signal_library(source), (kit / 'Timer.swift').read_text(),
               block((kit / 'Signal_Timing.swift').read_text(), 'public func timeout<T, E>'),
               block((kit / 'Signal_Combine.swift').read_text(), 'public func combineLatest<T1, T2, E>(queue: Queue? = nil, _ s1: Signal<T1, E>, _ s2:')]
    core = source / 'submodules/TelegramCore/Sources'
    assert 'self.id.id._internalGetInt64Value() % 7' in block((core / 'Utils/PeerUtils.swift').read_text(), 'var hasCustomNameColor: Bool')
    assert 'func updateNameColorAndEmoji(nameColor: UpdateNameColor, profileColor: PeerNameColor?, profileBackgroundEmojiId: Int64?)' in (core / 'TelegramEngine/AccountData/TelegramEngineAccountData.swift').read_text()
    wallpapers = (core / 'Wallpapers.swift').read_text()
    wallpaper = block(wallpapers, 'public func resetWallpapersWithResult(')
    for action in ('saveWallpaper', 'installWallpaper', 'uploadWallpaper'):
        assert 'NagramiXAppearanceSync.supersede([.wallpapers]' in block(wallpapers, 'public func ' + action + '(')
    colors = (core / 'TelegramEngine/AccountData/UpdateAccountPeerName.swift').read_text()
    assert 'NagramiXAppearanceSync.supersede([.nameColor, .profileColor]' in block(colors, 'func _internal_updateNameColorAndEmoji(')
    color = colors[colors.index('private final class AccountPeerColorRequestDependencyTag'):colors.index('func _internal_updateNameColorAndEmoji(')]
    sync = block((core / 'NagramiXAppearanceSync.swift').read_text(), 'public final class NagramiXAppearanceSync {')
    # Isolate storage and advance the backoff clock explicitly. Signal timeouts use the real Timer.
    sync = sync.replace('public ', '').replace('SwiftSignalKit.Timer', 'RetryTimer')
    fonts = (source / 'submodules/NagramiXMediaSettings/Sources/NagramiXFontSettings.swift').read_text()
    fonts = fonts.replace('from: .standard', 'from: testDefaults').replace('UserDefaults.standard', 'testDefaults')
    fixture = (Path(__file__).parent / 'tests/NagramiXAppearanceReset.swift').read_text()
    video = (source / 'submodules/NagramiXCore/Sources/NagramiXChatWallpaperSettings.swift').read_text()
    video = video.replace('UserDefaults = .standard', 'UserDefaults = testDefaults')
    video = video.replace('fileManager.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]', 'testFolder')
    assert 'return testFolder' in video
    code = '\n'.join([*signals, fonts, *models, video, fixture, wallpaper.replace('public func', 'func'), color, sync,
                      block(helper, 'enum NagramiXAppearanceReset {')])
    with tempfile.TemporaryDirectory(prefix='nagramix-appearance-') as name:
        for result in execute(swiftc, Path(name), 'AppearanceReset', code):
            print(result['mode'], result['output'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
