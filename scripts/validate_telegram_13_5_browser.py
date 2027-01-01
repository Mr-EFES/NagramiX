#!/usr/bin/env python3
"""Check the real browser overlay and execute the converter and offline update paths."""
import argparse
import gzip
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from album_editor import PORT, verify_stage_outputs
from validate_local_copy_delivery import execute
from validate_localization_standard import strings
from validate_quick_format import block


def check_alert_routes(source, swiftc):
    """Inventory the app, including controllers that bypass Display.ViewController."""
    plan = verify_stage_outputs(source, 'alert-text-coverage')
    subprocess.run([swiftc, '-frontend', '-parse', *(source / name for name in plan['outputs'])], check=True)
    files = subprocess.check_output([
        'git', '-C', source, 'grep', '-l', '-z', '-E',
        'UIAlertController|alertControllerWithTitle:|UIAlertView alloc|: (Display[.])?AlertContentNode',
        '--', 'submodules', 'Telegram'
    ]).decode().split('\0')
    styles = []
    legacy = []
    for path in files:
        if not path.endswith(('.swift', '.m', '.mm')) or '/Demo/' in path or '/Host/Engine/App/' in path:
            continue
        code = (source / path).read_text()
        assert 'alertControllerWithTitle:' not in code and 'UIAlertView alloc' not in code, path
        count = len(re.findall(r'\bUIAlertController(?:\.init)?\s*\(', code))
        if count:
            found = re.findall(r'\bUIAlertController(?:\.init)?\s*\((?:(?!UIAlertController).)*?'
                               r'preferredStyle:\s*\.(alert|actionSheet)\s*\)', code, re.S)
            assert len(found) == count, path
            styles.extend(found)
            assert not re.search(r'\b(?:alert|progress|dialog|panel|confirmation)\??\.message\s*=(?!=)', code), path
        for node in re.findall(r'class (\w+): (?:Display\.)?AlertContentNode\b', code):
            legacy.append(node)
            assert path in plan['outputs'], path
            body = block(code, 'class ' + node + ':')
            assert 'alertBody.source =' in body, node
            assert 'alertBody.measure(' in body or 'alertBody.rendered(' in body, node
            if 'private let titleNode:' in body:
                assert 'alertHeading.measure(' in body or 'alertHeading.rendered(' in body, node
            assert not re.search(r'\b(?:title|subtitle|text)Node.maximumNumberOfLines = [1-9]', body), node
    assert styles.count('alert') == 40 and styles.count('actionSheet') == 4, styles
    assert len(legacy) == 11, legacy
    display = source / 'submodules/Display/Source'
    assert 'self.present(self.legacyController,' in (display / 'LegacyPresentedController.swift').read_text()
    assert 'self.alertBody.rendered(width: width)' in (display / 'ActionSheetTextItem.swift').read_text()
    modern = (source / 'submodules/TelegramUI/Components/AlertComponent/Sources/AlertContent.swift').read_text()
    assert 'width: titleConstrainedSize.width))' in modern and 'titleFrame = CGRect(origin: CGPoint(x: inset,' in modern
    assert 'nagramiXAlertDisplayText(finalText, width: textConstrainedSize.width)' in modern
    assert modern.count('horizontalAlignment: .natural') == 2 and 'textOffset = CGPoint(x: inset,' in modern
    assert 'hasCenterAlignment' not in modern and 'component.alignment == .center' not in modern
    assert 'self.accessibilityLabel = accessibilityDisplayedText(finalText)' in modern
    print('Alert inventory: 40 alerts, 4 sheets, 11 legacy content nodes, modern titles and messages', flush=True)


