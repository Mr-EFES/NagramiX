import Foundation

/* KEY */

public enum EngineChatList {
    /* MEDIA TYPE */
}

/* STORED MEDIA */

private struct TextDraft {
    let text: String
    let timestamp: Int32?
}

private struct Index {
    let timestamp: Int32
}

private struct Message {
    let index: Index
}

private struct PeerData {
    let messages: [Message]
    let draftState: TextDraft?
    let mediaDraftTimestamp: Int32?

    /* DRAFT TIME */
}

private struct FilterData {
    let isDrafts: Bool
}

private struct Item {
    let filterData: FilterData?
}

private func displayTime(media: MediaDraftState?, text: TextDraft? = nil, lastMessage: Int32?, isDrafts: Bool = true) -> Int32? {
    let item = Item(filterData: FilterData(isDrafts: isDrafts))
    let messages = lastMessage.map { [Message(index: Index(timestamp: $0))] } ?? []
    let peerData = PeerData(messages: messages, draftState: text, mediaDraftTimestamp: media?.timestamp)
    var rowTimestamp: Int32?
    /* PEER ROW TIME */
    return rowTimestamp
}

@main private struct MediaDraftTimeChecks {
    static func main() throws {
        let text = TextDraft(text: "draft", timestamp: 150)
        let emptyText = TextDraft(text: "", timestamp: 150)
        for type in [EngineChatList.MediaDraftContentType.audio, .video] {
            let data = try JSONEncoder().encode(MediaDraftState(contentType: type, timestamp: 200))
            let saved = try JSONDecoder().decode(MediaDraftState.self, from: data)
            for lastMessage: Int32? in [nil, 100, 300] {
                precondition(displayTime(media: saved, lastMessage: lastMessage) == 200)
                precondition(displayTime(media: saved, text: emptyText, lastMessage: lastMessage) == 200)
                precondition(displayTime(media: saved, lastMessage: lastMessage, isDrafts: false) == lastMessage)
            }
            precondition(displayTime(media: saved, text: text, lastMessage: 100) == 150)
            let legacyData = try JSONEncoder().encode(["t": type.rawValue])
            let legacy = try JSONDecoder().decode(MediaDraftState.self, from: legacyData)
            precondition(displayTime(media: legacy, lastMessage: 100) == 100)
            precondition(displayTime(media: legacy, lastMessage: nil) == nil)
        }
        precondition(displayTime(media: nil, text: text, lastMessage: nil) == 150)
        precondition(displayTime(media: nil, lastMessage: 100) == 100)
        precondition(displayTime(media: nil, lastMessage: nil) == nil)
        print("27 media draft timestamp checks")
    }
}
