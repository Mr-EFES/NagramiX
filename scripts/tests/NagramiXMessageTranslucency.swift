import Foundation
#if canImport(CoreGraphics)
import CoreGraphics
#endif

private let translucencySuite = CommandLine.arguments[2]
private let translucencyDefaults = UserDefaults(suiteName: translucencySuite)!

// SETTINGS_MODEL

struct PresentationChatBubbleCorners: Equatable {
    let bubbleMode: Bool
    var mainRadius: CGFloat = 17
    var auxiliaryRadius: CGFloat = 6
    var mergeBubbleCorners = true
    var hasTails = true
}

class UIView {
    var frame = CGRect.zero
    var bounds: CGRect { CGRect(origin: .zero, size: self.frame.size) }
    var mask: UIView?
    var backgroundColor: UIColor?
    var isUserInteractionEnabled = true
    private(set) var superview: UIView?
    init() {}
    func layoutSubviews() {}
    func addSubview(_ view: UIView) {
        if view is UIVisualEffectView {
            precondition(self.mask == nil)
        }
        view.superview = self
    }
    func removeFromSuperview() { self.superview = nil }
}

struct UIColor: Equatable {
    let alpha: CGFloat
    static let clear = UIColor(alpha: 0)
    static let white = UIColor(alpha: 1)
    func withAlphaComponent(_ alpha: CGFloat) -> UIColor { UIColor(alpha: alpha) }
}

final class UIImage {}
final class UIImageView: UIView { var image: UIImage? }
struct UIBlurEffect {
    enum Style { case systemUltraThinMaterialDark, systemUltraThinMaterialLight }
    let style: Style
}
class UIVisualEffectView: UIView {
    var effect: UIBlurEffect?
    let contentView = UIView()
    init(effect: UIBlurEffect?) { self.effect = effect; super.init() }
    required init?(coder: NSCoder) { super.init() }
}

struct ChatPresentationThemeData: Equatable {
    struct Theme: Equatable {
        struct Chat: Equatable {
            struct Message: Equatable {
                struct Direction: Equatable {
                    struct Bubble: Equatable {
                        struct Palette: Equatable { let fill = [UIColor.white] }
                        let withWallpaper = Palette()
                    }
                    let bubble = Bubble()
                }
                let incoming = Direction()
                let outgoing = Direction()
            }
            let message = Message()
        }
        let overallDarkAppearance: Bool
        let chat = Chat()
    }
    let theme: Theme
    let wallpaper = 0
    init(isDark: Bool) { self.theme = Theme(overallDarkAppearance: isDark) }
}

enum MessageBubbleImageNeighbors {
    case none, top(side: Bool), bottom, both, side, extracted
}

func messageBubbleImage(maxCornerRadius: CGFloat, minCornerRadius: CGFloat, incoming: Bool, fillColor: UIColor,
                        strokeColor: UIColor, neighbors: MessageBubbleImageNeighbors, shadow: Int?, wallpaper: Int,
                        knockout: Bool, extendedEdges: Bool, onlyOutline: Bool, tail: Bool) -> UIImage {
    precondition(fillColor == .clear && strokeColor.alpha > 0 && extendedEdges && onlyOutline)
    return UIImage()
}

private let maskInset: CGFloat = 1.0

// GLASS_VIEW

final class WallpaperBubbleBackgroundNode {
    var alpha: CGFloat = 1.0
    var isHidden = false
}

final class ChatMessageBubbleBackdrop {
    let view = UIView()
    let isNodeLoaded = true
    var bounds: CGRect { self.view.bounds }
    var maskView: UIView?
    var overrideMask = false
    var solidFill: UIColor?
    // BACKDROP_PROPERTIES
    // UPDATE_GLASS

    func replaceFill() {
        self.backgroundContent = WallpaperBubbleBackgroundNode()
    }

    func render(isDark: Bool) {
        self.updateGlass(type: .incoming(.None), theme: ChatPresentationThemeData(isDark: isDark))
    }

    func checkGlass(_ active: Bool, isDark: Bool) {
        if active {
            guard let glassView = self.glassView else { preconditionFailure("Missing glass") }
            precondition(glassView.mask === self.maskView && self.view.mask == nil)
            precondition(glassView.superview === self.view && self.backgroundContent?.isHidden == true)
            precondition(glassView.effect?.style == (isDark ? .systemUltraThinMaterialDark : .systemUltraThinMaterialLight))
        } else {
            precondition(self.glassView == nil && self.view.mask === self.maskView)
            precondition(self.backgroundContent?.isHidden == false)
        }
    }

    func currentGlass() -> UIVisualEffectView? { self.glassView }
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
    let allowsGlass: Bool

    init(ids: [MessageId], isDark: Bool, hasBubbles: Bool = true, allowsGlass: Bool = true) {
        self.item = Item(content: ids.map { (Message(id: $0), false) })
        self.isDark = isDark
        self.hasBubbles = hasBubbles
        self.allowsGlass = allowsGlass
        self.background.backdropNode = self.backdrop
        self.backdrop.maskView = UIView()
        self.backdrop.replaceFill()
        self.render()
        self.background.loadFillImage()
    }

