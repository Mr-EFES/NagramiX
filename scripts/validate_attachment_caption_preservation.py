#!/usr/bin/env python3
"""Exercise native captions, additive edits and the optional fields of editMessage."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import file_caption_wire_runtime as wire
from validate_quick_format import block
from validate_release_095_apple_preflight import canonical_projection

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'ios'
STAGE = 'attachment_caption_preservation'
UI = 'submodules/TelegramUI/Sources/'
CORE = 'submodules/TelegramCore/Sources/'
MENU = UI + 'ChatControllerOpenAttachmentMenu.swift'
NODE = UI + 'ChatControllerNode.swift'
EDIT = UI + 'Chat/ChatControllerLoadDisplayNode.swift'
SCREEN = 'submodules/TelegramUI/Components/RichTextAttachmentScreen/Sources/RichTextAttachmentScreen.swift'
MODEL = CORE + 'ChatInputContent/ChatInputContentMedia.swift'
REQUEST = CORE + 'PendingMessages/RequestEditMessage.swift'


class PreviousFiles:
    def __init__(self, source, plan):
        self.source = source
        self.previous = plan['previous']

    def __truediv__(self, name):
        return IOS / self.previous[name] if name in self.previous else self.source / name


def wire_fixture(request, before):
    # Execute both versions of the RPC field selection without contacting Telegram.
    start = request.index('                var flags: Int32 = 1 << 11' if before else '                let plainMessage: String?')
    fields = request[start:request.index('                var effectiveScheduleTime', start)]
    start = request.index('                    var welcomeFlags:')
    welcome = request[start:request.index('                    request = network.request', start)]
    return '''
private enum Api { enum InputMedia: Equatable { case inputMediaEmpty, uploaded }; typealias MessageEntity = Int }
private enum Upload { case media(Api.InputMedia, String), other }
private enum EditMedia { case keep, update }
private struct WirePage { let rawMedia: [MediaId: Media] }
private struct WireArticle { let instantPage: WirePage }
private struct WireMessage { let media: [Media] }
private struct WirePreview { let leadingPreview: Bool }
private func apiTextAttributeEntities(_ entities: [Int], associatedPeers: Int) -> [Int] { entities }
private func wireFields(_ text: String, original: Media?, embedded: Media?, isReplacement: Bool = false, upload: Bool = false, disableUrlPreview: Bool = false) -> (Int32, Int32, String?, Api.InputMedia?) {
    let resolvedRichMessage: Int? = embedded == nil ? nil : 1
    let entities: [Int]? = nil
    let associatedPeers = 0
    let invertMediaAttribute: Int? = nil
    let webpagePreviewAttribute: WirePreview? = nil
    let pendingMediaContent: Upload? = upload ? .media(.uploaded, text) : nil
''' + ('' if before else '''
    let message = WireMessage(media: original.map { [$0] } ?? [])
    let nagramiXEditMedia: EditMedia = upload ? .update : .keep
    let replacementInArticle = isReplacement
    let richText = embedded.map { WireArticle(instantPage: WirePage(rawMedia: [$0.id!: $0])) }
''') + fields + welcome + '''
    return (flags, welcomeFlags, ''' + ('text' if before else 'plainMessage') + ''', inputMedia)
}
'''


def fixture(source, previous, before):
    # Reuse the pinned Document/clipboard/UTF-16 conversion host and its native file regressions.
    code = wire.send_fixture(previous)
    if before:
        return code[:code.index('@main struct WireCaptionSendChecks')] + wire_fixture((previous / REQUEST).read_text(), True) + '''
@main struct Before {
 static func main() {
    let image = TelegramMediaImage()
    let content = ChatInputContent(blocks: [.media(ChatInputMedia(media: image, kind: .image, naturalSize: ChatInputSize(width: 4, height: 3))), .paragraph(ChatInputParagraph(runs: [ChatInputRun(text: "caption")]))])
    precondition(nagramiXComposerCaptionFiles(content, maxCaptionLength: 1024, sendWithoutFormatting: false) == nil)
    let body = wireFields("", original: file(240), embedded: image)
    precondition(body.0 & (1 << 11) != 0 && body.2 == "" && body.3 == nil)
    print("Reproduced native photo route miss and explicit empty caption on a rich edit with an existing file")
 }
}
'''
    menu, screen, model, edit, node = [(source / p).read_text() for p in (MENU, SCREEN, MODEL, EDIT, NODE)]
    for old, new, text in [
            ('func nagramiXComposerCaptionFiles(', 'func nagramiXComposerCaptionMedia(', model),
            ('func nagramiXComposerFileMessages(', 'func nagramiXComposerMediaMessages(', menu),
            ('func nagramiXComposerSendContent(', 'func nagramiXComposerSendContent(', menu),
            ('private func nagramiXDocumentUsesNativeFileCaption(', 'func nagramiXDocumentUsesNativeCaption(', screen),
            ('func nagramiXComposerCaptionMessages(', 'func nagramiXComposerCaptionMessages(', menu),
            ('                        let buildRichTextMessages:', '                        let buildRichTextMessages:', menu)]:
        code = code.replace(block(code, old), block(text, new), 1)
    code += '\n' + block(screen, 'private func mediaIDs(in blocks:') + '\n' + block(screen, 'public func nagramiXDocumentMediaIDs(')
    code += '\nstruct LegacyAssetPickerEnqueueMessage { var message: EnqueueMessage; let uniqueId: String?; let isFile: Bool }\n'
    code += block(menu, 'private func nagramiXPickerCaptionMessages(')
    old_call = next(l for l in code.splitlines() if l.startswith('let nagramiXFileMessages:'))
    call = next(l.strip() for l in node.splitlines() if 'let nagramiXMediaMessages: [EnqueueMessage]' in l)
    code = code.replace(old_call, call).replace('let nagramiXCaptionFiles = files', 'let nagramiXCaptionMedia = files')
    code = code.replace('return nagramiXFileMessages', 'return nagramiXMediaMessages')
    code = code.replace('func send(_ files: [TelegramMediaFile]', 'func send(_ files: [Media]')
    # Add only the underlying media identity/representation and page IO needed by the edit boundary.
    code += '''
extension Media {
 var id: MediaId? {
    if let file = self as? TelegramMediaFile { return file.fileId }
    return self is TelegramMediaImage ? MediaId(901) : nil
 }
}
extension EngineMedia { var id: MediaId? { _asMedia().id } }
extension TelegramMediaImage { var representations: [PixelDimensions] { [] } }
func largestImageRepresentation(_ sizes: [PixelDimensions]) -> (dimensions: PixelDimensions, index: Int)? {
 sizes.first.map { ($0, 0) }
}
extension RichTextMessageAttribute { var fullInstantPage: Int? { nil } }
extension Int { var isComplete: Bool { true } }
'''
    code += '\n' + block(edit, 'private func nagramiXContentIncludingAttachment(')
    code += '\n' + block(edit, 'private func nagramiXEditableCaptionMedia(')
    start = edit.index('                let content: ChatInputContent', edit.index('                let draft = editMessage.inputState.content'))
    end = edit.index('                let richText =', start)
    code += '''
private struct EditMessageFixture { let attributes: [MessageAttribute] }
private struct MediaSpoilerMessageAttribute: MessageAttribute {}
func planEdit(_ draft: ChatInputContent, currentAttachment: Media?, replacement: AnyMediaReference? = nil, above: Bool = false) -> (ChatInputContent, Media?) {
 let message = EditMessageFixture(attributes: [])
 let originalRichText: RichTextMessageAttribute? = nil
 let captionLimit = 1024
 let invertedMediaAttribute: Int? = above ? 1 : nil
''' + edit[start:end] + '''
 return (content, captionMedia)
}
'''
    code = code.replace('@main struct WireCaptionSendChecks', 'struct WireCaptionSendChecks')
    return code + wire_fixture((source / REQUEST).read_text(), False) + (ROOT / 'scripts/tests/NagramiXAttachmentCaptionTests.swift').read_text()


def validate(source, swiftc, work):
    plan = json.loads((IOS / (STAGE + '_patches.json')).read_text())
    for name, digest in plan['outputs'].items():
        assert hashlib.sha256((source / name).read_bytes()).hexdigest() == digest, name
    previous = PreviousFiles(source, plan)
    request = (source / REQUEST).read_text()
    old = (previous / REQUEST).read_text()
    assert 'var flags: Int32 = 1 << 11' in old and 'message: text, media: inputMedia' in old
    assert request.count('message: plainMessage, media: inputMedia') == 2
    assert 'let plainMessage: String? = resolvedRichMessage == nil ? text : nil' in request
    assert 'var flags: Int32 = plainMessage == nil ? 0 : (1 << 11)' in request
    assert 'if plainMessage != nil { welcomeFlags |= (1 << 0) }' in request
    assert request.index('guard case .media? = pendingMediaContent') < request.index('let request: Signal<Api.Updates')
    assert 'return replacementInArticle || richText.instantPage.rawMedia[id] != nil' in request
    assert 'inputMedia = .inputMediaEmpty' in request and 'return .done(accepted)' in request
    controller = (source / (UI + 'ChatController.swift')).read_text()
    menu = (source / MENU).read_text()
    assert 'if captionProvided || !text.isEmpty' in controller and 'captionProvided: caption != nil' in menu
    assert 'let resolvedCaption = pickerCaption == nil ? nil : (pickedCaption ?? inputText)' in menu
    assert 'let result = nagramiXPickerCaptionMessages(items, caption: resolvedCaption)' in menu
    assert 'guard let self, self.presentationInterfaceState.interfaceState.editMessage?.messageId == messageId' in controller
    edit = (source / EDIT).read_text()
    assert edit[edit.index('case .applied:'):].splitlines()[1].strip() == 'closeEdit()'
    subprocess.run([swiftc, '-frontend', '-parse', *[source / n for n in plan['outputs']]], check=True)
    for before in [True, False]:
        test = work / 'Caption.swift'
        test.write_text(fixture(source, previous, before))
        for flags in [[], ['-O']]:
            binary = work / 'caption'
            subprocess.run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors',
                            '-module-cache-path', work / 'cache', *flags, test, '-o', binary], check=True)
            subprocess.run([binary], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--canonical', action='store_true')
    modes.add_argument('--source', type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='attachment-captions-') as name:
        work = Path(name)
        source = args.source
        if args.canonical:
            source = work / 'source'
            canonical_projection(source, STAGE)
        validate(source, args.swiftc, work)