def check_native_alerts(source, swiftc, root, labels, messages):
    check_alert_routes(source, swiftc)
    plan = verify_stage_outputs(source, 'native-alert-word-wrap')
    presenters = verify_stage_outputs(source, 'native-alert-presenters')
    layout = verify_stage_outputs(source, 'native-alert-layout')
    path = 'submodules/Display/Source/NativeWindowHostView.swift'
    assert plan['outputs'].keys() == layout['outputs'].keys() == {path}
    assert layout['inputs'][path] == presenters['outputs'][path]
    subprocess.run([swiftc, '-frontend', '-parse', *(source / name for name in presenters['outputs'])], check=True)
    window = (source / path).read_text()
    present = block(window, 'override public func present(_ viewControllerToPresent:')
    assert 'as? UIAlertController' in present
    assert present.index('alert.nagramiXPrepareText(for: self)') < present.index('super.present(')
    assert present.count('super.present(') == 1
    display = source / 'submodules/Display/Source'
    forwarding = block((display / 'ViewController.swift').read_text(), 'override open func present(_ viewControllerToPresent:')
    assert 'rootViewController?.present(viewControllerToPresent' in forwarding
    helper = block(window, 'public extension UIAlertController {')
    for method in ('func nagramiXPrepareText(', 'func nagramiXUpdateMessage('):
        assert 'guard self.preferredStyle == .alert || self.preferredStyle == .actionSheet else { return }' in block(helper, method)
    assert 'sheet ? NagramiXAlertText.sheetWidth(available: available)' in helper
    assert 'sheet ? .footnote' in helper
    assert 'UIFont.preferredFont(forTextStyle:' in helper and 'NagramiXAlertText.balanced(' in helper
    assert 'NagramiXAlertText.columnWidth(available: available, glass: glass)' in helper
    assert 'glass && style == .callout ? .subheadline : style' in helper
    assert 'compatibleWith: presenter.traitCollection' in helper
    assert 'self.title = formatted' in helper and 'self.message = formatted' in helper
    assert 'self.nagramiXUpdateMessage(self.message, for: presenter)' in helper
    assert 'setValue(' not in helper and 'subviews' not in helper
    chat = source / 'submodules/TelegramUI/Sources/Chat'
    for file, count in [(source / 'submodules/MediaPickerUI/Sources/NagramiXAlbumEditorController.swift', 2),
                        (chat / 'NagramiXLongScreenshot.swift', 2), (chat / 'NagramiXRecordingUI.swift', 3)]:
        editor = file.read_text()
        assert 'import Display' in editor and editor.count('preferredStyle: .alert') == count
        direct = len(re.findall(r'alert\.nagramiXPrepareText\(for: self\)\s+(?:self\.)?present\(alert,', editor))
        assert direct == count + int(file.name == 'NagramiXRecordingUI.swift')
        assert direct == editor.count('present(alert,')
    editor = (chat / 'NagramiXRecordingEditor.swift').read_text()
    assert editor.count('preferredStyle: .alert') == editor.count('dialog.nagramiXPrepareText(for: self)') == 2
    library = (chat / 'NagramiXRecordingLibrary.swift').read_text()
    assert library.count('preferredStyle: .alert') == library.count('show(alert)') == 2
    assert 'alert.nagramiXPrepareText(for: root)' in block(library, 'private func show(')
    session = (chat / 'NagramiXHiddenChatSession.swift').read_text()
    assert session.count('alert?.nagramiXUpdateMessage(') == 2 and 'alert?.message =' not in session
    algorithm = block(window, 'private enum NagramiXAlertText {')
    rich = block(window, 'public func nagramiXAlertDisplayText(')
    cache = block((display / 'TextAlertController.swift').read_text(), 'public final class NagramiXAlertLabelLayout {')
    assert 'style.lineBreakMode = .byWordWrapping' in rich and 'style.hyphenationFactor = 0' in rich
    assert 'style.alignment = .natural' in rich
    if sys.platform == 'darwin':
        sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
        probe = root / 'NativeAlertSDK.swift'
        probe.write_text('\n'.join(['import UIKit', algorithm, rich, helper,
                                    'final class AlertHost: UIViewController {', present, '}']))
        subprocess.run([swiftc, '-swift-version', '5', '-warnings-as-errors', '-typecheck', '-sdk', sdk,
                        '-target', 'arm64-apple-ios15.0', '-module-cache-path', root / 'ios-cache', probe], check=True)
    prompts = [text.replace('%1$@', 'EasyPrivacy').replace('%2$@', 'Social widgets')
               for key in ('NagramiX.Browser.EnableAfter', 'NagramiX.Browser.EnableBoth')
               for text in labels[key].values()]
    fixture = (Path(__file__).with_name('tests') / 'NagramiXAlertText.swift').read_text()
    code = '\n'.join(['import Foundation', '#if canImport(CoreGraphics)', 'import CoreGraphics', '#endif',
                      algorithm, cache, 'private let messages = ' + json.dumps(messages, ensure_ascii=False),
                      'private let prompts = ' + json.dumps(prompts, ensure_ascii=False), fixture])
    for result in execute(swiftc, root, 'AlertText', code):
        print(result['mode'], result['output'], flush=True)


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
    for source, expected in ((home, 7), (sheet, 1)):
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


