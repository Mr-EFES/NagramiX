struct MediaId: Hashable {
    let namespace: Int
    let id: Int64
}

enum ArticleBlock: Equatable {
    case document(Int64), photo(Int64), paragraph(String, namedLink: String)
}

enum DraftBlock {
    case document(MediaId), photo(MediaId), paragraph(String, namedLink: String)

    func apiInputBlock(mediaIdRemap: [MediaId: Int64]) -> ArticleBlock? {
        switch self {
        case let .document(id):
            return .document(mediaIdRemap[id] ?? id.id)
        case let .photo(id):
            return .photo(mediaIdRemap[id] ?? id.id)
        case let .paragraph(text, link):
            return .paragraph(text, namedLink: link)
        }
    }
}

struct InstantPage {
    let blocks: [DraftBlock]
    let rtl: Bool
}

enum Api {
    typealias InputPhoto = Int64
    typealias InputDocument = Int64
    typealias InputUser = Int64

    enum InputRichMessage: Equatable {
        struct Cons_inputRichMessage: Equatable {
            let flags: Int32
            let blocks: [ArticleBlock]
            let photos: [InputPhoto]?
            let documents: [InputDocument]?
            let users: [InputUser]?
        }

        case inputRichMessage(Cons_inputRichMessage)
    }
}

enum PendingMessageUploadedContent: Equatable {
    case text(String), media(String), richMessage(Api.InputRichMessage)
}

struct OutboxContent {
    let content: PendingMessageUploadedContent
    let resolvedRichMessage: Api.InputRichMessage?
}

func route(_ content: OutboxContent) -> PendingMessageUploadedContent {
    // OUTBOX_ROUTE
    return sendContent
}

// ASSEMBLY

@main struct ArticleMediaDelivery {
    static func main() {
        let photo = MediaId(namespace: 1, id: 11)
        let file = MediaId(namespace: 2, id: 11)
        let first = "Смотрите материалы"
        let edit = "Обновлённые материалы"
        let link = "https://example.com/materials"
        let original = InstantPage(blocks: [.document(file), .photo(photo), .paragraph(first, namedLink: link)], rtl: false)
        let edited = InstantPage(blocks: [.document(file), .photo(photo), .paragraph(edit, namedLink: link)], rtl: false)
        let uploaded: [MediaId: UploadedRichMedia] = [
            photo: .photo(20, cloudId: 20), file: .document(90, cloudId: 90)
        ]
        let sent = assembleInputRichMessage(instantPage: original, uploadedMedia: uploaded, users: [])
        if case let .inputRichMessage(value) = sent {
            precondition(value.flags == (1 << 2) | (1 << 3))
            precondition(value.blocks == [.document(90), .photo(20), .paragraph(first, namedLink: link)])
            precondition(value.photos == [20] && value.documents == [90])
        }
        precondition(route(OutboxContent(content: .richMessage(sent), resolvedRichMessage: nil)) == .richMessage(sent))
        precondition(route(OutboxContent(content: .media(link), resolvedRichMessage: sent)) == .richMessage(sent))
        precondition(route(OutboxContent(content: .media("single-file"), resolvedRichMessage: nil)) == .media("single-file"))
        precondition(route(OutboxContent(content: .text(first), resolvedRichMessage: nil)) == .text(first))

        var refreshed = uploaded
        refreshed[file] = .document(91, cloudId: 91)
        refreshed[photo] = .photo(21, cloudId: 21)
        let retried = assembleInputRichMessage(instantPage: original, uploadedMedia: refreshed, users: [])
        if case let .inputRichMessage(value) = retried {
            precondition(value.blocks == [.document(91), .photo(21), .paragraph(first, namedLink: link)])
            precondition(value.photos == [21] && value.documents == [91])
        }
        precondition(route(OutboxContent(content: .media(link), resolvedRichMessage: retried)) == .richMessage(retried))

        let savedEdit = assembleInputRichMessage(instantPage: edited, uploadedMedia: refreshed, users: [])
        if case let .inputRichMessage(value) = savedEdit {
            precondition(value.blocks == [.document(91), .photo(21), .paragraph(edit, namedLink: link)])
            precondition(value.photos == [21] && value.documents == [91])
        }
        print("12 article checks for ordered photo/file/text, link preview routing, retry and edit")
    }
}
