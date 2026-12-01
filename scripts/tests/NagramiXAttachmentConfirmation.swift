// Host Telegram's request/result boundary. The validator supplies the production confirmation functions.
struct MediaId: Equatable { let namespace: Int32; let id: Int }
class Media { let id: MediaId?; init(_ id: MediaId) { self.id = id } }
final class TelegramMediaFile: Media {}
final class TelegramMediaImage: Media {}
enum Namespaces { enum Media { static let CloudFile: Int32 = 5; static let CloudImage: Int32 = 0 } }
struct Reference { let media: Media }
enum Edit { case keep, update(Reference) }
struct PageBlock: Equatable { var text: String; var id: Int? }
typealias InstantPageBlock = PageBlock
extension PageBlock { init(apiBlock: PageBlock) { self = apiBlock } }
struct InstantPage {
    var blocks: [PageBlock]; let rawMedia: [Int: Media]; let isComplete: Bool
    var rtl = false; var url = ""; var views: Int32? = nil
}
struct RichTextMessageAttribute { let instantPage: InstantPage; var fullInstantPage: InstantPage? = nil }
struct Upload { let blocks: [PageBlock] }
enum Input { case inputRichMessage(Upload) }
struct Content: Equatable {
    let blocks: [PageBlock]; let plainText: String; let allMedia: [MediaId]
}
func chatInputContent(fromInstantPage page: InstantPage) -> Content {
    Content(blocks: page.blocks, plainText: page.blocks.map { $0.text }.joined(),
            allMedia: page.blocks.compactMap { $0.id.flatMap { page.rawMedia[$0]?.id } })
}
@main struct Confirmations {
    static func main() {
        let local = TelegramMediaFile(MediaId(namespace: 1, id: 8))
        let cloud = TelegramMediaFile(MediaId(namespace: 5, id: 17))
        let photo = TelegramMediaImage(MediaId(namespace: 0, id: 23))
        let other = TelegramMediaFile(MediaId(namespace: 5, id: 72))
        let text = "Текст 📎"
        let forceReupload = false
        var nagramiXEditMedia = Edit.update(Reference(media: cloud))
        let blocks = [PageBlock(text: text, id: 17), PageBlock(text: "", id: 23)]
        let original = InstantPage(blocks: [PageBlock(text: text, id: 8), blocks[1]], rawMedia: [8: local, 23: photo], isComplete: true)
        let richText: RichTextMessageAttribute? = RichTextMessageAttribute(instantPage: original)
        let resolvedRichMessage: Input? = .inputRichMessage(Upload(blocks: blocks))
        // PRODUCTION_CONFIRMATIONS
        precondition(confirmsNative(text: text, media: [cloud]))
        precondition(!confirmsNative(text: "", media: [cloud]))
        precondition(!confirmsNative(text: text, media: [other]))
        nagramiXEditMedia = .update(Reference(media: local))
        precondition(confirmsNative(text: text, media: [cloud]) && !confirmsNative(text: text, media: [photo]))
        func page(_ blocks: [PageBlock], complete: Bool = true) -> InstantPage {
            InstantPage(blocks: blocks, rawMedia: [17: cloud, 23: photo, 72: other], isComplete: complete)
        }
        let truncated = page([blocks[0]], complete: false)
        precondition(!confirms(RichTextMessageAttribute(instantPage: truncated)))
        precondition(confirms(RichTextMessageAttribute(instantPage: truncated, fullInstantPage: page(blocks))))
        precondition(!confirms(RichTextMessageAttribute(instantPage: page([blocks[0]]))))
        precondition(!confirms(RichTextMessageAttribute(instantPage: page([PageBlock(text: text, id: 72), blocks[1]]))))
        precondition(!confirms(RichTextMessageAttribute(instantPage: page(blocks.reversed()))))
        precondition(!confirms(nil))
        print("Verified native caption, cloud identity and full rich-edit confirmation")
    }
}
