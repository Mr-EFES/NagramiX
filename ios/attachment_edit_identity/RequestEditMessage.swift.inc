import Foundation
import Postbox
import SwiftSignalKit
internal import TelegramApi
import MtProtoKit


public enum RequestEditMessageMedia : Equatable {
    case keep
    case update(AnyMediaReference)
}

public enum RequestEditMessageResult {
    case progress(Float)
    case done(Bool)
}

private enum RequestEditMessageInternalError {
    case error(RequestEditMessageError)
    case invalidReference
}

public enum RequestEditMessageError {
    case generic
    case restricted
    case textTooLong
    case invalidGrouping
}

/// Named URL entities keep their destination but do not acquire a webpage card.
public func nagramiXHasNamedLinkEntities(_ entities: [MessageTextEntity]) -> Bool {
    return entities.contains { entity in
        if case let .TextUrl(url) = entity.type { return !entity.range.isEmpty && !url.isEmpty }
        return false
    }
}

func _internal_requestEditMessage(account: Account, messageId: MessageId, text: String, media: RequestEditMessageMedia, entities: TextEntitiesMessageAttribute?, richText: RichTextMessageAttribute?, inlineStickers: [MediaId: Media], webpagePreviewAttribute: WebpagePreviewMessageAttribute?, disableUrlPreview: Bool, scheduleInfoAttribute: OutgoingScheduleInfoMessageAttribute?, invertMediaAttribute: InvertMediaMessageAttribute?) -> Signal<RequestEditMessageResult, RequestEditMessageError> {
    return requestEditMessage(accountPeerId: account.peerId, postbox: account.postbox, network: account.network, stateManager: account.stateManager, transformOutgoingMessageMedia: account.transformOutgoingMessageMedia, messageMediaPreuploadManager: account.messageMediaPreuploadManager, mediaReferenceRevalidationContext: account.mediaReferenceRevalidationContext, messageId: messageId, text: text, media: media, entities: entities, richText: richText, inlineStickers: inlineStickers, webpagePreviewAttribute: webpagePreviewAttribute, disableUrlPreview: disableUrlPreview, scheduleInfoAttribute: scheduleInfoAttribute, invertMediaAttribute: invertMediaAttribute)
}

func requestEditMessage(accountPeerId: PeerId, postbox: Postbox, network: Network, stateManager: AccountStateManager, transformOutgoingMessageMedia: TransformOutgoingMessageMedia?, messageMediaPreuploadManager: MessageMediaPreuploadManager, mediaReferenceRevalidationContext: MediaReferenceRevalidationContext, messageId: MessageId, text: String, media: RequestEditMessageMedia, entities: TextEntitiesMessageAttribute?, richText: RichTextMessageAttribute?, inlineStickers: [MediaId: Media], webpagePreviewAttribute: WebpagePreviewMessageAttribute?, disableUrlPreview: Bool, scheduleInfoAttribute: OutgoingScheduleInfoMessageAttribute?, invertMediaAttribute: InvertMediaMessageAttribute?) -> Signal<RequestEditMessageResult, RequestEditMessageError> {
    return requestEditMessageInternal(accountPeerId: accountPeerId, postbox: postbox, network: network, stateManager: stateManager, transformOutgoingMessageMedia: transformOutgoingMessageMedia, messageMediaPreuploadManager: messageMediaPreuploadManager, mediaReferenceRevalidationContext: mediaReferenceRevalidationContext, messageId: messageId, text: text, media: media, entities: entities, richText: richText, inlineStickers: inlineStickers, webpagePreviewAttribute: webpagePreviewAttribute, invertMediaAttribute: invertMediaAttribute, disableUrlPreview: disableUrlPreview, scheduleInfoAttribute: scheduleInfoAttribute, forceReupload: false)
    |> `catch` { error -> Signal<RequestEditMessageResult, RequestEditMessageInternalError> in
        if case .invalidReference = error {
            return requestEditMessageInternal(accountPeerId: accountPeerId, postbox: postbox, network: network, stateManager: stateManager, transformOutgoingMessageMedia: transformOutgoingMessageMedia, messageMediaPreuploadManager: messageMediaPreuploadManager, mediaReferenceRevalidationContext: mediaReferenceRevalidationContext, messageId: messageId, text: text, media: media, entities: entities, richText: richText, inlineStickers: inlineStickers, webpagePreviewAttribute: webpagePreviewAttribute, invertMediaAttribute: invertMediaAttribute, disableUrlPreview: disableUrlPreview, scheduleInfoAttribute: scheduleInfoAttribute, forceReupload: true)
        } else {
            return .fail(error)
        }
    }
    |> mapError { error -> RequestEditMessageError in
        switch error {
            case let .error(error):
                return error
            default:
                return .generic
        }
    }
}

