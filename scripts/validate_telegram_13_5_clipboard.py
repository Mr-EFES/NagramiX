#!/usr/bin/env python3
"""Check post copy/paste formats and named-link preview suppression on 13.5.

Document/RTF/entity codecs and policy bodies are production source. UIKit,
clipboard storage, URL detection and server results are bounded test adapters.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

import composer_copy_integrity_runtime as clipboard
import named_link_preview_runtime as previews
from validate_local_copy_delivery import execute, run
from validate_quick_format import block
from validate_telegram_13_5_chat_messages import check_lifetime_weak_storage
from full_244_parity import source_contract as parity_source_contract

ROOT = Path(__file__).resolve().parents[1]
MENU = 'submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift'
CLIP = clipboard.CLIP


def source_contract(source):
    port = ROOT / 'ios/upstream_13_5'
    plan = json.loads((port / 'clipboard-post-restoration.json').read_text())
    assert hashlib.sha256((port / 'clipboard-post-restoration.patch').read_bytes()).hexdigest() == plan['patch_sha256']
    active_menu = (source / MENU).read_text()
    from deleted_media_interactions import previous_sources
    menu = previous_sources(source)[MENU].decode()
    assert active_menu.count('storeChatMessageTextInPasteboard(') == menu.count('storeChatMessageTextInPasteboard(') + 1
    parity = parity_source_contract(source)
    assert parity['inputs'][MENU] == plan['outputs'][MENU]
    assert hashlib.sha256(menu.encode()).hexdigest() == parity['outputs'][MENU]
    assert menu.count('storeChatMessageTextInPasteboard(') == plan['menu_copy_calls'] == 14
    assert 'storeMessageTextInPasteboard(' not in menu
    assert 'import ChatRichTextEditorComposer' in menu.splitlines()
    assert '"//submodules/TelegramUI/Components/Chat/ChatRichTextEditorComposer"' in (source / 'submodules/TelegramUI/BUILD').read_text()
    edit = block(menu, 'func updatedChatEditInterfaceMessageState(')
    assert hashlib.sha256(edit.encode()).hexdigest() == plan['reference_edit_initializer_sha256']
    for marker, digest in plan['reference_clipboard_functions'].items():
        assert hashlib.sha256(block((source / CLIP).read_text(), marker).encode()).hexdigest() == digest
    copy = (source / previews.COPY).read_text()
    assert 'let copyFlags: OutgoingContentInfoFlags = [.nagramiXCopy, .disableLinkPreviews]' in copy
    assert 'TextEntitiesMessageAttribute(entities: entities.entities)' in copy
    assert 'if media is TelegramMediaWebpage {\n                continue' in copy
    return plan


def clipboard_fixture(source):
    # Keep only clipboard/model conversion code from the existing production
    # fixture. Draft insertion and attachment routing are independent checks.
    code = clipboard.fixture(source, clipboard_only=True)
    attributes = (source / 'submodules/TextFormat/Sources/StringWithAppliedEntities.swift').read_text()
    code += '\n' + block(attributes, 'func rangeWideningSplitSurrogatePairs(')
    constant, = [line for line in (source / clipboard.PASTE).read_text().splitlines() if line.startswith('public let telegramTextPasteboardType =')]
    code += '\n' + constant + '\n'
    native_file = (source / 'submodules/TelegramCore/Sources/SyncCore/SyncCore_TelegramMediaFile.swift').read_text()
    for name in ['isSticker', 'isAnimated']:
        assert 'public var ' + name + ': Bool {' in native_file
    # No media is created by this clipboard-only fixture; these real properties
    # belong to the bounded media adapter used by the shared input model.
    code += '\nextension TelegramMediaFile { public var isSticker: Bool { false }; public var isAnimated: Bool { false } }\n'
    code += '\n' + block((source / (clipboard.TEXT + 'GenerateTextEntities.swift')).read_text(), 'public func generateChatInputTextEntities(')
    test = (ROOT / 'scripts/tests/NagramiXComposerCopyTests.swift').read_text()
    checks = test.split('private func body(', 1)[0]
    start = test.index('    let text=')
    stop = test.index('    let attributed=')
    cases = test[start:stop]
    # Execute the actual menu call, not a separately invented copy path.
    call, = {line.strip() for line in (source / MENU).read_text().splitlines()
             if 'storeChatMessageTextInPasteboard(messageText, entities: messageEntities)' in line}
    route = '\nfunc copyMenuText(_ messageText:String, entities messageEntities:[MessageTextEntity]?) {\n' + call + '\n}\n'
    cases = cases.replace('storeChatMessageTextInPasteboard(', 'copyMenuText(')
    return code, checks + route + '\n@main struct ClipboardPostTests { static func main() throws {\n' + cases + '\nprint("post clipboard checks: \\(checks)")\n}}\n'


def export_checks(swiftc, folder, module_code):
    implementation = folder / 'ClipboardModule.swift'
    implementation.write_text(module_code)
    client = folder / 'ClipboardClient.swift'
    client.write_text('import ChatRichTextEditorComposer\nfunc copy(_ text:String, _ entities:[MessageTextEntity]?) { storeChatMessageTextInPasteboard(text, entities: entities) }\n')
    result = []
    for mode, flags in [('debug', []), ('optimized', ['-O'])]:
        build = folder / ('module-' + mode)
        build.mkdir()
        common = [str(swiftc), '-swift-version', '5', '-parse-as-library', '-warnings-as-errors', '-module-cache-path', str(build / 'cache'), *flags]
        run([*common, '-emit-module', '-module-name', 'ChatRichTextEditorComposer', implementation,
             '-emit-module-path', build / 'ChatRichTextEditorComposer.swiftmodule'])
        run([*common, '-I', build, '-typecheck', client])
        result.append({'mode': mode, 'public_helper_import': 'passed'})
    return result


def validate(source, swiftc):
    source = source.resolve(strict=True)
    plan = source_contract(source)
    with tempfile.TemporaryDirectory(prefix='post-clipboard-13-5-') as tmp:
        folder = Path(tmp)
        module, tests = clipboard_fixture(source)
        code = module + '\n' + tests
        check_lifetime_weak_storage(code)
        copies = execute(swiftc, folder, 'PostClipboard', code, failure_code=96)
        print('clipboard codec positive checks', json.dumps(copies), flush=True)
        for label, old, new, diagnostic in (
            ('LostNativeFragment', '    item.merge(RichTextEditorClipboard.pasteboardItem(for: document, plain: text), uniquingKeysWith: { _, native in native })', '    item.removeValue(forKey: RichTextEditorClipboard.fragmentUTI); _ = document', 'native private fragment is present'),
            ('LostFormattingEntities', 'entities: entities ?? []', 'entities: []', 'first native paste preserves named link'),
        ):
            assert code.count(old) == 1, (label, code.count(old))
            copies += execute(swiftc, folder, label, code.replace(old, new, 1), diagnostic, failure_code=96)
        exports = export_checks(swiftc, folder, module)
        named = previews.ui_fixture(source, send_preview_name='disableNamedLinkPreview', bound_article_lookup=True)
        check_lifetime_weak_storage(named)
        links = execute(swiftc, folder, 'NamedPostLinks', named, failure_code=96)
        for label, old, new, diagnostic in (
            ('SourcePreviewReturns', 'for media in message.media where !nagramiXSuppressPreview {', 'for media in message.media where true || !nagramiXSuppressPreview {', 'reopening old copied/forwarded post cannot seed its old card'),
            ('LatePreviewReturns', ', !nagramiXHasNamedLink($0.interfaceState.composeInputState.inputText) else { return $0.updatedUrlPreview(nil) }', ' else { return $0.updatedUrlPreview(nil) }', 'late compose callback cannot resurrect card'),
        ):
            assert named.count(old) == 1, (label, named.count(old))
            links += execute(swiftc, folder, label, named.replace(old, new, 1), diagnostic, failure_code=96)
    report = {'menu_copy_calls': plan['menu_copy_calls'], 'additional_archived_copy_calls': 1, 'clipboard': copies, 'public_module_boundary': exports,
              'named_link_policy': links, 'reference_244_clipboard_and_edit_initializer': 'exact function SHA matched',
              'scope': 'Actual menu call, text/entities, document/private fragment/RTF codecs, editor/send/query/late-callback/edit policy; clipboard/UI/server are bounded adapters. Native pasteboard on iPhone and whole SDK pending.'}
    print('post clipboard restoration', json.dumps(report, ensure_ascii=False), flush=True)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True, type=Path)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
