"""Exercise the restored 1.0.7 privacy switch against the Telegram 13.5 port."""
import os
import re
import subprocess
from pathlib import Path

from validate_free_content import run_swift
from validate_local_copy_delivery import execute, run
from validate_quick_format import block

ROOT = Path(__file__).resolve().parents[1]


def check_story_imports(source, swiftc, work):
    story = source / 'submodules/TelegramUI/Components/Stories/StoryContainerScreen'
    assert '"//submodules/NagramiXMediaSettings:NagramiXMediaSettings"' in (story / 'BUILD').read_text()
    expressions = {
        'StoryItemContentComponent.swift': r'captureProtected: (NagramiXPrivacySettings[^\n]+),',
        'StoryItemSetContainerComponent.swift': r'forName: (NagramiXPrivacySettings\.changedNotification),',
    }
    for name, pattern in expressions.items():
        text = (story / 'Sources' / name).read_text()
        imports = '\n'.join(line for line in text.splitlines() if line in ('import Foundation', 'import NagramiXMediaSettings'))
        expression = re.search(pattern, text).group(1).replace('component.item.isForwardingDisabled', 'true')
        probe = work / name
        probe.write_text(imports + '\nfunc checkStoryPrivacyImport() { let _ = ' + expression + ' }\n')
        command = [swiftc, '-typecheck', '-warnings-as-errors', '-I', work / 'modules',
                   '-module-cache-path', work / 'cache', probe]
        for flags in ([], ['-O']):
            run([*command, *flags])
        probe.write_text(probe.read_text().replace('import NagramiXMediaSettings\n', ''))
        rejected = subprocess.run(list(map(str, command)), capture_output=True, text=True)
        assert rejected.returncode != 0 and "cannot find 'NagramiXPrivacySettings' in scope" in rejected.stderr, name
        print(name, 'direct module import checked, original compiler error reproduced', flush=True)


def check_free_content(source, swiftc, work):
    privacy = source / 'submodules/NagramiXMediaSettings/Sources/NagramiXPrivacySettings.swift'
    read_mode = source / 'submodules/NagramiXMediaSettings/Sources/NagramiXReadModeSettings.swift'
    helper = (source / 'submodules/Display/Source/NagramiXCaptureProtection.swift').read_text()
    policy = (source / 'submodules/TelegramCore/Sources/Utils/NagramiXCaptureProtectionPolicy.swift').read_text()
    engine = (source / 'submodules/TelegramCore/Sources/TelegramEngine/Messages/TelegramEngineMessages.swift').read_text()
    method = block(engine, 'public func addSecretChatMessageScreenshot(')
    ui = (source / 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift').read_text()
    assert ui.count('.privacyToggle(.screenshotBypass, privacy[.screenshotBypass])') == 1
    assert 'case .screenshotBypass: return 154' in ui and 'case .screenshotBypass: return 498' in ui
    story = source / 'submodules/TelegramUI/Components/Stories/StoryContainerScreen/Sources'
    image = (story / 'StoryItemImageView.swift').read_text()
    protection = block(image, 'private func updateImage(')
    assert 'NagramiXPrivacySettings.current.requiresScreenshotProtection(isCaptureProtected, allowsBypass: true)' in protection
    observer = block(image, 'self.nagramiXCaptureObserver = NotificationCenter.default.addObserver(')
    assert 'NagramiXPrivacySettings.changedNotification' in observer and 'self.nagramiXCaptureUpdate?()' in observer
    assert 'if nagramiXIsCaptureProtected {' in image
    assert 'nagramiXAllowsScreenshotBypass: true,' in (story / 'StoryItemContentComponent.swift').read_text()
    fixtures = ROOT / 'scripts/tests'
    fixture = (fixtures / 'NagramiXScreenshotBypassTests.swift').read_text()
    # The final 1.0.7 policy also permits capture of available temporary media.
    fixture = fixture.replace('mask == 0', 'mask & 12 == 0')
    privacy_switch = r'case let \.privacyToggle\(option, _\):\s+switch option \{(.*?)\n\s+\}'
    settings_methods = (
        ('productionPrivacyStableId', 'var stableId: Int32 {'),
        ('productionPrivacyPosition', 'func position(_ entry: NagramiXSettingsEntry) -> Int32 {'),
    )
    ui_methods = []
    for name, declaration in settings_methods:
        body, = re.findall(privacy_switch, block(ui, declaration), re.S)
        ui_methods.append('func ' + name + '(_ option: NagramiXPrivacySettings.Option) -> Int32 { switch option {' + body + '\n} }')
    ui_code = '\n'.join(ui_methods)
    capture_policy = block(policy, 'public func nagramiXShouldNotifyScreenCapture(')
    capture_policy += '\n' + block(policy, 'public extension Message {')
    code = '\n'.join([privacy.read_text(), read_mode.read_text(),
        '\n'.join(line for line in helper.splitlines() if not line.startswith('import ')),
        capture_policy,
        'final class ProductionScreenshotEngine { let account: ScreenshotAccount\ninit(account: ScreenshotAccount) { self.account = account }\n' + method + '\n}',
        ui_code, fixture])
    old_config = os.environ.get('XDG_CONFIG_HOME')
    os.environ['XDG_CONFIG_HOME'] = str(work / 'capture-prefs')
    try:
        for result in execute(swiftc, work, 'RestoredFreeContentCapture', code):
            print(result['mode'], result['output'], flush=True)
    finally:
        if old_config is None:
            os.environ.pop('XDG_CONFIG_HOME', None)
        else:
            os.environ['XDG_CONFIG_HOME'] = old_config
    peer_utils = (source / 'submodules/TelegramCore/Sources/Utils/PeerUtils.swift').read_text()
    rule_matching = 'extension RestrictionRule {\n' + block(peer_utils, 'func appliesTo(platform:') + '\n}'
    for result in run_swift(source, swiftc, work, extra_source=rule_matching):
        print(result, flush=True)
    check_story_imports(source, swiftc, work)
