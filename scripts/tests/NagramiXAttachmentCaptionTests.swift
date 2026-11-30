@main struct AttachmentCaptionChecks {
    static func main() throws {
        try WireCaptionSendChecks.main()
        let caption = "📎 Обновление\n\nПодробности"
        let linkRange = (caption as NSString).range(of: "Подробности")
        let entities = [
            MessageTextEntity(range: 0 ..< 2, type: .Bold),
            MessageTextEntity(range: linkRange.location ..< NSMaxRange(linkRange), type: .TextUrl(url: "https://example.org/post"))
        ]
        let text = chatInputStateStringWithAppliedEntities(caption, entities: entities)
        let photo = TelegramMediaImage()
        let document = file(240)
        let controller = ChatControllerImpl(ChatTextInputState())
        FixtureCaption.context.userLimits.maxCaptionLength = 1024
        storeChatMessageTextInPasteboard(caption, entities: entities)
        let pasted = try DocumentCodec.decode(UIPasteboard.general.items[0][RichTextEditorClipboard.fragmentUTI] as! Data)
        let photoBlock = nagramiXLeadingAttachmentDocument([(mediaID: "photo", naturalSize: CGSize(width: 4, height: 3), kind: .image, caption: [])])
        let expanded = pasted.replacingRange(globalFrom: 0, globalTo: 0, with: photoBlock).document
        let draft = chatInputContent(fromDocument: expanded, resolveEmoji: { _ in nil }, resolveMedia: { _ in .image(photo) })
        let native = nagramiXComposerCaptionMedia(draft, maxCaptionLength: 1024, sendWithoutFormatting: false)!
        let ordinary = OrdinaryCaptionHost().send(native, text)
        let standalone = buildRichTextMessages(controller, expanded, ["photo": .image(photo)], [:], false)!
        for batch in [ordinary, standalone] {
            guard batch.count == 1, case let .message(value, attributes, _, reference, _, _, _, _, _, _) = batch[0] else { fatalError("Expected one native photo post") }
            let actual = attributes.compactMap { $0 as? TextEntitiesMessageAttribute }.flatMap { $0.entities }
            check(reference?.media === photo && value == caption, "the native photo and its complete caption travel together")
            check(entities.allSatisfy(actual.contains), "emoji offsets and named link survive both editors")
        }
        let pickerItem = LegacyAssetPickerEnqueueMessage(message: .message(text: "", attributes: [], inlineStickers: [:], mediaReference: .standalone(media: photo), threadId: 7, replyToMessageId: nil, replyToStoryId: nil, localGroupingKey: 10, correlationId: 11, bubbleUpEmojiOrStickersets: []), uniqueId: "asset", isFile: false)
        let picked = nagramiXPickerCaptionMessages([pickerItem, pickerItem], caption: text)
        guard case let .message(firstText, firstAttributes, _, firstRef, thread, _, _, group, correlation, _) = picked[0].message,
              case let .message(lastText, _, _, _, _, _, _, _, _, _) = picked[1].message else { fatalError("Missing selected photo") }
        check(firstText == caption && firstRef?.media === photo && lastText.isEmpty, "missing picker caption is restored exactly once")
        check(firstAttributes.compactMap { $0 as? TextEntitiesMessageAttribute }.first?.entities.contains(entities[1]) == true, "picker fallback keeps the URL entity")
        check(thread == 7 && group == 10 && correlation == 11 && picked[0].uniqueId == "asset", "preserve picker metadata")
        let preserved = nagramiXPickerCaptionMessages(picked, caption: NSAttributedString(string: "older"))
        if case let .message(value, _, _, _, _, _, _, _, _, _) = preserved[0].message { check(value == caption, "picker edits take priority") }
        for empty in [nil, NSAttributedString(string: "")] as [NSAttributedString?] {
            let cleared = nagramiXPickerCaptionMessages([pickerItem], caption: empty)
            if case let .message(value, _, _, _, _, _, _, _, _, _) = cleared[0].message { check(value.isEmpty, "an empty caption remains empty") }
        }
        let first = planEdit(draft, currentAttachment: nil)
        check(first.1 === photo, "add photo with caption to an existing text post")
        let additive = planEdit(draft, currentAttachment: document)
        check(additive.1 == nil && additive.0.allMedia.map { $0.id } == [document.fileId, photo.id], "retain the original IPA and the added photo in one rich edit")
        check(attributedString(from: additive.0).string == caption, "the rich edit retains both paragraphs")
        check(generateChatInputTextEntities(attributedString(from: additive.0)).contains(entities[1]), "named link retained in rich article")
        let fileDraft = nagramiXComposerFileDraft(ChatTextInputState(inputText: text), files: [document], caption: nil, initialState: nil)!.content
        let photoWithFile = planEdit(fileDraft, currentAttachment: photo)
        check(photoWithFile.1 == nil && photoWithFile.0.allMedia.map { $0.id } == [photo.id, document.fileId], "adding a document to a photo retains both")
        check(attributedString(from: photoWithFile.0).string == caption, "the reverse edit also retains the caption")
        check(planEdit(draft, currentAttachment: document, above: true).0.allMedia.map { $0.id } == [photo.id, document.fileId], "caption above original media preserves ordering")
        check(planEdit(additive.0, currentAttachment: document).0.allMedia.count == 2, "repeat an edit without cloning the original file")
        check(nagramiXComposerCaptionMedia(draft, maxCaptionLength: 4, sendWithoutFormatting: false) == nil, "overlength captions retain the rich route")
        check(buildRichTextMessages(controller, expanded, [:], [:], true) == nil, "unresolved attachments cannot become a text-only post")
        let richWire = wireFields("", original: document, embedded: document)
        check(richWire.0 & (1 << 11) == 0 && richWire.0 & (1 << 23) != 0 && richWire.2 == nil, "rich edits omit the plain-message field")
        check(richWire.0 & (1 << 14) != 0 && richWire.3 == .inputMediaEmpty, "transfer the original attachment in the same rich edit")
        check(richWire.1 & 1 == 0 && richWire.1 & (1 << 4) != 0, "welcome edits also omit the empty caption")
        check(wireFields("", original: document, embedded: photo).3 == nil, "keep native media that the article does not contain")
        check(wireFields("", original: document, embedded: photo, isReplacement: true).3 == .inputMediaEmpty, "explicit picker replacement may supersede old media")
        let nativeWire = wireFields(caption, original: nil, embedded: nil, upload: true)
        check(nativeWire.2 == caption && nativeWire.3 == .uploaded && nativeWire.0 & (1 << 11) != 0, "native replacement carries caption and media together")
        print("Verified photo and document captions, formatted text, additive edits and repeated saves")
    }
}
