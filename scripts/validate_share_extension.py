#!/usr/bin/env python3
"""Verify the native Share target and prepare the isolated Share IPA."""
import argparse
from pathlib import Path
import plistlib
import struct
import subprocess
import tempfile


SUPPORTED_TYPES = ('public.text', 'public.url', 'public.image', 'public.movie', 'public.file-url', 'public.data')
APPLICATION_BUNDLE_ID = 'com.nagramix.ios'
SHARING_GROUP_KEY = 'NagramiXSystemShareGroup'
SHARING_URL_SCHEME = 'nagramix-sharing'


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def check_share_info(info):
    require(info.get('CFBundleDisplayName') == 'NagramiX' and info.get('CFBundleName') == 'NagramiX',
            'Share extension must be named NagramiX')
    extension = info.get('NSExtension', {})
    require(extension.get('NSExtensionPointIdentifier') == 'com.apple.share-services'
            and extension.get('NSExtensionPrincipalClass') == 'ShareRootController',
            'Missing native Share extension registration')
    rule = extension.get('NSExtensionAttributes', {}).get('NSExtensionActivationRule', '')
    require(isinstance(rule, str) and rule.startswith('SUBQUERY (')
            and all(f'UTI-CONFORMS-TO "{kind}"' in rule for kind in SUPPORTED_TYPES),
            'Share extension is missing Telegram’s content activation rule')


def verify_signing_metadata(app, extension_name, group):
    for bundle in (app, app / 'PlugIns' / extension_name):
        result = subprocess.run(['/usr/bin/codesign', '--display', '--entitlements', '-', '--xml', str(bundle)],
                                check=True, capture_output=True)
        groups = plistlib.loads(result.stdout).get('com.apple.security.application-groups', [])
        require(group in groups, f'{bundle.name} must declare the same App Group before re-signing')


def prepare_package(app, mode, signing_source=None):
    extensions = sorted(app.rglob('*.appex'))
    info = plistlib.loads((app / 'Info.plist').read_bytes())
    bundle_id = info.get('CFBundleIdentifier', '')
    if mode == 'standalone':
        require(bundle_id == APPLICATION_BUNDLE_ID, f'Standalone package must use bundle ID {APPLICATION_BUNDLE_ID}')
        require(not extensions and info.get('NagramiXStandaloneStorage') is True,
                'Standalone package must use standalone storage and contain no extensions')
        return

    require(len(extensions) == 1 and extensions[0].is_dir() and extensions[0].parent == app / 'PlugIns',
            'The sharing package must embed exactly one Share extension in PlugIns')
    require(bundle_id == f'{APPLICATION_BUNDLE_ID}.sharing' and info.get('NagramiXStandaloneStorage') is False,
            'The sharing package requires a distinct bundle ID and shared app storage')
    url_types = info.get('CFBundleURLTypes', [])
    require(any(SHARING_URL_SCHEME in url_type.get('CFBundleURLSchemes', []) for url_type in url_types),
            'The sharing package must register its own app handoff URL scheme')
    group = f'group.{bundle_id}'
    if signing_source is not None:
        verify_signing_metadata(signing_source, extensions[0].name, group)
    path = extensions[0] / 'Info.plist'
    share = plistlib.loads(path.read_bytes())
    check_share_info(share)
    require(share.get('CFBundleIdentifier') == f'{bundle_id}.Share'
            and share.get('CFBundlePackageType') == 'XPC!'
            and share.get('CFBundleVersion') == info.get('CFBundleVersion')
            and share.get('MinimumOSVersion') == info.get('MinimumOSVersion'),
            'Share extension bundle, build and deployment target must match its containing app')
    program = share.get('CFBundleExecutable', '')
    require(bool(program) and Path(program).name == program, 'Share extension executable name is invalid')
    with (extensions[0] / program).open('rb') as binary:
        require(binary.read(8) == struct.pack('<II', 0xFEEDFACF, 0x0100000C),
                'Share extension executable must be ARM64 for iPhone')
    share['CFBundleShortVersionString'] = info['CFBundleShortVersionString']
    share[SHARING_GROUP_KEY] = group
    info[SHARING_GROUP_KEY] = group
    path.write_bytes(plistlib.dumps(share, fmt=plistlib.FMT_BINARY))
    (app / 'Info.plist').write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_BINARY))


