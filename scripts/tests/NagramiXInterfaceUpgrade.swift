import Foundation

// FILTER

public struct MessageTextEntity {}
private struct UTType {
    let identifier: String
    static let utf8PlainText = Self(identifier: "plain")
    static let rtf = Self(identifier: "rtf")
}
private let telegramTextPasteboardType = "entities"
private func rtfStringWithAppliedEntities(_ text: String, entities: [MessageTextEntity]) -> String { text }
private func appSpecificStringWithAppliedEntities(_ text: String, entities: [MessageTextEntity]) -> Int { entities.count }

// CLIPBOARD

@main enum InterfaceUpgradeChecks {
    static func main() {
        let custom: ChatListNodePeersFilter = [.nagramiXCopyDestinations, .nagramiXNotificationExceptions]
        let native: ChatListNodePeersFilter = [.displaySearchPeerDetails, .displayChatListRows]
        precondition(custom.intersection(native).isEmpty)
        precondition(!ChatListNodePeersFilter.nagramiXCopyDestinations.contains(.nagramiXNotificationExceptions))
        let text = "Ссылка 📎"
        let objects = [MessageTextEntity()]
        let ordinary = messageTextPasteboardItem(text, entities: objects)
        let rich = messageTextPasteboardItem(text, entities: objects, includeRTF: false)
        precondition(ordinary["rtf"] as? String == text && rich["rtf"] == nil)
        for item in [ordinary, rich] {
            precondition(item["plain"] as? String == text && item["entities"] as? Int == 1)
        }
        print("Verified independent picker modes and both clipboard entry points")
    }
}
