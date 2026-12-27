#!/usr/bin/env python3
"""Check the real browser overlay and execute the converter and offline update paths."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from album_editor import PORT, verify_stage_outputs
from validate_local_copy_delivery import execute
from validate_localization_standard import strings


def validate(source, swiftc):
    plan = verify_stage_outputs(source, 'browser')
    swift = [str(source / path) for path in plan['outputs'] if path.endswith('.swift')]
    subprocess.run([str(swiftc), '-frontend', '-parse', *swift], check=True)
    modules = source / 'submodules'
    browser = modules / 'BrowserUI/Sources'
    settings = modules / 'SettingsUI/Sources'
    screen = (settings / 'Data and Storage/WebBrowserSettingsController.swift').read_text()
    assert '.browser(presentationData.theme, "NagramiX"' in screen and 'WebBrowser_Telegram' not in screen
    assert 'NagramiXBrowserHome(context: context, tab: false)' in screen
    assert 'nagramiXBrowserSettings(context: context)' in screen
    assert 'NagramiXBrowserHome(context: self.context, tab: true)' in (modules / 'TelegramUI/Sources/TelegramRootController.swift').read_text()
    assert 'NagramiXBrowserProtection.shared.attach(self.webView, request: request)' in (browser / 'BrowserWebContent.swift').read_text()
    assert 'nxSiteProtection(controller, context: self.context, host: host)' in (browser / 'BrowserScreen.swift').read_text()
    assert 'tabs.browser' in (settings / 'NagramiXTransferPreferences.swift').read_text()
    labels = json.loads((PORT / 'browser-localization.json').read_text())
    languages = set(next(iter(labels.values())))
    assert len(languages) == 71
    for language in languages:
        catalog = strings(modules / f'NagramiXCore/Resources/{language}.lproj/Localizable.strings')
        for key, values in labels.items():
            assert catalog[key] == values[language], (key, language)
    rules = (browser / 'NagramiXBrowserRules.swift').read_text()
    service = (browser / 'NagramiXBrowserProtection.swift').read_text()
    transaction = service[service.index('private func removeCompiled'):service.index('public final class NagramiXBrowserProtection')]
    fixture = (Path(__file__).with_name('tests') / 'NagramiXBrowserRules.swift').read_text()
    with tempfile.TemporaryDirectory() as name:
        code = '\n'.join([rules, 'private let ruleQueue = DispatchQueue(label: "test.browser")', transaction, fixture])
        for result in execute(swiftc, Path(name), 'BrowserChecks', code):
            print(result['mode'], result['output'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
