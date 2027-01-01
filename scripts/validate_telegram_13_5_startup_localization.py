#!/usr/bin/env python3
"""Check real startup localization routing; UIKit/storage/server packs are IO models."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

from startup_localization import previous_sources
from validate_local_copy_delivery import execute
from validate_onboarding_orbits import validate as validate_orbits
from validate_quick_format import block

ROOT = Path(__file__).resolve().parents[1]
SPLASH = 'submodules/AuthorizationUI/Sources/AuthorizationSequenceSplashController.swift'
SEQUENCE = 'submodules/AuthorizationUI/Sources/AuthorizationSequenceController.swift'
OBJC = 'submodules/RMIntro/Sources/platform/ios/RMIntroViewController.m'
HEADER = 'submodules/RMIntro/PublicHeaders/RMIntro/RMIntroViewController.h'
PHONE = 'submodules/AuthorizationUI/Sources/AuthorizationSequencePhoneEntryControllerNode.swift'


def transition_logo(intro):
    snapshot = block(intro, '- (UIView *)createAnimationSnapshot')
    assert '_glkView.snapshot' not in snapshot and 'snapshotViewAfterScreenUpdates' not in snapshot, 'Legacy intro snapshot'
    assert 'UIImage *current = [_artwork currentArtwork];' in snapshot
    assert 'return [self nagramiXLogoViewWithFrame:_artwork.frame];' in block(snapshot, 'if (current == nil)')
    assert 'snapshot.image = current;' in snapshot and 'return snapshot;' in snapshot
    assert '_artwork = [[NagramiXOrbitView alloc] initWithFrame:CGRectZero];' in block(intro, '- (void)viewDidLoad')
    logo = block(intro, '- (UIImageView *)nagramiXLogoViewWithFrame:')
    assert 'artwork.image = NagramiXOnboardingImage(0);' in logo
    assert 'artwork.contentMode = UIViewContentModeScaleAspectFit;' in logo


def check_onboarding(source, previous):
    intro = (source / OBJC).read_text()
    transition_logo(intro)
    validate_orbits(source, intro)
    try:
        transition_logo(previous)
    except AssertionError as error:
        assert str(error) == 'Legacy intro snapshot'
    else:
        raise AssertionError('Accepted the original Telegram renderer during phone entry')
    assert 'self.controller.createAnimationSnapshot()' in (source / SPLASH).read_text()
    phone = (source / PHONE).read_text()
    assert 'self.view.insertSubview(animationSnapshot, at: 0)' in phone
    assert 'self.animationNode.image = NagramiXOnboardingImage(6)' in phone
    images = (source / OBJC).with_name('NagramiXOnboardingArtwork.m').read_text()
    assert '@"NagramiXOnboardingLogo", @"NagramiXOnboardingPhone"' in images and 'images[index == 6 ? 1 : 0]' in images
    manifest = json.loads((ROOT / 'ios/Resources/Onboarding/manifest.json').read_text())
    for name in ('NagramiXOnboardingLogo.png', 'NagramiXOnboardingPhone.png'):
        resource = source / 'Telegram/Telegram-iOS/Resources/NagramiXOnboarding' / name
        assert hashlib.sha256(resource.read_bytes()).hexdigest() == manifest[name]['sha256'], name


def catalog(path):
    text = path.read_text()
    return {key: json.loads(value) for key, value in re.findall(r'^"(Tour\.[^"]+)" = (".*");$', text, re.MULTILINE)}


def wiring(source, texts=None):
    text = texts or {p: (source / p).read_text() for p in (SPLASH, SEQUENCE, OBJC, HEADER)}
    assert 'localizedStrings:(NSDictionary<NSString *, NSString *> *)localizedStrings' in text[HEADER], 'Missing selected-language bridge'
    assert '_englishStrings' not in text[OBJC] and 'pathForResource:@"en"' not in text[OBJC], 'Hardcoded English tour'
    assert 'strings: self.presentationData.strings)' in text[SEQUENCE], 'Missing selected presentation language'
    assert 'theme: PresentationTheme, strings: PresentationStrings)' in text[SPLASH]
    declaration = re.search(r'- \(instancetype\)initWithBackgroundColor:[^;]+;', text[HEADER]).group(0)
    implementation = re.search(r'- \(instancetype\)initWithBackgroundColor:[^\n]+', text[OBJC]).group(0)
    assert declaration.rstrip(';') == implementation, 'Objective-C declaration/implementation differ'
    selectors = re.findall(r'(\w+):\(', declaration)
    call = next(line for line in text[SPLASH].splitlines() if 'self.controller = RMIntroViewController(' in line)
    labels = re.findall(r'\b(\w+):', call)
    assert selectors == ['initWithBackgroundColor'] + labels[1:] and labels[0] == 'backgroundColor', 'Swift/Objective-C initializer labels differ'
    assert 'title: "Начать общение"' not in text[SPLASH], 'Hardcoded Russian button'
    for member in ['NSString * _Nonnull languageCode;', 'NSDictionary<NSString *, NSString *> * _Nonnull dict;', '_PresentationStringsComponent * _Nonnull primaryComponent;', '_PresentationStringsComponent * _Nullable secondaryComponent;']:
        assert member in (source / 'build-system/GenerateStrings/GenerateStrings.py').read_text(), member
    default = (source / 'submodules/TelegramPresentationData/Sources/DefaultPresentationStrings.swift').read_text()
    assert 'public let defaultPresentationStrings = nagramiXCounterStrings(primaryComponent: PresentationStrings.Component(languageCode: "ru"' in default
    helper = block(text[SPLASH], 'private func nagramiXIntroLocalizedStrings(')
    assert 'Locale.current' not in helper and 'preferredLanguages' not in helper
    return text, helper


def fixture(source):
    text, helper = wiring(source)
    approved = json.loads((ROOT / 'ios/Resources/Onboarding/copy.json').read_text())
    data = {code: catalog(source / f'Telegram/Telegram-iOS/{code}.lproj/Localizable.strings') for code in ('ru', 'en')}
    assert data == approved and all(len(values) == 13 for values in data.values())
    data['languages'] = [row['code'] for row in json.loads((ROOT / 'ios/app_language_localization/languages.json').read_text())['languages']]
    start = text[SPLASH].index('        let localizedStrings = nagramiXIntroLocalizedStrings(strings)')
    end = text[SPLASH].index('        self.startButton.accessibilityIdentifier', start)
    actual_wiring = text[SPLASH][start:end].replace('nagramiXIntroLocalizedStrings(strings)', 'nagramiXIntroLocalizedStrings(strings, bundle: bundle)')
    result = (ROOT / 'scripts/tests/NagramiXStartupLocalization.swift').read_text()
    result = result.replace('// TEST_DATA', json.dumps(data, ensure_ascii=False)).replace('// RESOLVER', helper)
    result = result.replace('// WIRING', actual_wiring).replace('// ACTIVATION_READ', block(text[SPLASH], '    private func activateDefaultLocalization()'))
    for marker, field in [('// HEADLINES', '_headlines'), ('// DESCRIPTIONS', '_descriptions')]:
        match = re.search(re.escape(field) + r' = @\[([^;]+)\];', text[OBJC]); assert match
        keys = re.findall(r'localizedStrings\[@"(Tour\.[^"]+)"\]', match.group(1)); assert len(keys) == 6
        result = result.replace(marker, '[' + ', '.join('localizedStrings["' + key + '"]!' for key in keys) + ']')
    return result


def validate(source, swiftc):
    from validate_startup_write_retry import validate as validate_startup_write_retry
    validate_startup_write_retry(source, swiftc)
    before = previous_sources(source)
    check_onboarding(source, before[OBJC].decode())
    current = (source / SPLASH).read_text()
    for marker in ('    private func activateDefaultLocalization()', '    private func activateLocalization(_ code: String)'):
        assert block(before[SPLASH].decode(), marker) == block(current, marker), 'Saved language activation/persistence changed'
    try:
        wiring(source, {p: value.decode() for p, value in before.items()})
    except AssertionError:
        rejected_original = True
    else:
        raise AssertionError('The exact mixed-language #267 source was accepted')
    with tempfile.TemporaryDirectory(prefix='startup-localization-13-5-') as name:
        folder = Path(name)
        old_config = os.environ.get('XDG_CONFIG_HOME')
        os.environ['XDG_CONFIG_HOME'] = str(folder / 'preferences')
        try:
            code = fixture(source)
            results = execute(swiftc, folder, 'StartupLocalization', code)
            for label, old, new, diagnostic in [
                ('LostSelectedLanguage', 'localized(strings.primaryComponent, key: key)', 'localized(defaultPresentationStrings.primaryComponent, key: key)', 'saved English uses bundled product copy'),
                ('RussianOnlyButton', 'title: localizedStrings["Tour.StartButton"]!', 'title: "Начать общение"', 'saved English language controls the start button'),
            ]:
                broken = code.replace(old, new); assert broken != code
                results += execute(swiftc, folder, label, broken, diagnostic)
        finally:
            if old_config is None:
                os.environ.pop('XDG_CONFIG_HOME', None)
            else:
                os.environ['XDG_CONFIG_HOME'] = old_config
    report = {'runs': results, 'exact_267_source_rejected': rejected_original, 'saved_activation_body_unchanged': True,
              'onboarding_logo_and_phone_verified': True, 'legacy_snapshot_rejected': True,
              'source_paths': 4, 'scope': 'Actual catalog resolver/init/caller/VoiceOver/activation read; real Foundation bundle IO and RU/EN product copy. Other server packs, AccountManager and UIKit are bounded models; full Apple SDK/iPhone pending.'}
    print('startup localization', json.dumps(report), flush=True)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True, type=Path)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    result = validate(args.source, args.swiftc)
    if args.report:
        args.report.write_text(json.dumps(result, indent=2) + '\n')
