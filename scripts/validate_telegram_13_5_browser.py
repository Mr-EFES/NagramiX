#!/usr/bin/env python3
"""Check the real browser overlay and execute the converter and offline update paths."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from album_editor import PORT, verify_stage_outputs
from validate_local_copy_delivery import execute
from validate_localization_standard import strings
from validate_quick_format import block


def check_browser_routes(swiftc, root, modules, home, sheet):
    """Compile the entry points and list typography against the pinned declarations."""
    factory = home[home.index('public func nagramiXBrowserSettings'):home.index('private enum NXFile')]
    constructors = home[home.index('    public convenience init(context:'):home.index('        self.context = context')]
    presentation = (modules / 'TelegramPresentationData/Sources/PresentationData.swift').read_text()
    sizes = (modules / 'TelegramUIPreferences/Sources/PresentationThemeSettings.swift').read_text()
    items = (modules / 'ItemListUI/Sources/ItemListItem.swift').read_text()
    font_members = [line for line in block(presentation, 'public final class PresentationData:').splitlines()
                    if 'public let ' in line and line.endswith(': PresentationFontSize')]
    sheet_size = next(line for line in sheet.splitlines() if 'let size = data.' in line)
    assert 'import ItemListUI' in home and 'import ItemListUI' in sheet
    route = root / 'BrowserRoutes.swift'
    route.write_text('\n'.join([
        'import Foundation', block(sizes, 'public enum PresentationFontSize:'),
        'public extension PresentationFontSize {', block(items, 'var itemListBaseFontSize: CGFloat'), '}',
        'struct PresentationData {', *font_members, '}',
        'struct BrowserFonts {', 'let data: PresentationData', block(home, 'private var scale: CGFloat'),
        'func sheetSize() -> CGFloat {', sheet_size, 'return size', '}', '}',
        'public class AccountContext {}', 'public class ViewController {}', factory,
        'public final class NagramiXBrowserHome: ViewController {', constructors,
        '        super.init()', '    }', '}',
        'func openBrowser(_ context: AccountContext) {',
        '    _ = NagramiXBrowserHome(context: context, tab: false)',
        '    _ = NagramiXBrowserHome(context: context, tab: true)',
        '    _ = nagramiXBrowserSettings(context: context)', '}',
    ]))
    subprocess.run([str(swiftc), '-swift-version', '5', '-warnings-as-errors', '-typecheck', str(route)], check=True)


def browser_changes(home, sheet):
    """Type-check the actual UI mutations against update(completion:change:)."""
    calls = []
    for source, expected in ((home, 9), (sheet, 1)):
        assert not re.search(r'\bservice\.update\s*\{', source), 'Pass change: explicitly'
        changes = re.findall(r'\bservice\.update\(change: \{.*?\}\)$', source, re.M | re.S)
        assert len(changes) == expected, 'Missing browser preference update'
        calls.extend(changes)
    return '\n'.join([
        'private func checkBrowserChanges(service: NagramiXBrowserProtection, id: Int, group: Int,',
        '    item: NXSubscription, host: String, hosts: [String], site: String, value: Bool, on: Bool) {',
        *calls, '}',
    ])


def check_browser_icons(screen, item):
    """Keep the layer-backed symbols theme-aware and the app artwork unframed."""
    renderer = block(screen, 'private func browserSettingsIcon(')
    assert renderer.index('glyph.draw(in: bounds)') < renderer.index('setBlendMode(.sourceIn)') < \
        renderer.index('setFillColor(theme.list.itemAccentColor.cgColor)') < renderer.index('fill(bounds)')
    assert '.withRenderingMode(.alwaysOriginal)' in renderer
    for row, symbol in [('openBrowser', 'globe'), ('engine', 'magnifyingglass'), ('protection', 'shield')]:
        assert f'entries.append(.{row}(presentationData.theme,' in screen
        assert re.search(rf'case let \.{row}\(theme, [^)]+\):\s+return ItemListDisclosureItem\([^\n]*'
                         rf'icon: browserSettingsIcon\("{symbol}", theme: theme\)', screen)
        assert re.search(rf'if case let \.{row}\(other, [^)]+\) = rhs {{ return theme === other', screen)
    logo = block(item, 'if let image = UIImage(named: currentIcon,')
    assert 'draw(image, in: arguments.drawingRect)' in logo and 'addCorners(context, arguments: arguments)' in logo
    assert 'openInAppIcon(' not in logo and 'stroke' not in logo
    assert 'openInAppIcon(' in item[item.index('case .safari:'):item.index('case .maps:')]
    assert 'appIcon: .resource(resource: OpenInAppIconResource(' in item


def validate(source, swiftc):
    plan = verify_stage_outputs(source, 'browser')
    verify_stage_outputs(source, 'browser-recovery')
    start = verify_stage_outputs(source, 'browser-start')
    verify_stage_outputs(source, 'browser-settings-icons')
    swift = [str(source / path) for path in sorted(plan['outputs'].keys() | start['outputs'].keys()) if path.endswith('.swift')]
    subprocess.run([str(swiftc), '-frontend', '-parse', *swift], check=True)
    modules = source / 'submodules'
    browser = modules / 'BrowserUI/Sources'
    settings = modules / 'SettingsUI/Sources'
    screen = (settings / 'Data and Storage/WebBrowserSettingsController.swift').read_text()
    check_browser_icons(screen, (settings / 'Data and Storage/WebBrowserItem.swift').read_text())
    assert '.browser(presentationData.theme, "NagramiX"' in screen and 'WebBrowser_Telegram' not in screen
    assert 'NagramiXBrowserHome(context: context, tab: false)' in screen
    assert 'nagramiXBrowserSettings(context: context)' in screen
    assert 'NagramiXBrowserHome(context: self.context, tab: true)' in (modules / 'TelegramUI/Sources/TelegramRootController.swift').read_text()
    assert 'NagramiXBrowserProtection.shared.attach(self.webView, request: request)' in (browser / 'BrowserWebContent.swift').read_text()
    assert 'nxSiteProtection(controller, context: self.context, host: host)' in (browser / 'BrowserScreen.swift').read_text()
    assert 'tabs.browser' in (settings / 'NagramiXTransferPreferences.swift').read_text()
    labels = json.loads((PORT / 'browser-localization.json').read_text())
    labels.update(json.loads((PORT / 'browser-start-localization.json').read_text()))
    languages = set(next(iter(labels.values())))
    assert len(languages) == 71
    for language in languages:
        catalog = strings(modules / f'NagramiXCore/Resources/{language}.lproj/Localizable.strings')
        for key, values in labels.items():
            assert catalog[key] == values[language], (key, language)
    rules = (browser / 'NagramiXBrowserRules.swift').read_text()
    library = (browser / 'NagramiXBrowserLibrary.swift').read_text().replace('import SwiftSignalKit', '')
    grid = (browser / 'NagramiXBrowserStart.swift').read_text()
    panels = (browser / 'NagramiXBrowserPanels.swift').read_text()
    assert screen.index('entries.append(.openBrowser') < screen.index('entries.append(.engine') < screen.index('entries.append(.protection')
    assert 'nagramiXBrowserEngineName,' in screen and 'present(nagramiXBrowserEngines(data: data)' in screen
    assert 'engine: NXBrowserLibrary.shared.selected' in (browser / 'BrowserAddressBarComponent.swift').read_text()
    assert 'library.moveEngine(from: source.row, to: destination.row)' in panels
    assert 'library.moveEngine(from: indexPath.row, to: 0)' in panels
    assert 'query.clearButtonMode = .whileEditing' in grid and 'strings.Common_Search' in grid
    assert 'UILongPressGestureRecognizer' in grid and 'UIAccessibility.isReduceMotionEnabled' in grid
    assert 'multiplier: NXBrowserGrid.barRatio, constant: side' in grid and 'NXBrowserGrid.barHeight(fontSize: size)' in grid
    assert 'NXBrowserGrid.count(sites: sites.count, editing: editing)' in grid
    assert 'row.distribution = .fillEqually' in grid and 'by: NXBrowserGrid.columns' in grid
    service = (browser / 'NagramiXBrowserProtection.swift').read_text()
    runtime = service[service.index('private func removeCompiled'):service.index('extension NagramiXBrowserProtection {')]
    fixture = (Path(__file__).with_name('tests') / 'NagramiXBrowserRules.swift').read_text()
    start_checks = (Path(__file__).with_name('tests') / 'NagramiXBrowserStart.swift').read_text()
    with tempfile.TemporaryDirectory() as name:
        home = (browser / 'NagramiXBrowserHome.swift').read_text()
        sheet = (browser / 'NagramiXBrowserSheet.swift').read_text()
        check_browser_routes(swiftc, Path(name), modules, home, sheet)
        assert 'Stickers_Favorites' not in home and 'nxBrowserStart(' in home
        assert 'NXBrowserInput.address(address, engine: NXBrowserLibrary.shared.selected)' in home
        code = '\n'.join([rules, library, start_checks, 'private let ruleQueue = DispatchQueue(label: "test.browser")', runtime,
                          browser_changes(home, sheet), fixture])
        for result in execute(swiftc, Path(name), 'BrowserChecks', code):
            print(result['mode'], result['output'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
