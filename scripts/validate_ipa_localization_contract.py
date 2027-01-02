#!/usr/bin/env python3
"""Regression checks for exact old/new IPA localization catalogs."""
import io
import hashlib
import json
from pathlib import Path
import plistlib
import unittest
from unittest import mock
import zipfile

from validate_app_language_localization import strings
from validate_unsigned_ipa import (
    PIN_135, PROXY_TIMEOUT_TITLE, PUBLISHED_100_SOURCE, RETIRED_135_SETTINGS,
    expected_nagramix_catalogs, validate_catalog_resources, validate_settings_localizations,
)
from late_source_stages import LATE_SOURCE_STAGES
from release_version import parse_release_version

ROOT = Path(__file__).resolve().parents[1]
PREFIX = 'Payload/Telegram.app/'
RESOURCE = PREFIX + 'Frameworks/TelegramUIFramework.framework/NagramiXLocalization.bundle/'


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        overlay = ROOT / 'ios'
        plan = json.loads((overlay / 'upstream_13_2_release_post_patches.json').read_text())
        cls.current = {}
        cls.previous = {}
        for name in plan['outputs']:
            if name.startswith('submodules/NagramiXCore/Resources/') and name.endswith('.lproj/Localizable.strings'):
                code = Path(name).parent.name.removesuffix('.lproj')
                cls.current[code] = strings(overlay / plan['replacements'][name])
                cls.previous[code] = strings(overlay / plan['previous'][name])
        cls.wide_plan = json.loads((overlay / 'wide_tab_bar_setting_patches.json').read_text())
        cls.latest = {}
        for name, snapshot in cls.wide_plan['replacements'].items():
            if name.startswith('submodules/NagramiXCore/Resources/') and name.endswith('.lproj/Localizable.strings'):
                code = Path(name).parent.name.removesuffix('.lproj')
                cls.latest[code] = strings(overlay / snapshot)
        cls.round_plan = json.loads((overlay / 'round_video_editor_patches.json').read_text())
        cls.round_video = {}
        for name, snapshot in cls.round_plan['replacements'].items():
            if name.startswith('submodules/NagramiXCore/Resources/') and name.endswith('.lproj/Localizable.strings'):
                code = Path(name).parent.name.removesuffix('.lproj')
                cls.round_video[code] = strings(overlay / snapshot)

        cls.premium_plan = json.loads((overlay / 'hide_premium_offers_patches.json').read_text())
        cls.consent_plan = json.loads((overlay / 'content_interaction_consent_patches.json').read_text())
        cls.next_catalogs = {}
        for name, snapshot in cls.consent_plan['replacements'].items():
            if name.startswith('submodules/NagramiXCore/Resources/') and name.endswith('.lproj/Localizable.strings'):
                code = Path(name).parent.name.removesuffix('.lproj')
                cls.next_catalogs[code] = strings(overlay / snapshot)

        # Derive the final source independently of the package expectation
        # builder. A later label-only stage must not be lost at the same count.
        cls.final_snapshots = {}
        for stage in LATE_SOURCE_STAGES:
            stage_plan = json.loads((overlay / (stage + '_patches.json')).read_text())
            if stage == 'tab_visibility_sync':
                cls.release098_snapshots = dict(cls.final_snapshots)
            for name, snapshot in stage_plan['replacements'].items():
                if name.startswith('submodules/NagramiXCore/Resources/') and name.endswith('.lproj/Localizable.strings'):
                    code = Path(name).parent.name.removesuffix('.lproj')
                    cls.final_snapshots[code] = (overlay / snapshot, stage_plan['outputs'][name])
            if stage == 'wide_portal_api':
                cls.published_snapshots = dict(cls.final_snapshots)
            if stage == 'tab_visibility_sync':
                cls.tab_snapshots = dict(cls.final_snapshots)
            if stage == 'proxy_timeout_sheet':
                cls.timeout_catalogs = {code: strings(path) for code, (path, _) in cls.final_snapshots.items()}
            if stage == 'doh_alert_message':
                cls.doh_catalogs = {code: strings(path) for code, (path, _) in cls.final_snapshots.items()}
            if stage == 'edit_history_revision_actions':
                cls.history_catalogs = {code: strings(path) for code, (path, _) in cls.final_snapshots.items()}
        cls.bulk_catalogs = {code: strings(path) for code, (path, _) in cls.final_snapshots.items()}
        cls.tab_catalogs = {code: strings(path) for code, (path, _) in cls.tab_snapshots.items()}
        cls.final_snapshots = cls.release098_snapshots
        cls.final_catalogs = {code: strings(path) for code, (path, _) in cls.final_snapshots.items()}
        cls.published_catalogs = {code: strings(path) for code, (path, _) in cls.published_snapshots.items()}

    def archive(self, catalogs, change=None, extra=None):
        target = io.BytesIO()
        with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as archive:
            for code, original in catalogs.items():
                values = dict(original)
                if change and not change(code, values):
                    continue
                archive.writestr(RESOURCE + code + '.lproj/Localizable.strings', plistlib.dumps(values, fmt=plistlib.FMT_BINARY))
            if extra:
                for code, values in extra.items():
                    archive.writestr(RESOURCE + code + '.lproj/Localizable.strings', plistlib.dumps(values, fmt=plistlib.FMT_BINARY))
        target.seek(0)
        return zipfile.ZipFile(target)

    def test_current_exact_71_by_629(self):
        self.assertEqual(len(self.current), 71)
        self.assertTrue(all(len(values) == 629 for values in self.current.values()))
        with self.archive(self.current) as archive:
            self.assertEqual(validate_settings_localizations(archive, PREFIX, '0.8.9'), 71)

    def test_old_published_contract_still_supported(self):
        self.assertTrue(all(len(values) == 613 for values in self.previous.values()))
        with self.archive(self.previous) as archive:
            self.assertEqual(validate_settings_localizations(archive, PREFIX, '0.8.8'), 71)

    def test_old_catalog_rejected_for_new_release(self):
        with self.archive(self.previous) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.8.9')

    def test_missing_language_rejected(self):
        with self.archive(self.current, lambda code, values: code != 'de') as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.8.9')

    def test_modified_translation_rejected(self):
        def change(code, values):
            if code == 'ru':
                values['NagramiX.Settings.Page.Other'] = 'changed'
            return True
        with self.archive(self.current, change) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.8.9')

    def test_new_debug_key_missing_rejected(self):
        def change(code, values):
            if code == 'en':
                del values['NagramiX.Debug.Remove Downloaded Models']
            return True
        with self.archive(self.current, change) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.8.9')

    def test_090_exact_71_by_630(self):
        self.assertEqual(len(self.latest), 71)
        self.assertTrue(all(len(values) == 630 for values in self.latest.values()))
        self.assertEqual(expected_nagramix_catalogs('0.9.0'), self.latest)
        with self.archive(self.latest) as archive:
            self.assertEqual(validate_settings_localizations(archive, PREFIX, '0.9.0'), 71)

    def test_published_091_keeps_630_contract(self):
        with self.archive(self.latest) as archive:
            self.assertEqual(validate_settings_localizations(archive, PREFIX, '0.9.1'), 71)

    def test_092_exact_71_by_635(self):
        self.assertEqual(len(self.next_catalogs), 71)
        self.assertTrue(all(len(values) == 635 for values in self.next_catalogs.values()))
        self.assertEqual(expected_nagramix_catalogs('0.9.2'), self.next_catalogs)
        with self.archive(self.next_catalogs) as archive:
            self.assertEqual(validate_settings_localizations(archive, PREFIX, '0.9.2'), 71)

    def test_pre_fonts_version_keeps_635_contract(self):
        latest = {code: dict(values) for code, values in self.next_catalogs.items()}
        label_plan = json.loads((ROOT / 'ios/premium_label_spelling_patches.json').read_text())
        resource = 'submodules/NagramiXCore/Resources/ru.lproj/Localizable.strings'
        latest['ru'] = strings(ROOT / 'ios' / label_plan['replacements'][resource])
        self.assertEqual(expected_nagramix_catalogs('0.9.3'), latest)
        with self.archive(latest) as archive:
            self.assertEqual(validate_settings_localizations(archive, PREFIX, '0.9.3'), 71)
            self.assertEqual(validate_settings_localizations(archive, PREFIX, '0.9.4'), 71)
        with self.archive(self.next_catalogs) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.3')
        with self.archive(latest) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.2')

    def test_old_catalog_rejected_for_092(self):
        with self.archive(self.latest) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.2')

    def test_round_catalog_rejected_for_published_091(self):
        with self.archive(self.next_catalogs) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.1')

    def test_round_hint_missing_rejected(self):
        def change(code, values):
            if code == 'ru':
                del values['NagramiX.RoundVideo.CropHint']
            return True
        with self.archive(self.next_catalogs, change) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.2')

    def test_round_title_modified_rejected(self):
        def change(code, values):
            if code == 'en':
                values['NagramiX.RoundVideo.Title'] = 'changed'
            return True
        with self.archive(self.next_catalogs, change) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.2')

    def test_old_key_replaced_at_same_count_rejected_for_092(self):
        def change(code, values):
            if code == 'de':
                del values['NagramiX.Settings.Page.Other']
                values['NagramiX.Unexpected.Placeholder'] = 'unchanged count'
                self.assertEqual(len(values), 635)
            return True
        with self.archive(self.next_catalogs, change) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.2')

    def test_missing_language_rejected_for_092(self):
        with self.archive(self.next_catalogs, lambda code, values: code != 'de') as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.2')

    def test_extra_language_rejected_for_092(self):
        with self.archive(self.next_catalogs, extra={'zz': self.next_catalogs['en']}) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.2')

    def test_round_source_snapshot_sha_is_checked(self):
        name = 'submodules/NagramiXCore/Resources/en.lproj/Localizable.strings'
        source = ROOT / 'ios' / self.round_plan['replacements'][name]
        original = Path.read_bytes
        def corrupted(path):
            data = original(path)
            return data + b'\n// drift\n' if path == source else data
        with mock.patch.object(Path, 'read_bytes', new=corrupted), self.assertRaisesRegex(SystemExit, 'каталог круглого видео изменён'):
            expected_nagramix_catalogs('0.9.2')

    def test_629_catalog_rejected_for_090(self):
        with self.archive(self.current) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.0')

    def test_630_catalog_rejected_for_089(self):
        with self.archive(self.latest) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.8.9')

    def test_wide_key_missing_rejected_for_090(self):
        def change(code, values):
            if code == 'ru':
                del values['NagramiX.Settings.Tabs.WideBar']
            return True
        with self.archive(self.latest, change) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.0')

    def test_old_key_replaced_at_same_count_rejected_for_090(self):
        def change(code, values):
            if code == 'de':
                del values['NagramiX.Settings.Page.Other']
                values['NagramiX.Unexpected.Placeholder'] = 'unchanged count'
                self.assertEqual(len(values), 630)
            return True
        with self.archive(self.latest, change) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.0')

    def test_extra_language_rejected_for_090(self):
        with self.archive(self.latest, extra={'zz': self.latest['en']}) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.0')

    def test_missing_language_rejected_for_090(self):
        with self.archive(self.latest, lambda code, values: code != 'de') as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.0')

    def test_modified_wide_translation_rejected_for_090(self):
        def change(code, values):
            if code == 'ru':
                values['NagramiX.Settings.Tabs.WideBar'] = 'changed'
            return True
        with self.archive(self.latest, change) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.0')

    def test_wide_source_snapshot_sha_is_checked(self):
        name = 'submodules/NagramiXCore/Resources/en.lproj/Localizable.strings'
        source = ROOT / 'ios' / self.wide_plan['replacements'][name]
        original = Path.read_bytes
        def corrupted(path):
            data = original(path)
            return data + b'\n// drift\n' if path == source else data
        with mock.patch.object(Path, 'read_bytes', new=corrupted), self.assertRaisesRegex(SystemExit, 'каталог широкой панели изменён'):
            expected_nagramix_catalogs('0.9.0')


    def test_intermediate_632_rejected_for_092(self):
        with self.archive(self.round_video) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.2')

    def test_intermediate_634_rejected_for_092(self):
        catalogs = {}
        for name, snapshot in self.premium_plan['replacements'].items():
            if name.endswith('.lproj/Localizable.strings'):
                catalogs[Path(name).parent.name.removesuffix('.lproj')] = strings(ROOT / 'ios' / snapshot)
        with self.archive(catalogs) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.2')

    def test_explicit_open_label_missing_rejected(self):
        def change(code, values):
            if code == 'ru':
                del values['NagramiX.Temporary.MarkOpened']
            return True
        with self.archive(self.next_catalogs, change) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.2')

    def test_premium_hint_missing_rejected(self):
        def change(code, values):
            if code == 'ru':
                del values['NagramiX.Settings.HidePremiumOffersInfo']
            return True
        with self.archive(self.next_catalogs, change) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.2')

    def test_premium_translation_changed_rejected(self):
        def change(code, values):
            if code == 'en':
                values['NagramiX.Settings.HidePremiumOffers'] = 'changed'
            return True
        with self.archive(self.next_catalogs, change) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.2')

    def test_premium_source_snapshot_sha_is_checked(self):
        name = 'submodules/NagramiXCore/Resources/en.lproj/Localizable.strings'
        source = ROOT / 'ios' / self.premium_plan['replacements'][name]
        original = Path.read_bytes
        def corrupted(path):
            data = original(path)
            return data + b'\n// drift\n' if path == source else data
        with mock.patch.object(Path, 'read_bytes', new=corrupted), self.assertRaisesRegex(SystemExit, 'каталог скрытия Premium изменён'):
            expected_nagramix_catalogs('0.9.2')

    def test_effects_catalog_has_all_keys(self):
        catalogs = expected_nagramix_catalogs('0.9.6')
        self.assertEqual(len(catalogs), 71)
        self.assertTrue(all(len(values) == 668 for values in catalogs.values()))
        self.assertEqual(catalogs['ru']['NagramiX.InputEffects.Enabled'], 'Анимация при наборе')

    def test_snowfall_keys_are_required(self):
        def change(code, values):
            if code == 'ca': del values['NagramiX.Atmosphere.Density']
            return True
        with self.archive(expected_nagramix_catalogs('0.9.6'), change) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.6')

    def test_effects_keys_are_required(self):
        def change(code, values):
            if code == 'ja': del values['NagramiX.InputEffects.Preset.PanelWave']
            return True
        with self.archive(expected_nagramix_catalogs('0.9.6'), change) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.6')

    def test_preview_096_exact_catalogs(self):
        with self.archive(expected_nagramix_catalogs('0.9.6')) as archive:
            self.assertEqual(validate_settings_localizations(archive, PREFIX, '0.9.6'), 71)

    def test_096_matches_published_source_catalog(self):
        for path, digest in self.published_snapshots.values():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)
        self.assertEqual(len(self.published_catalogs), 71)
        self.assertTrue(all(len(values) == 668 for values in self.published_catalogs.values()))
        self.assertEqual(expected_nagramix_catalogs('0.9.6'), self.published_catalogs)
        with self.archive(self.published_catalogs) as archive:
            self.assertEqual(validate_settings_localizations(archive, PREFIX, '0.9.6'), 71)

    def test_097_matches_published_source_catalogs(self):
        self.assertEqual(expected_nagramix_catalogs('0.9.7'), self.published_catalogs)
        with self.archive(self.published_catalogs) as archive:
            self.assertEqual(validate_settings_localizations(archive, PREFIX, '0.9.7'), 71)

    def test_original208_quoted_local_read_is_rejected(self):
        def change(code, values):
            if code == 'ru': values['NagramiX.ReadMode.Local'] = 'Локальное «чтение»'
            return True
        with self.archive(self.published_catalogs, change) as archive, self.assertRaisesRegex(SystemExit, 'неполны: ru'):
            validate_settings_localizations(archive, PREFIX, '0.9.6')

    def test_096_local_read_keeps_published_095_unchanged(self):
        self.assertEqual(expected_nagramix_catalogs('0.9.5')['ru']['NagramiX.ReadMode.Local'], 'Локальное «чтение»')
        self.assertEqual(expected_nagramix_catalogs('0.9.6')['ru']['NagramiX.ReadMode.Local'], 'Локальное чтение')

    def test_096_other_value_changed_at_same_count_is_rejected(self):
        def change(code, values):
            if code == 'en': values['NagramiX.Settings.Page.Other'] = 'changed'
            return True
        with self.archive(self.published_catalogs, change) as archive, self.assertRaisesRegex(SystemExit, 'неполны: en'):
            validate_settings_localizations(archive, PREFIX, '0.9.6')

    def test_096_missing_language_is_rejected(self):
        with self.archive(self.published_catalogs, lambda code, values: code != 'de') as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.6')

    def test_096_extra_language_is_rejected(self):
        with self.archive(self.published_catalogs, extra={'zz': self.published_catalogs['en']}) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.6')

    def test_local_read_source_snapshot_sha_is_checked(self):
        plan = json.loads((ROOT/'ios/local_read_label_patches.json').read_text())
        name = 'submodules/NagramiXCore/Resources/ru.lproj/Localizable.strings'
        source = ROOT/'ios'/plan['replacements'][name]
        original = Path.read_bytes
        def corrupted(path):
            data = original(path)
            return data + b'\n// drift\n' if path == source else data
        with mock.patch.object(Path, 'read_bytes', new=corrupted), self.assertRaisesRegex(SystemExit, 'каталог локального чтения изменён'):
            expected_nagramix_catalogs('0.9.6')

    def test_095_catalog_rejected_for_096(self):
        with self.archive(expected_nagramix_catalogs('0.9.5')) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.6')

    def test_096_catalog_rejected_for_published_095(self):
        with self.archive(expected_nagramix_catalogs('0.9.6')) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.5')

    def test_preview_key_missing_rejected(self):
        def change(code, values):
            if code == 'de': del values['NagramiX.Fonts.Current']
            return True
        with self.archive(expected_nagramix_catalogs('0.9.6'), change) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.6')

    def test_preview_source_snapshot_sha_is_checked(self):
        plan = json.loads((ROOT/'ios/font_preview_apply_patches.json').read_text())
        name = 'submodules/NagramiXCore/Resources/en.lproj/Localizable.strings'
        source = ROOT/'ios'/plan['replacements'][name]
        original = Path.read_bytes
        def corrupted(path):
            data = original(path)
            return data + b'\n// drift\n' if path == source else data
        with mock.patch.object(Path, 'read_bytes', new=corrupted), self.assertRaisesRegex(SystemExit, 'каталог предпросмотра шрифтов изменён'):
            expected_nagramix_catalogs('0.9.6')

    def test_098_keeps_source_catalogs_before_tab_menus(self):
        for path, digest in self.final_snapshots.values():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)
        self.assertEqual(len(self.final_catalogs), 71)
        self.assertTrue(all(len(values) == 678 for values in self.final_catalogs.values()))
        self.assertEqual(expected_nagramix_catalogs('0.9.8'), self.final_catalogs)
        with self.archive(self.final_catalogs) as archive:
            self.assertEqual(validate_settings_localizations(archive, PREFIX, '0.9.8'), 71)

    def test_current_release_matches_current_source_catalogs(self):
        version = json.loads((ROOT / 'product/features/registry.json').read_text())['release']
        self.assertEqual(expected_nagramix_catalogs(version), self.bulk_catalogs)
        self.assertEqual(expected_nagramix_catalogs('1.0.5', source_commit='d00aee310a1a4043fdc774374eb2ca80e459ae65'), self.history_catalogs)

    def test_135_requires_news_tab_labels_alongside_debug_and_settings(self):
        version = json.loads((ROOT / 'product/features/registry.json').read_text())['release']
        expected = {code: {key: value for key, value in values.items() if key not in RETIRED_135_SETTINGS}
                    for code, values in self.bulk_catalogs.items()}
        port = ROOT / 'ios/upstream_13_5'
        for label, translations in json.loads((port / 'debug-localization.json').read_text()).items():
            for code, value in translations.items():
                expected[code]['NagramiX.Debug.' + label] = value
        for filename in ('news-tab-localization.json', 'message-preview-localization.json',
                         'voice-file-export-localization.json', 'tab-order-localization.json',
                         'profile-background-localization.json', 'chat-wallpaper-localization.json',
                         'chat-wallpaper-gradient-localization.json', 'chat-video-wallpaper-localization.json',
                         'message-drafts-localization.json', 'storage-management-localization.json',
                         'app-icon-materials-localization.json', 'settings-transfer-localization.json',
                         'album-editor-localization.json', 'settings-transfer-presentation-localization.json',
                         'album-inline-preview-localization.json', 'published-album-preview-localization.json',
                         'published-album-batch-localization.json', 'settings-transfer-layout-localization.json',
                         'hidden-chats-localization.json', 'hidden-chat-form-localization.json',
                         'hidden-chat-search-submit-localization.json', 'square-chat-avatars-localization.json',
                         'message-translucency-localization.json', 'glass-messages-localization.json',
                         'photo-metadata-localization.json', 'settings-transfer-typography-localization.json',
                         'settings-import-preview-localization.json', 'appearance-reset-localization.json',
                         'settings-transfer-review-localization.json', 'settings-import-undo-localization.json',
                         'long-screenshot-localization.json', 'long-screenshot-capture-localization.json',
                         'settings-transfer-home-localization.json', 'screen-recording-localization.json',
                         'recording-recovery-localization.json', 'browser-localization.json', 'browser-start-localization.json',
                         'attachment-recording-localization.json', 'browser-tab-localization.json',
                         'browser-protection-localization.json', 'recording-editor-localization.json',
                         'browser-compact-localization.json', 'browser-bookmarks-localization.json',
                         'native-alert-layout-localization.json', 'long-screenshot-precision-localization.json',
                         'long-screenshot-tabs-localization.json', 'recording-controls-localization.json'):
            for key, translations in json.loads((port / filename).read_text()).items():
                for code, value in translations.items():
                    expected[code][key] = value
        self.assertEqual(expected['ru']['NagramiX.Settings.Tabs.HideNews'], 'Скрывать «Новости»')
        self.assertEqual(expected['ru']['NagramiX.Tabs.HideNewsAction'], 'Скрыть вкладку Новости')
        self.assertEqual(expected['ru']['NagramiX.Tabs.HideBrowserAction'], 'Скрыть вкладку «Браузер»')
        self.assertEqual(expected['ru']['NagramiX.Browser.DeleteBookmarkPrompt'], 'Удалить закладку?')
        self.assertEqual(expected['ru']['NagramiX.Settings.Messages.Preview'], 'Предпросмотр сообщений')
        self.assertEqual(expected['ru']['NagramiX.Archive.SaveFile'], 'Сохранить файл')
        self.assertEqual(expected['ru']['NagramiX.TabOrder.Reset'], 'Сбросить порядок по умолчанию')
        self.assertIn('NagramiX.Settings.Messages.Temporary', expected['ru'])
        self.assertIn('NagramiX.Settings.Messages.TemporaryInfo', expected['ru'])
        self.assertEqual(expected['ru']['NagramiX.Settings.Profiles.BackgroundEffect'], 'Эффект фона профиля')
        self.assertEqual(expected['ru']['NagramiX.ChatWallpaper.Title'], 'Анимированный фон чата')
        self.assertEqual(expected['ru']['NagramiX.ChatWallpaper.ThemePalette'], 'Из темы')
        self.assertEqual(expected['ru']['NagramiX.ChatWallpaper.Normal'], 'Обычно')
        self.assertEqual(expected['ru']['NagramiX.ChatWallpaper.Dimming'], 'Затемнение')
        self.assertEqual(expected['ru']['NagramiX.MessageDrafts.Tab'], 'Черновики')
        self.assertEqual(expected['ru']['NagramiX.MessageDrafts.Settings'], 'Черновики сообщений')
        self.assertEqual(expected['ru']['NagramiX.Storage.Title'], 'Память NagramiX')
        self.assertEqual(expected['ru']['NagramiX.Storage.Free'], 'Освободить %@')
        self.assertEqual(expected['ru']['NagramiX.Icon.Wood'], 'Дерево')
        self.assertEqual(expected['ru']['NagramiX.Icon.Paper'], 'Бумага')
        self.assertEqual(expected['ru']['NagramiX.Icon.Metal'], 'Металл')
        self.assertEqual(expected['ru']['NagramiX.Icon.Ceramic'], 'Керамика')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.Title'], 'Перенос настроек')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.BackupsHeader'], 'Резервные копии')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.BackupActions'], 'Резервное копирование')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.CopyDatePattern'], "d MMMM y 'года в' HH:mm")
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.Export'], 'Экспортировать настройки')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.Import'], 'Импортировать настройки')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.Home.Export'], 'Экспорт')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.Home.Import'], 'Импорт')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.Home.Info'],
                         'В ZIP можно сохранить до {total} разделов.\nПри импорте изменятся только выбранные настройки.')
        self.assertEqual(expected['ru']['NagramiX.AlbumEditor.Edit'], 'Редактировать альбом')
        self.assertEqual(expected['ru']['NagramiX.AlbumEditor.Shuffle'], 'Перемешать')
        self.assertEqual(expected['ru']['NagramiX.AlbumEditor.ReorderHint'], 'Удержите и перетащите')
        self.assertEqual(expected['ru']['NagramiX.AlbumEditor.ReplacementHint'], 'Изменится только выбранный кадр')
        self.assertEqual(expected['ru']['NagramiX.AlbumEditor.SelectFrame'], 'Выберите кадр для замены')
        self.assertEqual(expected['ru']['NagramiX.AlbumEditor.ReplaceFrame'], 'Заменить кадр')
        self.assertEqual(expected['ru']['NagramiX.AlbumEditor.ReplaceAll'], 'Заменить все')
        self.assertEqual(expected['ru']['NagramiX.AlbumEditor.SaveAll'], 'Сохранить всё')
        self.assertEqual(expected['ru']['NagramiX.AlbumEditor.SaveResult'], 'Сохранено %@. Осталось %@.')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.Caption.messages'], 'Спойлеры · Автопереход · Блокировки')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.Caption.other'], 'Перевод · Расшифровка · Загрузка')
        self.assertEqual(expected['ru']['NagramiX.HiddenChat.Hint'],
                         'Чат исчезнет из списка.\nЧтобы открыть его, введите кодовое слово в поиске.')
        self.assertEqual(expected['ru']['NagramiX.HiddenChat.MinimumLength'], 'Не менее 6 символов')
        self.assertEqual(expected['ru']['NagramiX.HiddenChat.CodesDoNotMatch'], 'Кодовые слова не совпадают')
        self.assertEqual(expected['ru']['NagramiX.HiddenChat.ChangeCode'], 'Сменить кодовое слово')
        self.assertEqual(expected['ru']['NagramiX.HiddenChat.SearchTelegram'], 'Искать в Telegram')
        self.assertEqual(expected['ru']['NagramiX.HiddenChat.SearchHint'],
                         'Чат исчезнет из списка чатов.\nЧтобы открыть его, введите кодовое слово в поиске и нажмите «Поиск».')
        self.assertEqual(expected['ru']['NagramiX.Settings.Chats.SquareAvatars'], 'Квадратные аватарки')
        self.assertEqual(expected['ru']['NagramiX.Settings.Chats.MessageTranslucency'], 'Полупрозрачные сообщения')
        self.assertEqual(expected['ru']['NagramiX.Settings.Chats.GlassMessages'], 'Стеклянные сообщения')
        self.assertEqual(expected['ru']['NagramiX.Settings.Photos.RemoveMetadata'], 'Очищать метаданные')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.Preview.Title'], 'Предпросмотр импорта')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.Preview.Unchanged'], 'Без изменений')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.Preview.After'], 'После импорта')
        self.assertEqual(expected['ru']['NagramiX.Appearance.Reset'], 'Сбросить настройки оформления')
        self.assertEqual(expected['ru']['NagramiX.Appearance.Reset.Title'], 'Сбросить настройки оформления?')
        self.assertEqual(expected['ru']['NagramiX.Appearance.Reset.Info'],
                         'Все настройки оформления будут возвращены к значениям по умолчанию.\nЭто действие отменить нельзя.')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.Review.Retry'], 'Повторить сравнение')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.Review.Cancel'], 'Отменить')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.Review.Tone'],
                         'Мелодия пока недоступна.\nПроверьте подключение и повторите попытку.')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.Undo.Action'], 'Отменить импорт')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.Undo.Before'], 'До импорта')
        self.assertEqual(expected['ru']['NagramiX.SettingsTransfer.Undo.Confirm'], 'Вернуть настройки?')
        self.assertEqual(expected['ru']['NagramiX.LongScreenshot.Title'], 'Длинный скриншот')
        self.assertEqual(expected['ru']['NagramiX.LongScreenshot.Screen'], 'Экран')
        self.assertEqual(expected['ru']['NagramiX.LongScreenshot.FullPage'], 'Вся страница')
        self.assertEqual(expected['ru']['NagramiX.LongScreenshot.Continue'], 'Продолжить скриншот')
        self.assertEqual(expected['ru']['NagramiX.LongScreenshot.Menu'], 'Скриншот')
        self.assertEqual(expected['ru']['NagramiX.LongScreenshot.SavePhoto'], 'Сохранить в Фото')
        self.assertEqual(expected['ru']['NagramiX.LongScreenshot.ResumePNG'], 'Продолжить в PNG')
        self.assertEqual(expected['ru']['NagramiX.LongScreenshot.Precise'], 'Точный режим')
        self.assertEqual(expected['ru']['NagramiX.LongScreenshot.Missing'], 'Часть вложений ещё не загрузилась.')
        self.assertEqual(expected['ru']['NagramiX.LongScreenshot.SaveParts'], 'Сохранить в Фото частями')
        self.assertEqual(expected['ru']['NagramiX.ScreenRecording.Title'], 'Запись экрана')
        self.assertEqual(expected['ru']['NagramiX.ScreenRecording.Button'], 'Запись')
        self.assertEqual(expected['ru']['NagramiX.ScreenRecording.Call'], 'Звонок прервал запись.')
        self.assertEqual(expected['ru']['NagramiX.ScreenRecording.Partial'], 'Восстановлена только часть записи')
        self.assertEqual(expected['ru']['NagramiX.ScreenRecording.StopFailed'], 'Не удалось остановить запись')
        self.assertEqual(expected['ru']['NagramiX.Browser.Open'], 'Открыть браузер')
        self.assertEqual(expected['ru']['NagramiX.Browser.Blocking'], 'Блокировка рекламы')
        self.assertEqual(expected['ru']['NagramiX.Browser.BlockingSettings'], 'Настройки блокировки')
        self.assertEqual(expected['ru']['NagramiX.Browser.Engine'], 'Поисковая система')
        self.assertEqual(expected['ru']['NagramiX.Browser.Wikipedia'], 'Википедия')
        self.assertTrue(all(values['NagramiX.Browser.QueryPattern'].count('%s') == 1 for values in expected.values()))
        self.assertEqual(expected['ru']['NagramiX.Browser.DownloadAsk'], 'Скачать фильтр?')
        self.assertEqual(expected['ru']['NagramiX.Browser.FilterCount'], 'Включено %1$@ из %2$@ фильтров')
        self.assertEqual(expected['ru']['NagramiX.Recording.Tab'], 'Видео экрана')
        self.assertEqual(expected['ru']['NagramiX.Recording.Private'], 'Только у меня')
        self.assertEqual(expected['ru']['NagramiX.Recording.Sent'], 'Отправлены')
        self.assertEqual(expected['ru']['NagramiX.Recording.RestoreSound'], 'Вернуть звук')
        self.assertTrue(all(len(values) == 1029 for values in expected.values()))
        with self.archive(expected) as archive:
            self.assertEqual(validate_settings_localizations(archive, PREFIX, version, upstream_pin=PIN_135), 71)
        # Only the ZIP changes between these cases. Reuse the exact catalogs
        # just matched against all 71 languages by the full validator.
        for missing_key in ('NagramiX.Tabs.HideBrowserAction', 'NagramiX.Tabs.HideNewsAction',
                            'NagramiX.Archive.SaveFile', 'NagramiX.TabOrder.Reset',
                            'NagramiX.Settings.Profiles.BackgroundEffect', 'NagramiX.ChatWallpaper.Title',
                            'NagramiX.MessageDrafts.Tab', 'NagramiX.MessageDrafts.Settings',
                            'NagramiX.Storage.Title', 'NagramiX.Storage.Free', 'NagramiX.Icon.Ceramic',
                            'NagramiX.SettingsTransfer.Import', 'NagramiX.SettingsTransfer.BackupsHeader',
                            'NagramiX.SettingsTransfer.BackupActions', 'NagramiX.SettingsTransfer.CopyDatePattern',
                            'NagramiX.SettingsTransfer.Home.ExportHint', 'NagramiX.SettingsTransfer.Home.Info',
                            'NagramiX.SettingsTransfer.Preview.Title', 'NagramiX.SettingsTransfer.Preview.Unchanged',
                            'NagramiX.SettingsTransfer.Review.Retry', 'NagramiX.SettingsTransfer.Review.Tone',
                            'NagramiX.SettingsTransfer.Undo.Action', 'NagramiX.SettingsTransfer.Undo.Return',
                            'NagramiX.ScreenRecording.Title', 'NagramiX.ScreenRecording.Button', 'NagramiX.ScreenRecording.Saved',
                            'NagramiX.ScreenRecording.Partial', 'NagramiX.ScreenRecording.StopFailed',
                            'NagramiX.Recording.Tab', 'NagramiX.Recording.Motion', 'NagramiX.Recording.Replace',
                            'NagramiX.Recording.RestoreSound',
                            'NagramiX.Browser.Site', 'NagramiX.Browser.Download', 'NagramiX.Browser.BlockingSettings',
                            'NagramiX.Browser.EnableBoth', 'NagramiX.Browser.FilterCount', 'NagramiX.Browser.DeleteBookmarkPrompt',
                            'NagramiX.Browser.AddEngine', 'NagramiX.Browser.QueryPattern', 'NagramiX.Browser.EditSite',
                            'NagramiX.LongScreenshot.Title', 'NagramiX.LongScreenshot.End', 'NagramiX.LongScreenshot.Menu',
                            'NagramiX.LongScreenshot.Screen', 'NagramiX.LongScreenshot.FullPage',
                            'NagramiX.LongScreenshot.ResumePNG', 'NagramiX.LongScreenshot.Precise', 'NagramiX.LongScreenshot.Missing',
                            'NagramiX.LongScreenshot.SavePhoto', 'NagramiX.LongScreenshot.SaveParts',
                            'NagramiX.AlbumEditor.ReorderHint', 'NagramiX.AlbumEditor.Shuffle',
                            'NagramiX.AlbumEditor.SelectFrame', 'NagramiX.AlbumEditor.ReplaceFrame',
                            'NagramiX.AlbumEditor.SaveAll', 'NagramiX.AlbumEditor.SaveResult',
                            'NagramiX.SettingsTransfer.Caption.other', 'NagramiX.HiddenChat.Restore',
                            'NagramiX.HiddenChat.ChangeCode', 'NagramiX.HiddenChat.SearchTelegram',
                            'NagramiX.HiddenChat.SearchHint', 'NagramiX.Settings.Chats.SquareAvatars',
                            'NagramiX.Settings.Chats.MessageTranslucency', 'NagramiX.Settings.Chats.GlassMessages',
                            'NagramiX.Settings.Photos.RemoveMetadata', 'NagramiX.Appearance.Reset',
                            'NagramiX.Appearance.Reset.Title', 'NagramiX.Appearance.Reset.Info', 'NagramiX.Appearance.Reset.Failed'):
            with self.subTest(missing_key=missing_key):
                def omit_key(code, values):
                    if code == 'ru':
                        del values[missing_key]
                    return True

                with self.archive(expected, omit_key) as archive, self.assertRaises(SystemExit):
                    validate_catalog_resources(archive, PREFIX, version, expected)
        with self.archive(self.bulk_catalogs) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, version, upstream_pin=PIN_135)

    def test_11_ipa_keeps_the_catalogs_from_its_own_source(self):
        expected = expected_nagramix_catalogs('1.1', source_commit='3378ea4573adc5e8b8c30e26750113fb1d27b7d1', upstream_pin=PIN_135)
        self.assertTrue(all(len(values) == 780 for values in expected.values()))
        for values in expected.values():
            for key in ('NagramiX.Settings.Messages.Preview', 'NagramiX.Settings.Messages.Temporary', 'NagramiX.Settings.Messages.TemporaryInfo'):
                self.assertNotIn(key, values)

    def test_short_and_patch_versions_keep_complete_catalog_contract(self):
        for version in ['1.0','1.0.1','1.1','1.1.9','1.2']:
            with self.subTest(version=version):
                expected = self.bulk_catalogs if parse_release_version(version) > (1, 0, 5) else self.timeout_catalogs
                self.assertEqual(expected_nagramix_catalogs(version), expected)
        with self.archive(self.tab_catalogs) as archive:
            self.assertEqual(validate_settings_localizations(archive, PREFIX, '1.0', source_commit=PUBLISHED_100_SOURCE), 71)

    def test_history_labels_extend_the_doh_catalogs(self):
        self.assertEqual(expected_nagramix_catalogs('1.0.2', include_revision_actions=False), self.doh_catalogs)
        self.assertEqual(self.history_catalogs['ru']['NagramiX.EditHistory.Broadcast'], 'Разослать')
        self.assertTrue(all(len(values) == 684 for values in self.history_catalogs.values()))

    def test_published_102_still_validates_its_original_catalogs(self):
        commit = 'b36792851f531b834380384d66d2ef27e7415ee9'
        self.assertEqual(expected_nagramix_catalogs('1.0.2', source_commit=commit), self.timeout_catalogs)
        with self.archive(self.timeout_catalogs) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '1.0.2')

    def test_proxy_timeout_title_is_required_for_new_source_of_same_version(self):
        self.assertEqual(self.timeout_catalogs['ru'][PROXY_TIMEOUT_TITLE], 'Время ожидания подключения')
        self.assertTrue(all(len(values) == 681 for values in self.timeout_catalogs.values()))
        with self.archive(self.timeout_catalogs) as archive:
            self.assertEqual(validate_settings_localizations(archive, PREFIX, '1.0'), 71)
        with self.archive(self.tab_catalogs) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '1.0')

    def test_099_matches_actual_tab_menu_source_catalogs(self):
        for path, digest in self.tab_snapshots.values():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)
        self.assertEqual(len(self.tab_catalogs),71)
        self.assertTrue(all(len(values)==680 for values in self.tab_catalogs.values()))
        self.assertEqual(expected_nagramix_catalogs('0.9.9'),self.tab_catalogs)
        with self.archive(self.tab_catalogs) as archive:
            self.assertEqual(validate_settings_localizations(archive,PREFIX,'0.9.9'),71)

    def test_099_rejects_old_catalog_and_098_rejects_new(self):
        for version,catalogs in [('0.9.9',self.final_catalogs),('0.9.8',self.tab_catalogs)]:
            with self.subTest(version=version),self.archive(catalogs) as archive,self.assertRaises(SystemExit):
                validate_settings_localizations(archive,PREFIX,version)

    def test_099_requires_both_menu_actions(self):
        for key in ['NagramiX.Tabs.HideContactsAction','NagramiX.Tabs.HideSearchAction']:
            def change(code,values):
                if code=='ru':values.pop(key)
                return True
            with self.subTest(key=key),self.archive(self.tab_catalogs,change) as archive,self.assertRaises(SystemExit):
                validate_settings_localizations(archive,PREFIX,'0.9.9')

    def test_098_rejects_old_catalog(self):
        with self.archive(self.published_catalogs) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.8')

    def test_097_rejects_new_catalog(self):
        with self.archive(self.final_catalogs) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.7')

    def test_098_new_summary_and_bitrate_values_are_required(self):
        for key in ['NagramiX.RoundVideo.QualitySummary.Title', 'NagramiX.RoundVideo.Bitrate.Maximum']:
            def change(code, values):
                if code == 'de':
                    values[key] = 'changed'
                return True
            with self.subTest(key=key), self.archive(self.final_catalogs, change) as archive, self.assertRaises(SystemExit):
                validate_settings_localizations(archive, PREFIX, '0.9.8')

    def test_098_missing_new_key_at_same_count_is_rejected(self):
        def change(code, values):
            if code == 'ru':
                del values['NagramiX.RoundVideo.QualitySummary.Resolution']
                values['NagramiX.Unexpected.Placeholder'] = 'same count'
            return True
        with self.archive(self.final_catalogs, change) as archive, self.assertRaises(SystemExit):
            validate_settings_localizations(archive, PREFIX, '0.9.8')

    def test_098_snapshots_and_translation_manifests_keep_sha_guards(self):
        original = Path.read_bytes
        for stage in ['round_quality_summary', 'round_bitrate_levels']:
            plan = json.loads((ROOT / 'ios' / (stage + '_patches.json')).read_text())
            resource = 'submodules/NagramiXCore/Resources/en.lproj/Localizable.strings'
            for name in [plan['previous'][resource], plan['replacements'][resource], stage + '/localization.json']:
                target = ROOT / 'ios' / name
                def corrupted(path):
                    data = original(path)
                    return data + b'\n// drift\n' if path == target else data
                with self.subTest(stage=stage, snapshot=name), mock.patch.object(Path, 'read_bytes', new=corrupted), self.assertRaises(SystemExit):
                    expected_nagramix_catalogs('0.9.8')


if __name__ == '__main__':
    unittest.main()
