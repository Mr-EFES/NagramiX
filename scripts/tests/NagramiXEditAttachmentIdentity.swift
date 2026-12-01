// Host Telegram's upload and edit envelopes. The validator inserts the production Swift functions.
struct MediaId: Equatable { let namespace: Int32; let id: Int64 }
enum Namespaces { enum Media { static let CloudFile: Int32 = 5; static let CloudImage: Int32 = 0 } }
class Media { let id: MediaId?; init(_ id: MediaId) { self.id = id } }
final class TelegramMediaFile: Media {}
final class TelegramMediaImage: Media {}
struct Reference { let media: Media }
enum Edit { case keep, update(Reference) }
enum Api {
    struct Id { let id: Int64 }
    enum InputPhoto { case inputPhoto(Id), inputPhotoEmpty }
    enum InputDocument { case inputDocument(Id), inputDocumentEmpty }
    struct Photo { let id: InputPhoto }
    struct Document { let id: InputDocument }
    enum InputMedia { case inputMediaPhoto(Photo), inputMediaDocument(Document), inputMediaEmpty }
}

// RESOLVED_ID
// CONFIRMED_ATTACHMENT

@main struct EditIdentity {
    static func main() {
        let local = TelegramMediaFile(MediaId(namespace: 1, id: -4))
        let old = TelegramMediaFile(MediaId(namespace: Namespaces.Media.CloudFile, id: 21))
        let uploaded = TelegramMediaFile(MediaId(namespace: Namespaces.Media.CloudFile, id: 89))
        let photo = TelegramMediaImage(MediaId(namespace: Namespaces.Media.CloudImage, id: 89))
        let text = "📎 Подпись"
        var nagramiXEditMedia = Edit.update(Reference(media: local))
        var forceReupload = false
        // PRIOR_CONFIRMATION
        precondition(confirmsNative(text: text, media: [old]))
        nagramiXEditMedia = .update(Reference(media: uploaded))
        forceReupload = true
        precondition(confirmsNative(text: text, media: [old]))

        let expected = nagramiXEditAttachmentId(.inputMediaDocument(.init(id: .inputDocument(.init(id: 89)))))!
        let expectedPhoto = nagramiXEditAttachmentId(.inputMediaPhoto(.init(id: .inputPhoto(.init(id: 89)))))!
        precondition(nagramiXConfirmedAttachment(expected, caption: text, savedText: text, media: [old]) == nil)
        precondition(nagramiXConfirmedAttachment(expected, caption: text, savedText: nil, media: []) == nil)
        precondition(nagramiXConfirmedAttachment(expected, caption: text, savedText: "", media: [uploaded]) == nil)
        precondition(nagramiXConfirmedAttachment(expected, caption: text, savedText: text, media: [photo]) == nil)
        precondition(nagramiXConfirmedAttachment(expectedPhoto, caption: text, savedText: text, media: [uploaded]) == nil)
        precondition(nagramiXConfirmedAttachment(expected, caption: text, savedText: text, media: [old, uploaded]) === uploaded)
        precondition(nagramiXConfirmedAttachment(expectedPhoto, caption: "", savedText: "", media: [photo]) === photo)
        precondition(nagramiXConfirmedAttachment(expected, caption: text, savedText: text, media: [uploaded]) === uploaded)
        precondition(nagramiXEditAttachmentId(nil) == nil && nagramiXEditAttachmentId(.inputMediaEmpty) == nil)
        precondition(nagramiXEditAttachmentId(.inputMediaDocument(.init(id: .inputDocumentEmpty))) == nil)
        precondition(nagramiXEditAttachmentId(.inputMediaPhoto(.init(id: .inputPhotoEmpty))) == nil)
        print("Reproduced both stale-file acknowledgements and verified exact photo/document ID, caption and cache target.")
    }
}