def check_runtime(source, swiftc):
    from validate_local_copy_delivery import execute, run
    from validate_quick_format import block

    settings = source / 'submodules/NagramiXMediaSettings/Sources/NagramiXMediaSettings.swift'
    passcode = source / 'submodules/PasscodeCore/Sources/Passcode.swift'
    paths = [settings, passcode, source / 'Telegram/Share/ShareRootController.swift',
             source / 'submodules/TelegramUI/Components/ShareExtensionContext/Sources/ShareExtensionContext.swift',
             source / 'submodules/TelegramUI/Sources/AppDelegate.swift']
    run([swiftc, '-frontend', '-parse', *paths])
    passcode_code = passcode.read_text()
    fixture = (Path(__file__).with_name('tests') / 'NagramiXSystemShareGroup.swift').read_text()
    fixture = fixture.replace('// SHARE_GROUP', block(settings.read_text(), 'public struct NagramiXSystemShareGroup'))
    fixture = fixture.replace('// PASSCODE_CONFIGURATION', block(passcode_code, 'public struct PasscodeConfiguration'))
    # Exercise the iOS private-group check even in a macOS host test.
    fixture = fixture.replace('// PASSCODE_ENVIRONMENT', block(passcode_code, 'public final class PasscodeEnvironment')
                              .replace('#if !os(macOS)', '#if true'))
    with tempfile.TemporaryDirectory(prefix='nagramix-share-resigning-') as name:
        for result in execute(swiftc, Path(name), 'NagramiXSystemShareGroup', fixture):
            print(result['mode'], result['output'])


def check_source(source, swiftc=None):
    from album_editor import verify_stage_outputs
    verify_stage_outputs(source, 'system-share-extension')
    verify_stage_outputs(source, 'system-share-resigning')
    verify_stage_outputs(source, 'system-share-handoff')
    build = (source / 'Telegram/BUILD').read_text()

    def rule(name):
        return build.split(f'    name = "{name}",\n', 1)[1].split('\n)\n', 1)[0]

    def plist(name):
        text = rule(name).split('"""', 2)[1]
        return plistlib.loads(('<plist version="1.0"><dict>' + text + '</dict></plist>').encode())

    check_share_info(plist('ShareInfoPlist'))
    assert rule('nagramiXShareExtension').count('build_setting_default = False') == 1
    assert '":disableExtensions": "True"' in rule('nagramiXShareOnlySetting')
    assert '":nagramiXShareExtension": "True"' in rule('nagramiXShareOnlySetting')
    assert '":nagramiXShareOnlySetting": [":ShareExtension"],' in build
    assert '":disableExtensionsSetting": [],' in build
    assert plist('ShareExtensionEntitlements')['com.apple.security.application-groups'] == ['group.{telegram_bundle_id}']
    app_groups = build.split('app_groups_fragment = """', 1)[1].split('"""', 1)[0]
    assert 'group.{telegram_bundle_id}' in app_groups and 'app_groups_fragment,' in rule('TelegramEntitlements')
    target = rule('ShareExtension')
    assert '":ShareInfoPlist"' in target and '":AppNameInfoPlist"' not in target
    assert '"@build_configuration//provisioning:Share.mobileprovision"' in target
    assert '"//submodules/NagramiXMediaSettings:NagramiXMediaSettings"' in rule('ShareExtensionLib')
    url_types = rule('UrlTypesInfoPlist')
    assert '{app_specific_scheme}' in url_types
    assert 'format(telegram_app_specific_url_scheme)' in url_types
    root = (source / 'Telegram/Share/ShareRootController.swift').read_text()
    assert 'NagramiXSystemShareGroup.resolve(baseAppBundleId: baseAppBundleId)' in root
    assert 'appGroupIdentifier: shareGroup.identifier' in root and 'appGroupPath: appGroupUrl.path' in root
    assert 'appSpecificScheme: buildConfig.appSpecificUrlScheme' in root
    assert 'rootPathForBasePath(appGroupUrl.path)' in root
    assert '.cancelRequest(withError:' in root and 'try! PasscodeEnvironment' not in root
    app = (source / 'submodules/TelegramUI/Sources/AppDelegate.swift').read_text()
    assert 'guard standalone else { return try shared() }' in app
    assert 'NagramiXSystemShareGroup.resolve(baseAppBundleId: baseAppBundleId)' in app
    assert 'privateBundleIdentifier: baseAppBundleId' in app
    share = (source / 'submodules/TelegramUI/Components/ShareExtensionContext/Sources/ShareExtensionContext.swift').read_text()
    assert r'self.openUrl("\(self.initializationData.appSpecificScheme)://shareStory?session=\(sessionId)")' in share
    assert 'appSpecificScheme: self.initializationData.appSpecificScheme' in share
    if swiftc is not None:
        check_runtime(source, swiftc)
    print('Share target, system registration, shared container and standalone packaging contract verified')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument('--source', type=Path)
    operation.add_argument('--prepare-package', type=Path)
    parser.add_argument('--mode', choices=('standalone', 'sharing'), default='standalone')
    parser.add_argument('--signing-source', type=Path)
    parser.add_argument('--swiftc', type=Path)
    args = parser.parse_args()
    if args.source:
        check_source(args.source, args.swiftc)
    else:
        prepare_package(args.prepare_package, args.mode, args.signing_source)


if __name__ == '__main__':
    main()
