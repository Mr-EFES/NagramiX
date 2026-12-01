@main struct AttachmentRoundtripTests {
    static func main() throws {
        try AttachmentCaptionChecks.main()

        let caption = NSAttributedString(string: "Пост 📎\n\nПодробности")
        let document = file(810)
        let video = file(812)
        video.isVideo = true
        let photo = TelegramMediaImage()
        let plain = ChatTextInputState(inputText: caption)
        let draft = nagramiXComposerFileDraft(plain, files: [document], caption: nil, initialState: nil)!
        func picked(_ media: Media, text: String = "") -> LegacyAssetPickerEnqueueMessage {
            LegacyAssetPickerEnqueueMessage(message: .message(text: text, attributes: [], inlineStickers: [:],
                mediaReference: .standalone(media: media), threadId: nil, replyToMessageId: nil, replyToStoryId: nil,
                localGroupingKey: nil, correlationId: nil, bubbleUpEmojiOrStickersets: []), uniqueId: nil, isFile: false)
        }
        let mixed = nagramiXDraftWithPickedMedia(draft, items: [picked(photo), picked(video)], caption: nil)!
        check(mixed.inputText == caption, "picker with no caption preserves the post")
        check(mixed.content.allMedia.map { $0.id } == [document.fileId, photo.id, video.fileId], "gallery extends the existing document")
        check(nagramiXComposerCaptionMedia(mixed.content, maxCaptionLength: 1024, sendWithoutFormatting: false) == nil,
              "an IPA and visual media keep the rich post instead of an invalid album")
        check(nagramiXCompatibleCaptionAlbum([photo, video]), "photo and video can use one native album")
        check(!nagramiXCompatibleCaptionAlbum([document, video]), "document and video cannot share a native album")
        let album = nagramiXDraftWithPickedMedia(plain, items: [picked(photo), picked(video)], caption: nil, captionAbove: true)!
        let output = nagramiXComposerCaptionMessages(album.content, caption: caption, maxCaptionLength: 1024,
                                                     sendWithoutFormatting: false, threadId: nil, replyTo: nil)!
        var texts: [String] = []
        var groups: [Int64?] = []
        for message in output {
            if case let .message(text, attrs, _, _, _, _, _, group, _, _) = message {
                texts.append(text)
                groups.append(group)
                check(attrs.contains { $0 is InvertMediaMessageAttribute }, "caption above media")
            }
        }
        check(groups.count == 2 && groups[0] != nil && groups[0] == groups[1] && texts == ["", caption.string],
              "one album carries the text exactly once")
        let labelled = nagramiXDraftWithPickedMedia(draft, items: [picked(photo, text: "Фото"), picked(video, text: "Видео")], caption: caption)!
        let labels = labelled.content.blocks.compactMap { block -> String? in
            if case let .media(media) = block { return media.caption.map { $0.text }.joined() }
            return nil
        }
        check(labels == ["", "Фото", "Видео"], "keep each individual caption")
        check(nagramiXPickerDraft(draft, caption: caption)?.content == draft.content, "repeated save preserves the document")
        let short = nagramiXComposerFileDraft(ChatTextInputState(inputText: NSAttributedString(string: "Текст 📎")), files: [document], caption: nil, initialState: nil)!
        let changed = nagramiXPickerDraft(short, caption: NSAttributedString(string: "Новый текст 📎"))!
        check(changed.inputText.string == "Новый текст 📎" && changed.content.allMedia.first?.id == document.fileId, "caption replacement keeps media")
        let empty = nagramiXPickerDraft(short, caption: NSAttributedString(string: ""))!
        check(empty.inputText.length == 0 && empty.content.allMedia.count == 1, "explicit caption removal only removes text")
        let replaced = nagramiXReplacingAttachment(in: mixed.content, originalID: document.fileId, with: video)!
        check(replaced.allMedia.map { $0.id } == [video.fileId, photo.id, video.fileId] && replaced.plainText == mixed.content.plainText, "replace only the addressed block")
        check(nagramiXReplacingAttachment(in: replaced, originalID: document.fileId, with: photo) == nil, "an obsolete target does not replace another attachment")
        check(nagramiXDraftWithPickedMedia(draft, items: [], caption: caption) == nil, "empty picker cannot clear a draft")
        print("Verified mixed photo/video/document posts, individual captions, replacement, cancellation and repeated saves")
    }
}
