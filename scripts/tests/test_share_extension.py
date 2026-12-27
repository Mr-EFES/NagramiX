import plistlib
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from validate_share_extension import SHARING_GROUP_KEY, SHARING_URL_SCHEME, SUPPORTED_TYPES, prepare_package


class ShareExtensionTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.app = Path(work.name) / 'NagramiX.app'
        self.extension = self.app / 'PlugIns' / 'ShareExtension.appex'
        self.app.mkdir()
        self.info = {
            'CFBundleIdentifier': 'com.nagramix.ios',
            'CFBundleVersion': '333',
            'CFBundleShortVersionString': '1.3.7',
            'MinimumOSVersion': '15.0',
            'NagramiXStandaloneStorage': True,
        }
        self.write_info(self.app, self.info)

    def write_info(self, bundle, info):
        (bundle / 'Info.plist').write_bytes(plistlib.dumps(info))

    def share_package(self):
        self.extension.mkdir(parents=True)
        self.info['CFBundleURLTypes'] = [{'CFBundleURLSchemes': ['telegram', SHARING_URL_SCHEME]}]
        self.write_info(self.app, self.info)
        self.share = {
            **self.info,
            'CFBundleIdentifier': self.info['CFBundleIdentifier'] + '.Share',
            'CFBundleDisplayName': 'NagramiX',
            'CFBundleName': 'NagramiX',
            'CFBundleExecutable': 'ShareExtension',
            'CFBundlePackageType': 'XPC!',
            'CFBundleShortVersionString': '13.5',
            'NSExtension': {
                'NSExtensionPointIdentifier': 'com.apple.share-services',
                'NSExtensionPrincipalClass': 'ShareRootController',
                'NSExtensionAttributes': {'NSExtensionActivationRule': 'SUBQUERY (' + ' OR '.join(
                    f'UTI-CONFORMS-TO "{kind}"' for kind in SUPPORTED_TYPES) + ')'},
            },
        }
        del self.share['NagramiXStandaloneStorage']
        del self.share['CFBundleURLTypes']
        self.write_info(self.extension, self.share)
        (self.extension / 'ShareExtension').write_bytes(struct.pack('<II', 0xFEEDFACF, 0x0100000C))

    def test_standalone_keeps_no_extensions(self):
        prepare_package(self.app, 'standalone')
        self.extension.mkdir(parents=True)
        with self.assertRaisesRegex(SystemExit, 'contain no extensions'):
            prepare_package(self.app, 'standalone')

    def test_standalone_rejects_the_separate_sharing_bundle_id(self):
        self.write_info(self.app, {**self.info, 'CFBundleIdentifier': 'com.nagramix.ios.sharing'})
        with self.assertRaisesRegex(SystemExit, r'IPA must use bundle ID com\.nagramix\.ios$'):
            prepare_package(self.app, 'standalone')

    def test_share_package_aligns_version_and_keeps_parent_identity(self):
        self.share_package()
        prepare_package(self.app, 'sharing')
        result = plistlib.loads((self.extension / 'Info.plist').read_bytes())
        group = 'group.com.nagramix.ios'
        self.assertEqual(result, {**self.share, 'CFBundleShortVersionString': '1.3.7', SHARING_GROUP_KEY: group})
        self.assertEqual(plistlib.loads((self.app / 'Info.plist').read_bytes()),
                         {**self.info, SHARING_GROUP_KEY: group})

    def test_sharing_artifact_requires_entitlements_in_both_executables(self):
        self.share_package()
        group = 'group.com.nagramix.ios'

        def codesign(command, **_):
            self.assertEqual(command[:5], ['/usr/bin/codesign', '--display', '--entitlements', '-', '--xml'])
            self.assertIn(Path(command[5]), (self.app, self.extension))
            groups = [group] if Path(command[5]) == self.app else []
            return subprocess.CompletedProcess(command, 0,
                                               plistlib.dumps({'com.apple.security.application-groups': groups}))

        with mock.patch('validate_share_extension.subprocess.run', side_effect=codesign):
            with self.assertRaisesRegex(SystemExit, 'must declare the same App Group'):
                prepare_package(self.app, 'sharing', signing_source=self.app)

    def test_normal_build_includes_share_with_the_standard_artifact_name(self):
        workflow = (Path(__file__).resolve().parents[2] / '.github/workflows/build-unsigned-ipa.yml').read_text()
        setting = workflow.split('      include_share_extension:\n', 1)[1].split('      extended_patch_tests:', 1)[0]
        self.assertIn('        default: true\n', setting)
        self.assertIn('INCLUDE_SHARE_EXTENSION: ${{ inputs.include_share_extension }}', workflow)
        self.assertIn('test "$bundle_id" = com.nagramix.ios', workflow)
        self.assertIn('NAGRAMIX_ARTIFACT_STEM=NagramiX-${NAGRAMIX_VERSION}', workflow)
        self.assertNotIn('.bundle_id +=', workflow)
        self.assertNotIn('artifact_stem+=', workflow)

    def test_share_requires_exactly_one_embedded_extension(self):
        with self.assertRaisesRegex(SystemExit, 'exactly one'):
            prepare_package(self.app, 'sharing')
        self.share_package()
        (self.extension.parent / 'Notification.appex').mkdir()
        with self.assertRaisesRegex(SystemExit, 'exactly one'):
            prepare_package(self.app, 'sharing')

    def test_share_keeps_the_app_identity_and_local_storage_fallback(self):
        self.share_package()
        for key, wrong in [('CFBundleIdentifier', 'com.nagramix.ios.sharing'), ('NagramiXStandaloneStorage', False)]:
            with self.subTest(key=key):
                self.write_info(self.app, {**self.info, key: wrong})
                with self.assertRaisesRegex(SystemExit, 'bundle ID|local storage fallback'):
                    prepare_package(self.app, 'sharing')

    def test_share_must_have_matching_identifier_and_build(self):
        self.share_package()
        for key, wrong in [('CFBundleIdentifier', 'com.nagramix.ios.sharing.Share'), ('CFBundleVersion', '332')]:
            with self.subTest(key=key):
                self.write_info(self.extension, {**self.share, key: wrong})
                with self.assertRaisesRegex(SystemExit, 'must match'):
                    prepare_package(self.app, 'sharing')

    def test_share_handoff_requires_the_app_specific_url_scheme(self):
        self.share_package()
        self.info['CFBundleURLTypes'] = [{'CFBundleURLSchemes': ['telegram', 'tg']}]
        self.write_info(self.app, self.info)
        with self.assertRaisesRegex(SystemExit, 'its own app handoff URL scheme'):
            prepare_package(self.app, 'sharing')

    def test_share_must_register_with_ios_for_supported_content(self):
        self.share_package()
        self.share['NSExtension']['NSExtensionAttributes']['NSExtensionActivationRule'] = 'FALSEPREDICATE'
        self.write_info(self.extension, self.share)
        with self.assertRaisesRegex(SystemExit, 'content activation'):
            prepare_package(self.app, 'sharing')