// editMessage and MESSAGE_NOT_MODIFIED must both refer to the attachment submitted in the RPC.
private func nagramiXEditAttachmentId(_ input: Api.InputMedia?) -> MediaId? {
    switch input {
    case let .inputMediaPhoto(photo)?:
        guard case let .inputPhoto(id) = photo.id else { return nil }
        return MediaId(namespace: Namespaces.Media.CloudImage, id: id.id)
    case let .inputMediaDocument(document)?:
        guard case let .inputDocument(id) = document.id else { return nil }
        return MediaId(namespace: Namespaces.Media.CloudFile, id: id.id)
    default:
        return nil
    }
}

private func nagramiXConfirmedAttachment(_ id: MediaId, caption: String, savedText: String?, media: [Media]) -> Media? {
    guard savedText == caption else { return nil }
    return media.first { $0.id == id }
}

private func requestEditMessageInternal(accountPeerId: PeerId, postbox: Postbox, network: Network, stateManager: AccountStateManager, transformOutgoingMessageMedia: TransformOutgoingMessageMedia?, messageMediaPreuploadManager: MessageMediaPreuploadManager, mediaReferenceRevalidationContext: MediaReferenceRevalidationContext, messageId: MessageId, text: String, media: RequestEditMessageMedia, entities: TextEntitiesMessageAttribute?, richText: RichTextMessageAttribute?, inlineStickers: [MediaId: Media], webpagePreviewAttribute: WebpagePreviewMessageAttribute?, invertMediaAttribute: InvertMediaMessageAttribute?, disableUrlPreview: Bool, scheduleInfoAttribute: OutgoingScheduleInfoMessageAttribute?, forceReupload: Bool) -> Signal<RequestEditMessageResult, RequestEditMessageInternalError> {
    let disableUrlPreview = disableUrlPreview || nagramiXHasNamedLinkEntities(entities?.entities ?? [])
    let webpagePreviewAttribute = disableUrlPreview ? nil : webpagePreviewAttribute
    let replacementInArticle: Bool
    if case let .update(reference) = media, let id = reference.media.id {
        replacementInArticle = richText?.instantPage.rawMedia[id] != nil
    } else {
        replacementInArticle = false
    }
    let nagramiXEditMedia: RequestEditMessageMedia = {
        if replacementInArticle { return .keep }
        if disableUrlPreview, case let .update(reference) = media, reference.media is TelegramMediaWebpage { return .keep }
        return media
    }()
    let uploadedMedia: Signal<PendingMessageUploadedContentResult?, NoError>
    switch nagramiXEditMedia {
    case .keep:
        uploadedMedia = .single(.progress(PendingMessageUploadedContentProgress(progress: 0.0)))
        |> then(.single(nil))
    case let .update(media):
        let generateUploadSignal: (Bool) -> Signal<PendingMessageUploadedContentResult, PendingMessageUploadError>? = { forceReupload in
            let augmentedMedia = augmentMediaWithReference(media)
            var attributes: [MessageAttribute] = []
            if let webpagePreviewAttribute = webpagePreviewAttribute {
                attributes.append(webpagePreviewAttribute)
            }
            if let invertMediaAttribute {
                attributes.append(invertMediaAttribute)
            }
            // Use the uploader's pre-resolved reference path for editable attachments.
            // This obtains the new cloud ID before editing, including when a stale reference is retried.
            let resolveAttachmentId = augmentedMedia is TelegramMediaImage || augmentedMedia is TelegramMediaFile
            return mediaContentToUpload(accountPeerId: accountPeerId, network: network, postbox: postbox, auxiliaryMethods: stateManager.auxiliaryMethods, transformOutgoingMessageMedia: transformOutgoingMessageMedia, messageMediaPreuploadManager: messageMediaPreuploadManager, revalidationContext: mediaReferenceRevalidationContext, forceReupload: forceReupload, isGrouped: resolveAttachmentId, passFetchProgress: false, forceNoBigParts: false, peerId: messageId.peerId, media: augmentedMedia, text: "", autoremoveMessageAttribute: nil, autoclearMessageAttribute: nil, messageId: nil, attributes: attributes, mediaReference: nil, explicitPartialReference: nil)
        }
        if let todo = media.media as? TelegramMediaTodo {
            var flags: Int32 = 0
            if todo.flags.contains(.othersCanAppend) {
                flags |= 1 << 0
            }
            if todo.flags.contains(.othersCanComplete) {
                flags |= 1 << 1
            }
            let inputTodo = Api.InputMedia.inputMediaTodo(.init(todo: .todoList(.init(flags: flags, title: .textWithEntities(.init(text: todo.text, entities: apiEntitiesFromMessageTextEntities(todo.textEntities, associatedPeers: SimpleDictionary()))), list: todo.items.map { $0.apiItem }))))
            uploadedMedia = .single(.content(PendingMessageUploadedContentAndReuploadInfo(content: .media(inputTodo, text), reuploadInfo: nil, cacheReferenceKey: nil)))
        }
        else if let uploadSignal = generateUploadSignal(forceReupload) {
            uploadedMedia = .single(.progress(PendingMessageUploadedContentProgress(progress: 0.027)))
            |> then(uploadSignal)
            |> map { result -> PendingMessageUploadedContentResult? in
                switch result {
                case let .progress(value):
                    return .progress(PendingMessageUploadedContentProgress(progress: max(value.progress, 0.027)))
                case let .content(content):
                    return .content(content)
                }
            }
            |> `catch` { _ -> Signal<PendingMessageUploadedContentResult?, NoError> in
                return .single(nil)
            }
        } else {
            uploadedMedia = .single(nil)
        }
    }
    return uploadedRichMessage(network: network, postbox: postbox, auxiliaryMethods: stateManager.auxiliaryMethods, messageMediaPreuploadManager: messageMediaPreuploadManager, forceReupload: forceReupload, peerId: messageId.peerId, richText: richText)
    |> mapError { _ -> RequestEditMessageInternalError in return .error(.generic) }
    |> mapToSignal { resolvedRichMessage -> Signal<RequestEditMessageResult, RequestEditMessageInternalError> in
        guard richText == nil || resolvedRichMessage != nil else { return .fail(.error(.generic)) }
        return uploadedMedia
        |> mapError { _ -> RequestEditMessageInternalError in }
        |> mapToSignal { uploadedMediaResult -> Signal<RequestEditMessageResult, RequestEditMessageInternalError> in
        var pendingMediaContent: PendingMessageUploadedContent?
        if let uploadedMediaResult = uploadedMediaResult {
            switch uploadedMediaResult {
            case let .progress(value):
                return .single(.progress(value.progress))
            case let .content(content):
                pendingMediaContent = content.content
            }
        }
        if case let .update(reference) = nagramiXEditMedia, reference.media is TelegramMediaImage || reference.media is TelegramMediaFile {
            guard case .media? = pendingMediaContent else { return .fail(.error(.generic)) }
        }
        return postbox.transaction { transaction -> (Peer?, Message?, SimpleDictionary<PeerId, Peer>) in
            guard let message = transaction.getMessage(messageId) else {
                return (nil, nil, SimpleDictionary())
            }
            
            for (_, file) in inlineStickers {
                transaction.storeMediaIfNotPresent(media: file)
            }
        
            if text.isEmpty && resolvedRichMessage == nil && pendingMediaContent == nil {
                for media in message.media {
                    switch media {
                        case _ as TelegramMediaImage, _ as TelegramMediaFile, _ as TelegramMediaTodo:
                            break
                        default:
                            if let _ = scheduleInfoAttribute {
                                break
                            } else {
                                return (nil, nil, SimpleDictionary())
                            }
                    }
                }
            }
        
            var peers = SimpleDictionary<PeerId, Peer>()

            if let entities = entities {
                for peerId in entities.associatedPeerIds {
                    if let peer = transaction.getPeer(peerId) {
                        peers[peer.id] = peer
                    }
                }
            }
            return (transaction.getPeer(messageId.peerId), message, peers)
        }
        |> mapError { _ -> RequestEditMessageInternalError in }
        |> mapToSignal { peer, message, associatedPeers -> Signal<RequestEditMessageResult, RequestEditMessageInternalError> in
            if let peer, let message, let inputPeer = apiInputPeer(peer) {
                let plainMessage: String? = resolvedRichMessage == nil ? text : nil
                var flags: Int32 = plainMessage == nil ? 0 : (1 << 11)
                
                var apiEntities: [Api.MessageEntity]?
                if let entities {
                    apiEntities = apiTextAttributeEntities(entities, associatedPeers: associatedPeers)
                    flags |= Int32(1 << 3)
                }
                
                let apiRichMessage = resolvedRichMessage
                if apiRichMessage != nil {
                    flags |= Int32(1 << 23)
                }
                
                if disableUrlPreview {
                    flags |= Int32(1 << 1)
                }
                
                var inputMedia: Api.InputMedia? = nil
                if let pendingMediaContent = pendingMediaContent {
                    switch pendingMediaContent {
                        case let .media(media, _):
                            inputMedia = media
                        default:
                            break
                    }
                }
                // Only detach a native attachment in the same RPC as its uploaded rich replacement.
                if case .keep = nagramiXEditMedia, resolvedRichMessage != nil, let richText,
                   message.media.contains(where: { original in
                       guard original is TelegramMediaImage || original is TelegramMediaFile, let id = original.id else { return false }
                       return replacementInArticle || richText.instantPage.rawMedia[id] != nil
                   }) {
                    inputMedia = .inputMediaEmpty
                }
                if let _ = inputMedia {
                    flags |= Int32(1 << 14)
                }
                
                var effectiveScheduleTime: Int32?
                var effectiveScheduleRepeatPeriod: Int32?
                if messageId.namespace == Namespaces.Message.ScheduledCloud {
                    if let scheduleTime = scheduleInfoAttribute?.scheduleTime {
                        effectiveScheduleTime = scheduleTime
                    } else {
                        effectiveScheduleTime = message.timestamp
                    }
                    flags |= Int32(1 << 15)
                    
                    if let scheduleInfoAttribute {
                        effectiveScheduleRepeatPeriod = scheduleInfoAttribute.repeatPeriod ?? 0
                        flags |= Int32(1 << 18)
                    }
                }
                
                if let webpagePreviewAttribute, webpagePreviewAttribute.leadingPreview {
                    flags |= Int32(1 << 16)
                }
                if let _ = invertMediaAttribute {
                    flags |= Int32(1 << 16)
                }
                
                var quickReplyShortcutId: Int32?
                if messageId.namespace == Namespaces.Message.QuickReplyCloud {
                    quickReplyShortcutId = Int32(clamping: message.threadId ?? 0)
                    flags |= Int32(1 << 17)
                }
                
                let expectedAttachmentId: MediaId?
                if case let .update(reference) = nagramiXEditMedia, reference.media is TelegramMediaImage || reference.media is TelegramMediaFile {
                    guard let id = nagramiXEditAttachmentId(inputMedia) else { return .fail(.error(.generic)) }
                    expectedAttachmentId = id
                } else {
                    expectedAttachmentId = nil
                }

                let request: Signal<Api.Updates, MTRpcError>
                if messageId.namespace == Namespaces.Message.WelcomeMessageCloud {
                    var welcomeFlags: Int32 = (1 << 6) | (1 << 7)
                    if plainMessage != nil { welcomeFlags |= (1 << 0) }
                    if apiEntities != nil {
                        welcomeFlags |= (1 << 1)
                    }
                    if inputMedia != nil {
                        welcomeFlags |= (1 << 3)
                    }
                    if apiRichMessage != nil {
                        welcomeFlags |= (1 << 4)
                    }
                    if invertMediaAttribute != nil || webpagePreviewAttribute?.leadingPreview == true {
                        welcomeFlags |= (1 << 5)
                    }
                    request = network.request(Api.functions.ephemeral.editMessage(flags: welcomeFlags, peer: inputPeer, receiverId: .inputUserEmpty, id: messageId.id, message: plainMessage, media: inputMedia, entities: apiEntities, replyMarkup: nil, richMessage: apiRichMessage))
                } else {
                    request = network.request(Api.functions.messages.editMessage(flags: flags, peer: inputPeer, id: messageId.id, message: plainMessage, media: inputMedia, replyMarkup: nil, entities: apiEntities, scheduleDate: effectiveScheduleTime, scheduleRepeatPeriod: effectiveScheduleRepeatPeriod, quickReplyShortcutId: quickReplyShortcutId, richMessage: apiRichMessage))
                }

                func editedMessage(in messages: [Api.Message]) -> StoreMessage? {
                    for apiMessage in messages {
                        if let edited = StoreMessage(apiMessage: apiMessage, accountPeerId: accountPeerId, peerIsForum: peer.isForumOrMonoForum),
                           case let .Id(id) = edited.id, id.peerId == messageId.peerId, id.id == messageId.id {
                            return edited
                        }
                    }
                    return nil
                }

                func confirms(_ article: RichTextMessageAttribute?) -> Bool {
                    guard let richText, let article, case let .inputRichMessage(uploaded)? = resolvedRichMessage else { return false }
                    let received = article.fullInstantPage ?? article.instantPage
                    guard received.isComplete else { return false }
                    let blocks = uploaded.blocks.map { InstantPageBlock(apiBlock: $0) }
                    let expected = InstantPage(blocks: blocks, rawMedia: received.rawMedia, isComplete: true, rtl: richText.instantPage.rtl, url: "", views: nil)
                    let original = chatInputContent(fromInstantPage: richText.instantPage)
                    let sent = chatInputContent(fromInstantPage: expected)
                    let actual = chatInputContent(fromInstantPage: received)
                    return sent.allMedia.count == original.allMedia.count && actual.plainText == original.plainText
                        && actual == sent
                }

                func confirmFullEdit() -> Signal<RequestEditMessageResult, RequestEditMessageInternalError> {
                    guard messageId.namespace == Namespaces.Message.Cloud else { return .single(.done(false)) }
                    return network.request(Api.functions.messages.getRichMessage(peer: inputPeer, id: messageId.id))
                    |> map { response -> RequestEditMessageResult in
                        let messages: [Api.Message]
                        switch response {
                        case let .messages(data): messages = data.messages
                        case let .messagesSlice(data): messages = data.messages
                        case let .channelMessages(data): messages = data.messages
                        case .messagesNotModified: return .done(false)
                        }
                        let article = editedMessage(in: messages)?.attributes.compactMap { $0 as? RichTextMessageAttribute }.first
                        return .done(confirms(article))
                    }
                    |> mapError { _ in RequestEditMessageInternalError.error(.generic) }
                }

                return request
                |> map { result -> Api.Updates? in
                    return result
                }
                |> `catch` { error -> Signal<Api.Updates?, MTRpcError> in
                    if error.errorDescription == "MESSAGE_NOT_MODIFIED" {
                        return .single(nil)
                    } else {
                        return .fail(error)
                    }
                }
                |> mapError { error -> RequestEditMessageInternalError in
                    if error.errorDescription.hasPrefix("FILEREF_INVALID") || error.errorDescription.hasPrefix("FILE_REFERENCE_") {
                        return .invalidReference
                    } else if error.errorDescription.hasSuffix("_TOO_LONG") {
                        return .error(.textTooLong)
                    } else if error.errorDescription.hasPrefix("MEDIA_GROUPED_INVALID") {
                        return .error(.invalidGrouping)
                    } else if error.errorDescription.hasPrefix("CHAT_SEND_") && error.errorDescription.hasSuffix("_FORBIDDEN") {
                        return .error(.restricted)
                    }
                    return .error(.generic)
                }
                |> mapToSignal { result -> Signal<RequestEditMessageResult, RequestEditMessageInternalError> in
                    if let result = result {
                        return postbox.transaction { transaction -> (native: Bool, rich: Bool) in
                            let target = editedMessage(in: result.messages)
                            let toMedia: Media?
                            if let id = expectedAttachmentId {
                                toMedia = nagramiXConfirmedAttachment(id, caption: text, savedText: target?.text, media: target?.media ?? [])
                            } else {
                                toMedia = target?.media.first
                            }
                            let toRichText = target?.attributes.compactMap { $0 as? RichTextMessageAttribute }.first

                            if case let .update(fromMedia) = nagramiXEditMedia, let toMedia = toMedia {
                                applyMediaResourceChanges(from: fromMedia.media, to: toMedia, postbox: postbox, force: true)
                            }
                            let richEditApplied = richText?.instantPage.rawMedia.isEmpty != false || confirms(toRichText)
                            if let richText, let toRichText, toRichText.instantPage.isComplete, richEditApplied {
                                applyMediaResourceChanges(from: richText, to: toRichText, postbox: postbox, force: true)
                            }
                            
                            let (updates, users, chats) = (result.allUpdates, result.users, result.chats)
                            for update in updates {
                                switch update {
                                case .updateEditMessage(let data):
                                    let message = data.message
                                    let peers = AccumulatedPeers(transaction: transaction, chats: chats, users: users)
                                    updatePeers(transaction: transaction, accountPeerId: accountPeerId, peers: peers)

                                    if let message = StoreMessage(apiMessage: message, accountPeerId: accountPeerId, peerIsForum: peer.isForumOrMonoForum), case let .Id(id) = message.id {
                                        transaction.updateMessage(id, update: { previousMessage in
                                            var updatedFlags = message.flags
                                            var updatedLocalTags = message.localTags
                                            if previousMessage.localTags.contains(.OutgoingLiveLocation) {
                                                updatedLocalTags.insert(.OutgoingLiveLocation)
                                            }
                                            if previousMessage.flags.contains(.Incoming) {
                                                updatedFlags.insert(.Incoming)
                                            } else {
                                                updatedFlags.remove(.Incoming)
                                            }

                                            var updatedMedia = message.media
                                            if let previousPaidContent = previousMessage.media.first(where: { $0 is TelegramMediaPaidContent }) as? TelegramMediaPaidContent, case .full = previousPaidContent.extendedMedia.first {
                                                updatedMedia = previousMessage.media
                                            }

                                            return .update(message.withUpdatedLocalTags(updatedLocalTags).withUpdatedFlags(updatedFlags).withUpdatedMedia(updatedMedia))
                                        })
                                    }
                                case .updateNewMessage(let data):
                                    let message = data.message
                                    let peers = AccumulatedPeers(transaction: transaction, chats: chats, users: users)
                                    updatePeers(transaction: transaction, accountPeerId: accountPeerId, peers: peers)

                                    if let message = StoreMessage(apiMessage: message, accountPeerId: accountPeerId, peerIsForum: peer.isForumOrMonoForum), case let .Id(id) = message.id {
                                        transaction.updateMessage(id, update: { previousMessage in
                                            var updatedFlags = message.flags
                                            var updatedLocalTags = message.localTags
                                            if previousMessage.localTags.contains(.OutgoingLiveLocation) {
                                                updatedLocalTags.insert(.OutgoingLiveLocation)
                                            }
                                            if previousMessage.flags.contains(.Incoming) {
                                                updatedFlags.insert(.Incoming)
                                            } else {
                                                updatedFlags.remove(.Incoming)
                                            }

                                            var updatedMedia = message.media
                                            if let previousPaidContent = previousMessage.media.first(where: { $0 is TelegramMediaPaidContent }) as? TelegramMediaPaidContent, case .full = previousPaidContent.extendedMedia.first {
                                                updatedMedia = previousMessage.media
                                            }

                                            return .update(message.withUpdatedLocalTags(updatedLocalTags).withUpdatedFlags(updatedFlags).withUpdatedMedia(updatedMedia))
                                        })
                                    }
                                case .updateEditChannelMessage(let data):
                                    let message = data.message
                                    let peers = AccumulatedPeers(transaction: transaction, chats: chats, users: users)
                                    updatePeers(transaction: transaction, accountPeerId: accountPeerId, peers: peers)

                                    if let message = StoreMessage(apiMessage: message, accountPeerId: accountPeerId, peerIsForum: peer.isForumOrMonoForum), case let .Id(id) = message.id {
                                        transaction.updateMessage(id, update: { previousMessage in
                                            var updatedFlags = message.flags
                                            var updatedLocalTags = message.localTags
                                            if previousMessage.localTags.contains(.OutgoingLiveLocation) {
                                                updatedLocalTags.insert(.OutgoingLiveLocation)
                                            }
                                            if previousMessage.flags.contains(.Incoming) {
                                                updatedFlags.insert(.Incoming)
                                            } else {
                                                updatedFlags.remove(.Incoming)
                                            }

                                            var updatedMedia = message.media
                                            if let previousPaidContent = previousMessage.media.first(where: { $0 is TelegramMediaPaidContent }) as? TelegramMediaPaidContent, case .full = previousPaidContent.extendedMedia.first {
                                                updatedMedia = previousMessage.media
                                            }

                                            return .update(message.withUpdatedLocalTags(updatedLocalTags).withUpdatedFlags(updatedFlags).withUpdatedMedia(updatedMedia))
                                        })
                                    }
                                case .updateNewChannelMessage(let data):
                                    let message = data.message
                                    let peers = AccumulatedPeers(transaction: transaction, chats: chats, users: users)
                                    updatePeers(transaction: transaction, accountPeerId: accountPeerId, peers: peers)
                                    
                                    if let message = StoreMessage(apiMessage: message, accountPeerId: accountPeerId, peerIsForum: peer.isForumOrMonoForum), case let .Id(id) = message.id {
                                        transaction.updateMessage(id, update: { previousMessage in
                                            var updatedFlags = message.flags
                                            var updatedLocalTags = message.localTags
                                            if previousMessage.localTags.contains(.OutgoingLiveLocation) {
                                                updatedLocalTags.insert(.OutgoingLiveLocation)
                                            }
                                            if previousMessage.flags.contains(.Incoming) {
                                                updatedFlags.insert(.Incoming)
                                            } else {
                                                updatedFlags.remove(.Incoming)
                                            }
                                            
                                            var updatedMedia = message.media
                                            if let previousPaidContent = previousMessage.media.first(where: { $0 is TelegramMediaPaidContent }) as? TelegramMediaPaidContent, case .full = previousPaidContent.extendedMedia.first {
                                                updatedMedia = previousMessage.media
                                            }
                                            
                                            return .update(message.withUpdatedLocalTags(updatedLocalTags).withUpdatedFlags(updatedFlags).withUpdatedMedia(updatedMedia))
                                        })
                                    }
                                default:
                                    break
                                }
                            }
                            
                            stateManager.addUpdates(result)
                            
                            return (expectedAttachmentId == nil || toMedia != nil, richEditApplied)
                        }
                        |> mapError { _ -> RequestEditMessageInternalError in }
                        |> mapToSignal { confirmation -> Signal<RequestEditMessageResult, RequestEditMessageInternalError> in
                            guard confirmation.native else { return .single(.done(false)) }
                            if !confirmation.rich { return confirmFullEdit() }
                            return .single(.done(true))
                        }
                    } else {
                        // Only MESSAGE_NOT_MODIFIED takes this branch. A rich retry still verifies the saved document.
                        if let id = expectedAttachmentId {
                            let saved = nagramiXConfirmedAttachment(id, caption: text, savedText: message.text, media: message.media)
                            guard saved != nil else { return .single(.done(false)) }
                        }
                        if let richText, !richText.instantPage.rawMedia.isEmpty { return confirmFullEdit() }
                        return .single(.done(true))
                    }
                }
            } else {
                return .single(.done(false))
            }
        }
    }
    }
}