    func render() {
        self.background.updateNagramiXAppearance(isDark: self.isDark, bubbleCorners: PresentationChatBubbleCorners(bubbleMode: self.hasBubbles), allowsGlass: self.allowsGlass)
        self.backdrop.render(isDark: self.isDark)
    }

    func checkOpacity(_ opacity: CGFloat, glass: Bool = false) {
        precondition(self.background.nagramiXFillOpacity == opacity)
        precondition(self.background.imageView?.alpha == opacity)
        precondition(self.backdrop.backgroundContent?.alpha == opacity)
        self.backdrop.checkGlass(glass, isDark: self.isDark)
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
    static func checkPreferences(translucent: Bool, glass: Bool) {
        let current = NagramiXTabSettings.current
        precondition(current.translucentMessages == translucent && current.glassMessages == glass)
    }

    static func main() {
        let key = "nagramix.interface.translucentMessages"
        let glassKey = "nagramix.interface.glassMessages"
        switch CommandLine.arguments[1] {
        case "fresh":
            translucencyDefaults.removePersistentDomain(forName: translucencySuite)
            precondition(translucencyDefaults.object(forKey: key) == nil)
            precondition(translucencyDefaults.object(forKey: glassKey) == nil)
            checkPreferences(translucent: false, glass: false)
            let chat = ChatMessageItemView(ids: [1], isDark: true)
            let widePost = ChatMessageItemView(ids: [2, 3], isDark: false)
            let bubbleless = ChatMessageItemView(ids: [4], isDark: true, hasBubbles: false)
            let roundVideo = ChatMessageItemView(ids: [5], isDark: true, allowsGlass: false)
            let controller = ChatControllerProbe(rows: [chat, widePost, bubbleless, roundVideo])

            chat.checkOpacity(1.0)
            widePost.checkOpacity(1.0)
            NagramiXTabSettings.update { $0.translucentMessages = true }
            checkPreferences(translucent: true, glass: false)
            precondition(controller.historyNode.updates == [1, 2, 3, 4, 5])
            chat.checkOpacity(0.78)
            widePost.checkOpacity(0.90)
            bubbleless.checkOpacity(1.0)
            chat.backdrop.replaceFill()
            chat.checkOpacity(0.78)

            NagramiXTabSettings.update { $0.glassMessages = true }
            checkPreferences(translucent: false, glass: true)
            chat.checkOpacity(0.0, glass: true)
            widePost.checkOpacity(0.0, glass: true)
            bubbleless.checkOpacity(1.0)
            roundVideo.checkOpacity(1.0)
            widePost.backdrop.maskView = UIView()
            widePost.render()
            widePost.checkOpacity(0.0, glass: true)
            chat.backdrop.replaceFill()
            chat.checkOpacity(0.0, glass: true)
            ChatMessageItemView(ids: [6], isDark: true).checkOpacity(0.0, glass: true)

            let previousGlass = chat.backdrop.currentGlass()!
            NagramiXTabSettings.update { $0.translucentMessages = true }
            checkPreferences(translucent: true, glass: false)
            chat.checkOpacity(0.78)
            widePost.checkOpacity(0.90)
            precondition(previousGlass.mask == nil && previousGlass.superview == nil)

            NagramiXTabSettings.update { $0.translucentMessages = false }
            checkPreferences(translucent: false, glass: false)
            chat.checkOpacity(1.0)
            widePost.checkOpacity(1.0)
            NagramiXTabSettings.update { $0.glassMessages = true }
            precondition(translucencyDefaults.synchronize())
        case "read-glass":
            checkPreferences(translucent: false, glass: true)
            ChatMessageItemView(ids: [1], isDark: true).checkOpacity(0.0, glass: true)
            NagramiXTabSettings.update { $0.translucentMessages = true }
            precondition(translucencyDefaults.synchronize())
        case "read-translucent":
            checkPreferences(translucent: true, glass: false)
            ChatMessageItemView(ids: [1], isDark: true).checkOpacity(0.78)
            NagramiXTabSettings.update { $0.translucentMessages = false }
            precondition(translucencyDefaults.synchronize())
        case "read-off":
            precondition(translucencyDefaults.object(forKey: key) as? Bool == false)
            precondition(translucencyDefaults.object(forKey: glassKey) as? Bool == false)
            checkPreferences(translucent: false, glass: false)
            ChatMessageItemView(ids: [1], isDark: true).checkOpacity(1.0)
            // Confirm the pre-glass preference survives an app update.
            translucencyDefaults.removeObject(forKey: glassKey)
            translucencyDefaults.set(true, forKey: key)
            checkPreferences(translucent: true, glass: false)
            // An inconsistent defaults snapshot still exposes only one effect.
            translucencyDefaults.set(true, forKey: glassKey)
            checkPreferences(translucent: false, glass: true)
            translucencyDefaults.removePersistentDomain(forName: translucencySuite)
        default:
            preconditionFailure("Unknown test command")
        }
    }
}
