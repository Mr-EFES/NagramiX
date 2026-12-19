// The validator inserts the production matcher. These adapters model decoded page
// blocks and their resolved media without a Postbox or Telegram network connection.
struct MediaId: Hashable {
    let namespace: Int
    let id: Int
}

enum InstantPageBlock: Equatable {
    case paragraph(String)
    case attachment(MediaId)

    init(apiBlock: Self) {
        self = apiBlock
    }
}

struct Media {
    let id: MediaId?
}

struct InstantPage {
    let blocks: [InstantPageBlock]
    let rawMedia: [MediaId: Media]
    let isComplete: Bool
    var rtl = false
    var url = ""
    var views: Int32? = nil
}

struct RichTextMessageAttribute {
    let instantPage: InstantPage
    var fullInstantPage: InstantPage? = nil
}

struct Upload {
    let blocks: [InstantPageBlock]
}

enum ResolvedRichMessage {
    case inputRichMessage(Upload)
}

struct ChatInputContent: Equatable {
    let blocks: [InstantPageBlock]

    var allMedia: [Media] {
        self.blocks.compactMap {
            guard case let .attachment(id) = $0 else { return nil }
            return Media(id: id)
        }
    }

    var plainText: String {
        self.blocks.compactMap {
            guard case let .paragraph(text) = $0 else { return nil }
            return text
        }.joined(separator: "\n")
    }
}

func chatInputContent(fromInstantPage page: InstantPage) -> ChatInputContent {
    ChatInputContent(blocks: page.blocks.compactMap { block in
        guard case let .attachment(id) = block else { return block }
        return page.rawMedia[id]?.id.map { .attachment($0) }
    })
}

@main struct RichEditAcknowledgmentTests {
    static func main() {
        let photo = MediaId(namespace: 0, id: 21)
        let zip = MediaId(namespace: 5, id: 17)
        let localZip = MediaId(namespace: 6, id: 7)
        let otherZip = MediaId(namespace: 5, id: 72)
        let paragraph = InstantPageBlock.paragraph("NagramiX 1.3")
        let details = InstantPageBlock.paragraph("Что нового")
        let draft = [InstantPageBlock.attachment(photo), paragraph, .paragraph(""), details, .attachment(localZip)]
        let sent = [InstantPageBlock.attachment(photo), paragraph, .paragraph(""), details, .attachment(zip)]
        let normalized = [InstantPageBlock.attachment(photo), paragraph, details, .attachment(zip)]
        let richText: RichTextMessageAttribute? = RichTextMessageAttribute(instantPage: InstantPage(
            blocks: draft, rawMedia: [photo: Media(id: photo), localZip: Media(id: localZip)], isComplete: true
        ))
        let resolvedRichMessage: ResolvedRichMessage? = .inputRichMessage(Upload(blocks: sent))
        // RICH_EDIT_CONFIRMATION

        func response(_ blocks: [InstantPageBlock], complete: Bool = true, includesZip: Bool = true) -> InstantPage {
            var media = [photo: Media(id: photo), otherZip: Media(id: otherZip)]
            if includesZip {
                media[zip] = Media(id: zip)
            }
            return InstantPage(blocks: blocks, rawMedia: media, isComplete: complete)
        }

        let applied = richEditConfirmation(RichTextMessageAttribute(instantPage: response(normalized)))
        precondition(applied.attachments && !applied.document, "A successful edit can normalize paragraphs")

        let exact = richEditConfirmation(RichTextMessageAttribute(instantPage: response(sent)))
        precondition(exact.attachments && exact.document, "An exact echo also confirms a no-op retry")

        let preview = response([.attachment(photo), paragraph], complete: false)
        precondition(!richEditConfirmation(RichTextMessageAttribute(instantPage: preview)).attachments)
        let full = RichTextMessageAttribute(instantPage: preview, fullInstantPage: response(normalized))
        precondition(richEditConfirmation(full).attachments && !richEditConfirmation(full).document)
        precondition(!richEditConfirmation(nil).attachments)
        for wrong in [
            response([.attachment(photo), paragraph, details, .attachment(otherZip)]),
            response([.attachment(zip), paragraph, details, .attachment(photo)]),
            response(normalized + [.attachment(zip)]),
            response(normalized, includesZip: false),
            response([.attachment(photo), paragraph, details])
        ] {
            let result = richEditConfirmation(RichTextMessageAttribute(instantPage: wrong))
            precondition(!result.attachments && !result.document, "Reject missing, extra, reordered, and different attachments")
        }
        print("Rich edit acknowledgment verified for normalized text, full and partial replies, media IDs and no-op retries")
    }
}
