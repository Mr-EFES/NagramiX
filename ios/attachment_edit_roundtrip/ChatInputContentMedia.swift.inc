import Foundation
import Postbox

public extension ChatInputContent {
    /// Every medium this content references, anywhere — including inside blockquotes and details.
    /// Order is document order; duplicates are NOT removed (callers that need a set deduplicate by
    /// `EngineMedia.Id`).
    var allMedia: [EngineMedia] {
        var result: [EngineMedia] = []
        ChatInputContent.collectMedia(in: self.blocks, into: &result)
        return result
    }

    private static func collectMedia(in blocks: [ChatInputBlock], into result: inout [EngineMedia]) {
        for block in blocks {
            switch block {
            case let .media(media):
                for item in media.items {
                    result.append(EngineMedia(item.media))
                }
            case let .blockQuote(quote):
                collectMedia(in: quote.content.blocks, into: &result)
            case let .details(details):
                collectMedia(in: details.content.blocks, into: &result)
            case .table:
                // A ChatInputTableCell holds `runs: [ChatInputRun]`, not nested blocks, so a table
                // cannot contain media on this side. (The EDITOR's TableBlock.Cell does have
                // `blocks` — hence the different walk in RichTextAttachmentScreen. Do not copy one
                // into the other.)
                break
            case .paragraph, .code, .pullQuote, .buttonRow:
                break
            }
        }
    }
}

public func nagramiXCompatibleCaptionAlbum(_ media: [Media]) -> Bool {
    guard (2 ... 10).contains(media.count) else { return false }
    enum Group { case visual, music, document }
    func group(_ item: Media) -> Group? {
        if item is TelegramMediaImage { return .visual }
        guard let file = item as? TelegramMediaFile,
              !file.isVoice, !file.isInstantVideo, !file.isSticker, !file.isAnimated else { return nil }
        if file.isVideo { return .visual }
        return file.isMusic ? .music : .document
    }
    guard let first = media.first, let kind = group(first) else { return false }
    return media.dropFirst().allSatisfy { group($0) == kind }
}

// A single photo or a group of compatible files can carry an ordinary Telegram caption.
// Styled layouts, inline media captions and long posts keep the native rich-message route.
public func nagramiXComposerCaptionMedia(_ content: ChatInputContent, maxCaptionLength: Int, sendWithoutFormatting: Bool) -> [Media]? {
    var text = content
    text.blocks.removeAll()
    var attachments: [Media] = []
    var reachedText = false
    var trailingFiles = false
    for block in content.blocks {
        if case let .media(media) = block {
            if reachedText {
                // A native caption can have all files before OR after its text.
                // Files between two text regions keep their explicit rich layout.
                guard attachments.isEmpty || trailingFiles else { return nil }
                trailingFiles = true
            }
            guard !media.items.isEmpty, media.caption.isEmpty, media.displayWidth == nil,
                  media.alignment == .center, media.displayMode == .mosaic else {
                return nil
            }
            for item in media.items {
                guard !item.isSpoiler else { return nil }
                switch (item.media, item.kind) {
                case (is TelegramMediaImage, .image), (is TelegramMediaFile, .document),
                     (is TelegramMediaFile, .audio), (is TelegramMediaFile, .video):
                    attachments.append(item.media)
                default:
                    return nil
                }
            }
        } else {
            guard !trailingFiles else {
                return nil
            }
            reachedText = true
            text.blocks.append(block)
        }
    }
    let files = attachments.compactMap { $0 as? TelegramMediaFile }
    guard !attachments.isEmpty, attachments.count == content.allMedia.count,
          attachments.count == 1 || nagramiXCompatibleCaptionAlbum(attachments),
          text.length <= maxCaptionLength,
          !files.contains(where: { $0.isInstantVideo }) || (files.count == 1 && text.length == 0),
          sendWithoutFormatting || text.isEntityExpressible(options: []) else {
        return nil
    }
    return attachments
}