def browser_search_controls(home, grid):
    start = block(grid, 'func nxBrowserStart(')
    assert 'query.attributedPlaceholder = NSAttributedString(string: data.strings.Common_Search,' in start
    assert 'query.clearButtonMode = .never' in start and 'query.rightView = clear' in start
    for axis in ('width', 'height'):
        assert f'clear.{axis}Anchor.constraint(equalToConstant: 44).isActive = true' in start
    assert 'UIImage(systemName: "xmark"' in start and 'clear.accessibilityLabel = data.strings.WebSearch_RecentSectionClear' in start
    assert 'query.isEnabled = mode == .browsing' in start
    assert start.index('query.rightView = clear') < start.index('nxUpdateBrowserSearchClearButton(query)')
    assert 'query.addTarget(self, action: #selector(edited(_:)), for: .editingChanged)' in home
    assert 'case .home: nxUpdateBrowserSearchClearButton(sender)' in block(home, 'private func edited(')
    assert 'fill.layer.cornerRadius = height / 2' in start and 'fill.layer.borderWidth = 1.2' in start
    assert 'fill.layer.borderColor = accent.cgColor' in start and 'glass.tintColor = accent' in start
    assert 'UIImage(systemName: "magnifyingglass")' in start
    assert start.index('bar.addArrangedSubview(glass)') < start.index('bar.addArrangedSubview(query)')
    assert 'leading: 14' in start and 'query.textAlignment = .natural' in start
    handler = block(start, 'clear.addAction(UIAction { [weak query] _ in')
    assert handler + ', for: .touchUpInside)' in start
    return block(grid, 'func nxUpdateBrowserSearchClearButton('), handler[handler.index('{'):]


def check_bookmark_controls(home, grid):
    selection = grid.split('case let .selecting(ids):', 1)[1].split('case .editing:', 1)[0]
    assert 'toggle(link.id)' in selection and 'checkmark.circle.fill' in selection
    assert 'return' in selection and 'activate(link)' not in selection
    editing = grid.split('case .editing:', 1)[1].split('case .browsing:', 1)[0]
    assert 'pen = badge(on: icon, left: false)' in editing and 'pencil.circle.fill' in editing
    assert 'minus = badge(on: icon, left: true)' in editing and 'minus.circle.fill' in editing
    assert 'button.addAction(UIAction { _ in remove(link) }' in editing
    assert 'strings.WebBrowser_DeleteBookmark' in editing
    assert 'siteMode.selection == nil' in block(home, 'private func home(_ tab: Bool)')
    confirm = block(home, 'private func confirmRemoval(')
    assert 'preferredStyle: .alert' in confirm and 'strings.Common_Cancel' in confirm
    assert confirm.index('style: .destructive') < confirm.index('removeSites([link])')
    action = block(home, 'private func siteActionPressed()')
    assert 'siteMode = .selecting([])' in action and 'ids.contains($0.id)' in action
    assert 'targets.count == ids.count' in action and 'removeSites(targets)' in action
    assert 'siteMode.finish()' in block(home, 'private func finishSites()')