func _internal_requestEditLiveLocation(postbox: Postbox, network: Network, stateManager: AccountStateManager, messageId: MessageId, stop: Bool, coordinate: (latitude: Double, longitude: Double, accuracyRadius: Int32?)?, heading: Int32?, proximityNotificationRadius: Int32?, extendPeriod: Int32?) -> Signal<Void, NoError> {
    return postbox.transaction { transaction -> (Api.InputPeer, TelegramMediaMap)? in
        guard let inputPeer = transaction.getPeer(messageId.peerId).flatMap(apiInputPeer) else {
            return nil
        }
        guard let message = transaction.getMessage(messageId) else {
            return nil
        }
        for media in message.media {
            if let media = media as? TelegramMediaMap {
                return (inputPeer, media)
            }
        }
        return nil
    }
    |> mapToSignal { inputPeerAndMedia -> Signal<Void, NoError> in
        guard let (inputPeer, media) = inputPeerAndMedia else {
            return .complete()
        }
        let inputMedia: Api.InputMedia
        if let liveBroadcastingTimeout = media.liveBroadcastingTimeout, !stop {
            var flags: Int32 = 1 << 1
            let inputGeoPoint: Api.InputGeoPoint
            if let coordinate = coordinate {
                var geoFlags: Int32 = 0
                if let _ = coordinate.accuracyRadius {
                    geoFlags |= 1 << 0
                }
                inputGeoPoint = .inputGeoPoint(.init(flags: geoFlags, lat: coordinate.latitude, long: coordinate.longitude, accuracyRadius: coordinate.accuracyRadius.flatMap({ Int32($0) })))
            } else {
                var geoFlags: Int32 = 0
                if let _ = media.accuracyRadius {
                    geoFlags |= 1 << 0
                }
                inputGeoPoint = .inputGeoPoint(.init(flags: geoFlags, lat: media.latitude, long: media.longitude, accuracyRadius: media.accuracyRadius.flatMap({ Int32($0) })))
            }
            if let _ = heading {
                flags |= 1 << 2
            }
            if let _ = proximityNotificationRadius {
                flags |= 1 << 3
            }
            
            let period: Int32
            if let extendPeriod {
                if extendPeriod == liveLocationIndefinitePeriod {
                    period = extendPeriod
                } else {
                    period = liveBroadcastingTimeout + extendPeriod
                }
            } else {
                period = liveBroadcastingTimeout
            }
            
            inputMedia = .inputMediaGeoLive(.init(flags: flags, geoPoint: inputGeoPoint, heading: heading, period: period, proximityNotificationRadius: proximityNotificationRadius))
        } else {
            inputMedia = .inputMediaGeoLive(.init(flags: 1 << 0, geoPoint: .inputGeoPoint(.init(flags: 0, lat: media.latitude, long: media.longitude, accuracyRadius: nil)), heading: nil, period: nil, proximityNotificationRadius: nil))
        }

        return network.request(Api.functions.messages.editMessage(flags: 1 << 14, peer: inputPeer, id: messageId.id, message: nil, media: inputMedia, replyMarkup: nil, entities: nil, scheduleDate: nil, scheduleRepeatPeriod: nil, quickReplyShortcutId: nil, richMessage: nil))
        |> map(Optional.init)
        |> `catch` { _ -> Signal<Api.Updates?, NoError> in
            return .single(nil)
        }
        |> mapToSignal { updates -> Signal<Void, NoError> in
            if let updates = updates {
                stateManager.addUpdates(updates)
            }
            if coordinate == nil && proximityNotificationRadius == nil && extendPeriod == nil {
                return postbox.transaction { transaction -> Void in
                    transaction.updateMessage(messageId, update: { currentMessage in
                        var storeForwardInfo: StoreMessageForwardInfo?
                        if let forwardInfo = currentMessage.forwardInfo {
                            storeForwardInfo = StoreMessageForwardInfo(authorId: forwardInfo.author?.id, sourceId: forwardInfo.source?.id, sourceMessageId: forwardInfo.sourceMessageId, date: forwardInfo.date, authorSignature: forwardInfo.authorSignature, psaType: forwardInfo.psaType, flags: forwardInfo.flags)
                        }
                        var updatedLocalTags = currentMessage.localTags
                        updatedLocalTags.remove(.OutgoingLiveLocation)
                        return .update(StoreMessage(id: currentMessage.id, customStableId: nil, globallyUniqueId: currentMessage.globallyUniqueId, groupingKey: currentMessage.groupingKey, threadId: currentMessage.threadId, timestamp: currentMessage.timestamp, flags: StoreMessageFlags(currentMessage.flags), tags: currentMessage.tags, globalTags: currentMessage.globalTags, localTags: updatedLocalTags, forwardInfo: storeForwardInfo, authorId: currentMessage.author?.id, text: currentMessage.text, attributes: currentMessage.attributes, media: currentMessage.media))
                    })
                }
            } else {
                return .complete()
            }
        }
    }
}
