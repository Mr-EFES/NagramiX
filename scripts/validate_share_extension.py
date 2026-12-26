#!/usr/bin/env python3
"""Verify the native Share target and prepare the isolated Share IPA."""
import argparse
from pathlib import Path
import plistlib
import struct


SUPPORTED_TYPES = ('public.text', 'public.url', 'public.image', 'public.movie', 'public.file-url', 'public.data')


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


def prepare_package(app, mode):
    extensions = sorted(app.rglob('*.appex'))
    info = plistlib.loads((app / 'Info.plist').read_bytes())
    if mode == 'standalone':
        require(not extensions and info.get('NagramiXStandaloneStorage') is True,
                'Standalone package must use standalone storage and contain no extensions')
        return

    require(len(extensions) == 1 and extensions[0].is_dir() and extensions[0].parent == app / 'PlugIns',
            'The sharing package must embed exactly one Share extension in PlugIns')
    bundle_id = info.get('CFBundleIdentifier', '')
    require(bundle_id == 'com.nagramix.ios.sharing' and info.get('NagramiXStandaloneStorage') is False,
            'The sharing package requires a distinct bundle ID and shared app storage')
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
    path.write_bytes(plistlib.dumps(share, fmt=plistlib.FMT_BINARY))


def check_source(source):
    from album_editor import verify_stage_outputs
    verify_stage_outputs(source, 'system-share-extension')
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
    root = (source / 'Telegram/Share/ShareRootController.swift').read_text()
    assert r'let appGroupName = "group.\(baseAppBundleId)"' in root
    assert 'appGroupUrl.path + "/telegram-data"' in root
    assert '.cancelRequest(withError:' in root and 'try! PasscodeEnvironment' not in root
    app = (source / 'submodules/TelegramUI/Sources/AppDelegate.swift').read_text()
    assert 'guard standalone else { return try shared() }' in app
    print('Share target, system registration, shared container and standalone packaging contract verified')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument('--source', type=Path)
    operation.add_argument('--prepare-package', type=Path)
    parser.add_argument('--mode', choices=('standalone', 'sharing'), default='standalone')
    args = parser.parse_args()
    if args.source:
        check_source(args.source)
    else:
        prepare_package(args.prepare_package, args.mode)


if __name__ == '__main__':
    main()