def check_home_toolbar(home):
    standalone = block(home, 'if case .home(false) = screen')
    assert 'homeBar.distribution = .fillEqually' in standalone
    assert 'displayNode.view.addSubview(homeBar)' in standalone
    refresh = block(home, 'private func changed()')
    assert refresh.index('navigationItem.rightBarButtonItem = nil') < refresh.index('home(tab)')
    start = block(home, 'private func home(_ tab: Bool)')
    assert 'title = strings.WebBrowser_Title' in start
    assert 'if !tab { homeToolbar() }' in start
    assert 'let shield = nxBrowserProtectionIcon?.withTintColor(data.theme.list.itemAccentColor, renderingMode: .alwaysOriginal)' in start
    assert start.count('navigationItem.leftBarButtonItem =') == 1
    assert 'navigationItem.leftBarButtonItem = UIBarButtonItem(image: shield,' in start and '#selector(showProtection)' in start
    assert 'navigationItem.leftBarButtonItem?.accessibilityLabel = strings.nagramiXLocalized("NagramiX.Browser.Blocking")' in start
    assert start.count('navigationItem.rightBarButtonItem =') == 2
    editing = block(start, 'if siteMode != .browsing')
    assert 'siteMode.selection == nil ? strings.Common_Done : strings.Common_Cancel' in editing
    assert 'navigationItem.rightBarButtonItem = UIBarButtonItem(title: title,' in editing and '#selector(finishSites)' in editing
    close = block(start, 'else if !tab')
    assert 'navigationItem.rightBarButtonItem = UIBarButtonItem(image: UIImage(systemName: "xmark")' in close
    assert '#selector(closeHome)' in close and 'navigationItem.rightBarButtonItem?.accessibilityLabel = strings.Common_Close' in close
    assert 'open(.protection)' in block(home, 'private func showProtection()')
    toolbar = block(home, 'private func homeToolbar()')
    assert re.findall(r'button\("([^"]+)"', toolbar) == [
        'chevron.backward', 'chevron.forward', 'square.and.arrow.up', 'square.on.square'
    ]
    assert 'showProtection' not in toolbar


def check_site_protection(browser, sheet):
    screen = (browser / 'BrowserScreen.swift').read_text()
    icon = block(screen, 'let nxBrowserProtectionIcon: UIImage? =')
    assert 'UIImage(bundleImageName: "Chat List/ProxyShieldIcon")' in icon
    assert 'UIGraphicsImageRenderer(size: outline.size)' in icon and 'outline.draw(at: .zero)' in icon
    assert 'checkmark.shield' in icon and icon.endswith('.withRenderingMode(.alwaysTemplate)\n}')
    assert icon.count('context.addLine(to:') == 2 and 'context.strokePath()' in icon
    shield = screen.split('id: "nxProtection",', 1)[1].split('if isTablet', 1)[0]
    assert 'ComponentFlow.Image(image: nxBrowserProtectionIcon,' in shield and 'maxSize:' not in shield
    assert 'tintColor: environment.theme.list.itemAccentColor, contentMode: .center' in shield
    assert '.minSize(CGSize(width: 40, height: 44))' in shield
    assert '.tagged(siteProtectionTag)' in shield and '.siteProtection' in shield
    action = screen.split('case .siteProtection:', 1)[1].split('case .openSettings:', 1)[0]
    assert 'NXBrowserInput.domain(page.currentState.url)' in action
    assert 'let shield = self.componentHost.findTaggedView(tag: siteProtectionTag)' in action
    assert 'nxSiteProtection(controller, context: self.context, host: host, anchor: shield)' in action
    present = block(sheet, 'func nxSiteProtection(')
    assert 'popover.sourceView = anchor' in present and 'popover.sourceRect = anchor.bounds' in present
    assert 'popover.permittedArrowDirections = .up' in present and 'popover.delegate = panel' in present
    assert 'modalPresentationStyle = .popover' in sheet and '.pageSheet' not in sheet
    for suffix in (')', ', traitCollection: UITraitCollection)'):
        assert '.none' in block(sheet, 'func adaptivePresentationStyle(for controller: UIPresentationController' + suffix)
    assert 'stack.systemLayoutSizeFitting(' in sheet and 'scroll.contentSize = size' in sheet
    assert 'NagramiX.Browser.BlockingSettings' in sheet and 'chevron.forward' in sheet
    assert 'controller?.push(nagramiXBrowserSettings(context: context))' in present
    assert 'dismiss(animated: true, completion: self.run)' in sheet
    refresh = block(sheet, 'private func refresh()')
    assert 'service.settings.enabled && !service.settings.exceptions.contains(site)' in refresh
    assert 'toggle.isEnabled = service.settings.enabled && !service.busy' in refresh
    assert 'note.isHidden = !service.failed' in refresh
    assert 'if on { state.exceptions.remove(site) } else { state.exceptions.insert(site) }' in sheet


