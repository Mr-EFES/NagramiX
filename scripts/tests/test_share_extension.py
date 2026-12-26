import plistlib
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from validate_share_extension import SUPPORTED_TYPES, prepare_package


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
        self.info['CFBundleIdentifier'] += '.sharing'
        self.info['NagramiXStandaloneStorage'] = False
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
        self.write_info(self.extension, self.share)
        (self.extension / 'ShareExtension').write_bytes(struct.pack('<II', 0xFEEDFACF, 0x0100000C))

    def test_standalone_keeps_no_extensions(self):
        prepare_package(self.app, 'standalone')
        self.extension.mkdir(parents=True)
        with self.assertRaisesRegex(SystemExit, 'contain no extensions'):
            prepare_package(self.app, 'standalone')

    def test_share_package_aligns_version_and_keeps_parent_identity(self):
        self.share_package()
        prepare_package(self.app, 'sharing')
        result = plistlib.loads((self.extension / 'Info.plist').read_bytes())
        self.assertEqual(result, {**self.share, 'CFBundleShortVersionString': '1.3.7'})
        self.assertEqual(plistlib.loads((self.app / 'Info.plist').read_bytes()), self.info)

    def test_share_requires_exactly_one_embedded_extension(self):
        with self.assertRaisesRegex(SystemExit, 'exactly one'):
            prepare_package(self.app, 'sharing')
        self.share_package()
        (self.extension.parent / 'Notification.appex').mkdir()
        with self.assertRaisesRegex(SystemExit, 'exactly one'):
            prepare_package(self.app, 'sharing')

    def test_share_requires_its_own_shared_storage(self):
        self.share_package()
        for key, wrong in [('CFBundleIdentifier', 'com.nagramix.ios'), ('NagramiXStandaloneStorage', True)]:
            with self.subTest(key=key):
                self.write_info(self.app, {**self.info, key: wrong})
                with self.assertRaisesRegex(SystemExit, 'shared app storage'):
                    prepare_package(self.app, 'sharing')

    def test_share_must_have_matching_identifier_and_build(self):
        self.share_package()
        for key, wrong in [('CFBundleIdentifier', 'com.nagramix.ios.Share'), ('CFBundleVersion', '332')]:
            with self.subTest(key=key):
                self.write_info(self.extension, {**self.share, key: wrong})
                with self.assertRaisesRegex(SystemExit, 'must match'):
                    prepare_package(self.app, 'sharing')

    def test_share_must_register_with_ios_for_supported_content(self):
        self.share_package()
        self.share['NSExtension']['NSExtensionAttributes']['NSExtensionActivationRule'] = 'FALSEPREDICATE'
        self.write_info(self.extension, self.share)
        with self.assertRaisesRegex(SystemExit, 'content activation'):
            prepare_package(self.app, 'sharing')
