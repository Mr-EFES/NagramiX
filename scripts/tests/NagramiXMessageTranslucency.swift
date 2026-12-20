import Foundation

private let translucencySuite = CommandLine.arguments[2]
private let translucencyDefaults = UserDefaults(suiteName: translucencySuite)!

// SETTINGS_MODEL

final class WallpaperBubbleBackgroundNode {
    var alpha: CGFloat = 1.0
}

final class ChatMessageBubbleBackdrop {
    // BACKDROP_PROPERTIES

    func replaceFill() {
        self.backgroundContent = WallpaperBubbleBackgroundNode()
    }
}

final class ChatMessageBackground {
    var imageView: WallpaperBubbleBackgroundNode?
    // BACKGROUND_PROPERTIES

    func loadFillImage() {
        let imageView = WallpaperBubbleBackgroundNode()
        self.imageView = imageView
        // INITIAL_IMAGE_OPACITY
    }
}

typealias MessageId = Int

final class ChatMessageItemView {
    struct Message { let id: MessageId }
    struct Item { let content: [(Message, Bool)] }
    let item: Item?
    let background = ChatMessageBackground()
    let backdrop = ChatMessageBubbleBackdrop()
    let isDark: Bool
    let hasBubbles: Bool

    init(ids: [MessageId], isDark: Bool, hasBubbles: Bool = true) {
        self.item = Item(content: ids.map { (Message(id: $0), false) })
        self.isDark = isDark
        self.hasBubbles = hasBubbles
        self.background.backdropNode = self.backdrop
        self.backdrop.replaceFill()
        self.render()
        self.background.loadFillImage()
    }

    func render() {
        self.background.updateNagramiXFillOpacity(isDark: self.isDark, hasBubbles: self.hasBubbles)
    }

    func checkOpacity(_ opacity: CGFloat) {
        precondition(self.background.nagramiXFillOpacity == opacity)
        precondition(self.background.imageView?.alpha == opacity)
        precondition(self.backdrop.backgroundContent?.alpha == opacity)
    }
}

final class HistoryNode {
    let rows: [ChatMessageItemView]
    private(set) var updates = Set<MessageId>()

    init(rows: [ChatMessageItemView]) { self.rows = rows }

    func forEachItemNode(_ body: (AnyObject) -> Void) {
        for row in self.rows { body(row) }
    }

    func requestMessageUpdate(_ id: MessageId) {
        self.updates.insert(id)
        for row in self.rows where row.item?.content.contains(where: { $0.0.id == id }) == true {
            row.render()
        }
    }
}

final class ChatControllerProbe {
    let historyNode: HistoryNode
    private var nagramiXSettingsObservers: [NSObjectProtocol] = []

    init(rows: [ChatMessageItemView]) {
        self.historyNode = HistoryNode(rows: rows)
        // HISTORY_OBSERVER
    }

    deinit {
        for observer in self.nagramiXSettingsObservers {
            NotificationCenter.default.removeObserver(observer)
        }
    }
}

@main struct MessageTranslucencyTests {
    static func main() {
        let key = "nagramix.interface.translucentMessages"
        switch CommandLine.arguments[1] {
        case "fresh":
            translucencyDefaults.removePersistentDomain(forName: translucencySuite)
            precondition(translucencyDefaults.object(forKey: key) == nil)
            precondition(!NagramiXTabSettings.current.translucentMessages)
            let chat = ChatMessageItemView(ids: [1], isDark: true)
            let widePost = ChatMessageItemView(ids: [2, 3], isDark: false)
            let bubbleless = ChatMessageItemView(ids: [4], isDark: true, hasBubbles: false)
            let controller = ChatControllerProbe(rows: [chat, widePost, bubbleless])

            chat.checkOpacity(1.0)
            widePost.checkOpacity(1.0)
            NagramiXTabSettings.update { $0.translucentMessages = true }
            precondition(controller.historyNode.updates == [1, 2, 3, 4])
            chat.checkOpacity(0.78)
            widePost.checkOpacity(0.90)
            bubbleless.checkOpacity(1.0)
            chat.backdrop.replaceFill()
            chat.checkOpacity(0.78)
            let lateRow = ChatMessageItemView(ids: [5], isDark: true)
            lateRow.checkOpacity(0.78)

            NagramiXTabSettings.update { $0.translucentMessages = false }
            chat.checkOpacity(1.0)
            widePost.checkOpacity(1.0)
            NagramiXTabSettings.update { $0.translucentMessages = true }
            precondition(translucencyDefaults.synchronize())
        case "read-on":
            precondition(NagramiXTabSettings.current.translucentMessages)
            ChatMessageItemView(ids: [1], isDark: true).checkOpacity(0.78)
            NagramiXTabSettings.update { $0.translucentMessages = false }
            precondition(translucencyDefaults.synchronize())
        case "read-off":
            precondition(translucencyDefaults.object(forKey: key) as? Bool == false)
            precondition(!NagramiXTabSettings.current.translucentMessages)
            ChatMessageItemView(ids: [1], isDark: true).checkOpacity(1.0)
            translucencyDefaults.removePersistentDomain(forName: translucencySuite)
        default:
            preconditionFailure("Unknown test command")
        }
    }
}