def check_browser_tab(source, swiftc):
    from doh_empty_action_runtime import library
    from full_244_parity_runtime import preferences_fixture
    import tab_visibility_runtime as tab

    plan = verify_stage_outputs(source, 'browser-tab')
    asset = 'submodules/TelegramUI/Resources/Animations/NagramiXTabBrowser.tgs'
    assert asset in plan['outputs']
    animation = json.loads(gzip.decompress((source / asset).read_bytes()))
    assert (animation['w'], animation['h'], animation['fr'], animation['ip'], animation['op']) == (512, 512, 60, 0, 51)
    assert not animation['assets']
    # The tab starts at .end, then plays once. The rest poses must match.
    layers = animation['layers']
    grid = layers[-1]['shapes']
    for path in (shape['ks']['k'] for shape in grid if shape['ty'] == 'sh'):
        assert [f['t'] for f in path] == list(range(51))
        assert path[0]['s'] == path[-1]['s'] and path[0]['s'] != path[24]['s']
    light = layers[0]['ks']['o']['k']
    assert light[0]['s'] == light[-1]['s'] == [0] and max(f['s'][0] for f in light) == 100
    home = (source / 'submodules/BrowserUI/Sources/NagramiXBrowserHome.swift').read_text()
    item = block(block(home, 'private func applyTheme('), 'if case .home(true) = screen')
    assert 'tabBarItemContextActionType = .always' in item
    assert 'value.reduceMotion || UIAccessibility.isReduceMotionEnabled ? nil : "NagramiXTabBrowser"' in item
    assert 'tabBarItem.selectedImage = tabBarItem.image' in item and '.alwaysTemplate' in item
    component = (source / tab.COMPONENT).read_text()
    assert 'if let animationName = tabBarItem.animationName' in component
    assert 'selectedItemComponentView.playSelectionAnimation()' in component
    assert 'itemComponentView.playSelectionAnimation()' in component

    root = (source / tab.ROOT_UI).read_text()
    bar = (source / tab.BAR).read_text()
    settings = (source / tab.SETTINGS).read_text()
    assert 'updateBrowser: { value in update { $0.browser = value } }' in settings
    assert '.browser(settings.browser)' in settings
    dispatch = bar.split('}, contextAction: { [weak self] index, view, gesture in', 1)[1].split('}, swipeAction:', 1)[0]
    methods = ('private func nagramiXConfiguredControllers(', 'private func nagramiXPresentTabMenu(',
               'private func applyNagramiXTabSettings(')
    tests = Path(__file__).with_name('tests')
    host = (tests / 'NagramiXTabVisibilityBoundary.swift').read_text().split(' func contactsIdentity()', 1)[0] + '}'
    host = host.replace('nagramiXUpdateTabItem()', 'self.tabBarItemContextActionType = .always')
    fragments = {
        'STRING_GETTERS': block((source / tab.STRINGS).read_text(), 'var nagramiXHideContactsAction:'),
        'CONTACTS_MODE': 'let isTab: Bool',
        'CONTACTS_OWNERSHIP': 'var contactsController: ContactsController?; private var browserHome: NagramiXBrowserHome?',
        'CONTACTS_CONSTRUCTION': 'contactsController = ContactsController(context: context, isTab: true)',
        'TAB_HOOKS': next(line for line in bar.splitlines() if 'public var nagramiXTabContextAction:' in line),
        'TAB_DISPATCH': dispatch,
        'ROOT_METHODS': '\n'.join(block(root, marker) for marker in methods) +
                        '\n func makeNewsVisible(_ value: Bool) { nagramiXShowNewsTab = value; applyNagramiXTabSettings() }',
    }
    for key, value in fragments.items():
        host = host.replace('// ACTUAL_' + key, value)
    catalog = strings(source / 'submodules/NagramiXCore/Resources/ru.lproj/Localizable.strings')
    titles = {k: catalog[k] for k in ('NagramiX.Tabs.HideContactsAction', 'NagramiX.Tabs.HideBrowserAction')}
    fixture = (tests / 'NagramiXBrowserTab.swift').read_text().replace(
        '// CATALOG', '[' + json.dumps(titles, ensure_ascii=False)[1:-1] + ']')
    preferences = preferences_fixture(source).split('func snapshot(', 1)[0].replace('UserDefaults.standard', 'browserDefaults')
    order = (source / 'submodules/NagramiXCore/Sources/NagramiXTabOrder.swift').read_text()
    # The shared context-menu host constructs CGRect. Apple Foundation alone
    # does not expose the coordinate initializer used by the tab tests.
    code = '\n'.join([tab.GEOMETRY_IMPORTS, library(source), preferences,
                      order.replace('UserDefaults = .standard', 'UserDefaults = browserDefaults'),
                      block(settings, 'private func nagramiXLiveTabSettings('), host,
                      block(root, 'private final class NagramiXTabMenuSource:'), fixture])
    with tempfile.TemporaryDirectory(prefix='browser-tab-') as name:
        for result in execute(swiftc, Path(name), 'BrowserTab', code):
            print(result['mode'], result['output'], flush=True)


def validate(source, swiftc):
    from validate_browser_performance import validate as validate_browser_performance
    validate_browser_performance(source, swiftc)
    check_browser_tab(source, swiftc)
    plan = verify_stage_outputs(source, 'browser')
    verify_stage_outputs(source, 'browser-recovery')
    start = verify_stage_outputs(source, 'browser-start')
    verify_stage_outputs(source, 'browser-settings-icons')
    verify_stage_outputs(source, 'browser-toolbar')
    verify_stage_outputs(source, 'browser-protection')
    verify_stage_outputs(source, 'browser-source-recovery')
    verify_stage_outputs(source, 'browser-engine-checkmark')
    verify_stage_outputs(source, 'browser-compact')
    verify_stage_outputs(source, 'browser-bookmarks')
    verify_stage_outputs(source, 'browser-protection-icon')
    verify_stage_outputs(source, 'browser-search-field')
    verify_stage_outputs(source, 'browser-home-buttons')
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
    sheet = (browser / 'NagramiXBrowserSheet.swift').read_text()
    check_site_protection(browser, sheet)
    assert 'tabs.browser' in (settings / 'NagramiXTransferPreferences.swift').read_text()
    labels = json.loads((PORT / 'browser-localization.json').read_text())
    labels.update(json.loads((PORT / 'browser-start-localization.json').read_text()))
    labels.update(json.loads((PORT / 'browser-tab-localization.json').read_text()))
    labels.update(json.loads((PORT / 'browser-protection-localization.json').read_text()))
    labels.update(json.loads((PORT / 'browser-compact-localization.json').read_text()))
    labels.update(json.loads((PORT / 'browser-bookmarks-localization.json').read_text()))
    languages = set(next(iter(labels.values())))
    assert len(languages) == 71
    messages = []
    for language in sorted(languages):
        catalog = strings(modules / f'NagramiXCore/Resources/{language}.lproj/Localizable.strings')
        messages.extend(catalog['NagramiX.' + key] for key in (
            'LongScreenshot.Failed', 'ScreenRecording.Local', 'HiddenChat.MinimumLength',
            'HiddenChat.CodesDoNotMatch', 'HiddenChat.RestoreBody', 'SettingsTransfer.Undo.Confirm',
            'Appearance.Reset.Title', 'Appearance.Reset.Info'))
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
    cell = block(panels, 'func tableView(_ tableView: UITableView, cellForRowAt')
    selected = block(cell, 'if indexPath.row == 0 {')
    assert 'cell.showsReorderControl = true' in cell and 'row.alignment = .center' in cell
    assert cell.count('row.addArrangedSubview(check)') == 1 and 'row.addArrangedSubview(check)' in selected
    assert 'UIImage(systemName: "checkmark")' in selected and 'check.tintColor = data.theme.list.itemAccentColor' in selected
    assert 'check.contentMode = .scaleAspectFit' in selected
    assert 'check.translatesAutoresizingMaskIntoConstraints = false' in selected
    constraints = selected.split('NSLayoutConstraint.activate([', 1)[1].split('])', 1)[0]
    assert 'check.widthAnchor.constraint(equalToConstant: 16)' in constraints
    assert 'check.heightAnchor.constraint(equalTo: check.widthAnchor)' in constraints
    assert 'cell.accessibilityTraits.insert(.selected)' in selected
    assert 'UILongPressGestureRecognizer' in grid and 'UIAccessibility.isReduceMotionEnabled' in grid
    assert 'multiplier: NXBrowserGrid.barRatio, constant: side' in grid and 'NXBrowserGrid.barHeight(fontSize: size)' in grid
    assert 'fill.heightAnchor.constraint(equalToConstant: height)' in grid
    assert 'bar.heightAnchor.constraint(equalToConstant: max(44, height))' in grid
    assert 'fill.isUserInteractionEnabled = false' in grid and 'search.inputFillColor' in grid
    assert 'NXBrowserGrid.count(sites: sites.count, editing: editing)' in grid
    assert 'row.distribution = .fillEqually' in grid and 'by: NXBrowserGrid.columns' in grid
    service = (browser / 'NagramiXBrowserProtection.swift').read_text()
    runtime = service[service.index('private func removeCompiled'):service.index('extension NagramiXBrowserProtection {')]
    fixture = (Path(__file__).with_name('tests') / 'NagramiXBrowserRules.swift').read_text()
    start_checks = (Path(__file__).with_name('tests') / 'NagramiXBrowserStart.swift').read_text()
    with tempfile.TemporaryDirectory() as name:
        home = (browser / 'NagramiXBrowserHome.swift').read_text()
        visibility, clear = browser_search_controls(home, grid)
        start_checks = start_checks.replace('// SEARCH_VISIBILITY', visibility).replace(
            '// SEARCH_CLEAR', 'let pressClear: (Int) -> Void = ' + clear)
        check_native_alerts(source, swiftc, Path(name), labels, messages)
        check_browser_routes(swiftc, Path(name), modules, home, sheet)
        check_home_toolbar(home)
        check_bookmark_controls(home, grid)
        assert 'icloud.and.arrow.down' not in home and 'NXBrowserSheet(' not in home
        assert 'preferredStyle: .alert' in block(home, 'private func downloadAlert(')
        assert 'strings.WebApp_Download_Download' in home and 'toggle.setOn(value, animated: false)' in home
        assert 'private var section = Section.catalog' in home
        assert 'filterRow(' in block(home, 'private func renderResults(')
        assert 'filterRow(' in block(home, 'private func sections(')
        assert 'groupIcon(id)' in home and 'for id in groups' in home
        assert 'revision == self.checkIndex' in block(home, 'private func checkList()')
        assert 'if interrupted { changed() }' in block(home, 'private func edited(')
        assert 'previous?.enabled ?? true' in block(home, 'private func confirmList()')
        assert 'confirmed: true' in block(home, 'private func downloadAlert(')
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
