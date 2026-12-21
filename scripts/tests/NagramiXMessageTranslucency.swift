import Foundation
#if canImport(CoreGraphics)
import CoreGraphics
#endif

private let translucencySuite = CommandLine.arguments[2]
private let translucencyDefaults = UserDefaults(suiteName: translucencySuite)!
private let supportsNativeGlass = CommandLine.arguments[3] == "native"

// SETTINGS_MODEL

struct PresentationChatBubbleCorners: Equatable {
    let bubbleMode: Bool
    var mainRadius: CGFloat = 17
    var auxiliaryRadius: CGFloat = 6
    var mergeBubbleCorners = true
    var hasTails = true
}

class UIView {
    enum Appearance { case unspecified, dark, light }
    var frame = CGRect.zero
    var bounds: CGRect { CGRect(origin: .zero, size: self.frame.size) }
    var mask: UIView?
    var backgroundColor: UIColor?
    var isUserInteractionEnabled = true
    var overrideUserInterfaceStyle: Appearance = .unspecified
    var cornerConfiguration: CornerConfiguration?
    let layer = CALayer()
    private(set) var superview: UIView?
    private(set) var subviews: [UIView] = []
    init() {}
    static func performWithoutAnimation(_ body: () -> Void) { body() }
    func layoutSubviews() {}
    func addSubview(_ view: UIView) {
        if view is UIVisualEffectView {
            precondition(self.mask == nil)
        }
        view.superview = self
        self.subviews.append(view)
    }
    func removeFromSuperview() {
        self.superview?.subviews.removeAll(where: { $0 === self })
        self.superview = nil
    }
}

struct CornerConfiguration: Equatable {
    struct Radius {
        let value: CGFloat

        static func fixed(_ value: CGFloat) -> Radius { Radius(value: value) }
    }
    let radii: [CGFloat]
    static func corners(topLeftRadius: Radius, topRightRadius: Radius, bottomLeftRadius: Radius, bottomRightRadius: Radius) -> Self {
        Self(radii: [topLeftRadius.value, topRightRadius.value, bottomLeftRadius.value, bottomRightRadius.value])
    }
}

class CALayer {
    var frame = CGRect.zero
    var mask: CALayer?
}

final class CAGradientLayer: CALayer {
    var colors: [UIColor]?
    var locations: [NSNumber]?
}

struct UIColor: Equatable {
    let alpha: CGFloat
    var palette = 0
    var cgColor: UIColor { self }
    static let clear = UIColor(alpha: 0)
    static let white = UIColor(alpha: 1)
    func withAlphaComponent(_ alpha: CGFloat) -> UIColor { UIColor(alpha: alpha, palette: self.palette) }
}

final class UIImage {
    let stroke: UIColor
    init(stroke: UIColor) { self.stroke = stroke }
}
final class UIImageView: UIView { var image: UIImage? }
class UIVisualEffect {}
final class UIBlurEffect: UIVisualEffect {
    enum Style { case systemUltraThinMaterialDark, systemUltraThinMaterialLight }
    let style: Style
    init(style: Style) { self.style = style }
}
final class UIGlassEffect: UIVisualEffect {
    enum Style { case clear }
    let style: Style
    var tintColor: UIColor?
    var isInteractive = true
    init(style: Style) { self.style = style }
}
class UIVisualEffectView: UIView {
    var effect: UIVisualEffect?
    let contentView = UIView()
    init(effect: UIVisualEffect?) { self.effect = effect; super.init() }
    required init?(coder: NSCoder) { super.init() }
}

struct PresentationThemeBubbleColor: Equatable {
    struct Palette: Equatable {
        let fill: [UIColor]
        let highlightedFill: UIColor
    }
    let withWallpaper: Palette
    let withoutWallpaper: Palette

    init(palette: Int) {
        self.withWallpaper = Palette(fill: [UIColor(alpha: 1, palette: palette)], highlightedFill: .white)
        self.withoutWallpaper = Palette(fill: [UIColor(alpha: 1, palette: palette + 10)], highlightedFill: .white)
    }
}

struct Wallpaper: Equatable {
    let hasWallpaper: Bool
}

struct ChatPresentationThemeData: Equatable {
    struct Theme: Equatable {
        struct Chat: Equatable {
            struct Message: Equatable {
                struct Direction: Equatable {
                    let bubble: PresentationThemeBubbleColor
                }
                let incoming = Direction(bubble: PresentationThemeBubbleColor(palette: 1))
                let outgoing = Direction(bubble: PresentationThemeBubbleColor(palette: 2))
            }
            let message = Message()
        }
        let overallDarkAppearance: Bool
        let chat = Chat()
    }
    let theme: Theme
    let wallpaper: Wallpaper
    init(isDark: Bool, hasWallpaper: Bool = true) {
        self.theme = Theme(overallDarkAppearance: isDark)
        self.wallpaper = Wallpaper(hasWallpaper: hasWallpaper)
    }
}

enum MessageBubbleImageNeighbors {
    case none, top(side: Bool), bottom, both, side, extracted
}

func messageBubbleImage(maxCornerRadius: CGFloat, minCornerRadius: CGFloat, incoming: Bool, fillColor: UIColor,
                        strokeColor: UIColor, neighbors: MessageBubbleImageNeighbors, shadow: Int?, wallpaper: Wallpaper,
                        knockout: Bool, extendedEdges: Bool, onlyOutline: Bool, tail: Bool) -> UIImage {
    precondition(fillColor == .clear && strokeColor.alpha > 0 && extendedEdges && onlyOutline)
    return UIImage(stroke: strokeColor)
}

private let maskInset: CGFloat = 1.0

// GLASS_VIEW

class WallpaperBubbleBackgroundNode {
    var alpha: CGFloat = 1.0
    var isHidden = false
    var frame = CGRect.zero
    func removeFromSupernode() {}
}

final class SolidBubbleBackgroundNode: WallpaperBubbleBackgroundNode {
    let color: UIColor
    init(color: UIColor) { self.color = color }
}

final class WallpaperBackgroundNode {
    enum Direction { case incoming, outgoing }
    func hasBubbleBackground(for type: Direction) -> Bool { true }
    func makeBubbleBackground(for type: Direction) -> WallpaperBubbleBackgroundNode? { WallpaperBubbleBackgroundNode() }
}

final class ChatMessageBubbleBackdrop {
    let view = UIView()
    let isNodeLoaded = true
    var bounds: CGRect { self.view.bounds }
    var maskView: UIView?
    var overrideMask = false
    var solidFill: UIColor?
    private var theme: ChatPresentationThemeData?
    private var contentDrawsBubble: Bool?
    private var contentSolidFill: UIColor?
    private let wallpaper = WallpaperBackgroundNode()
    // BACKDROP_PROPERTIES
    // UPDATE_GLASS
    // UPDATE_CONTENT

    func insertSubnode(_ node: WallpaperBubbleBackgroundNode, at index: Int) {}

    func render(type: ChatMessageBackgroundType, theme: ChatPresentationThemeData) {
        let typeUpdated = self.theme != theme
        self.theme = theme
        self.updateGlass(type: type, theme: theme)
        self.updateContent(type: type, backgroundNode: wallpaper, typeUpdated: typeUpdated)
    }

    func checkGlass(_ active: Bool, isDark: Bool, palette: Int) {
        if active {
            guard let glassView = self.glassView else { preconditionFailure("Missing glass") }
            precondition(glassView.mask === self.maskView && self.view.mask == nil)
            precondition(glassView.superview === self.view && self.backgroundContent == nil)
            precondition(glassView.overrideUserInterfaceStyle == (isDark ? .dark : .light))
            let edgeView = glassView.contentView.subviews.first as? UIImageView
            let edgeGradient = edgeView?.layer.mask as? CAGradientLayer
            if supportsNativeGlass {
                let effect = glassView.effect as? UIGlassEffect
                precondition(effect?.style == .clear && effect?.isInteractive == false)
                precondition(effect?.tintColor == UIColor(alpha: isDark ? 0.23 : 0.16, palette: palette))
                precondition(glassView.contentView.backgroundColor == nil)
                precondition(edgeView?.image?.stroke.alpha == (isDark ? 0.24 : 0.28))
            } else {
                let effect = glassView.effect as? UIBlurEffect
                precondition(effect?.style == (isDark ? .systemUltraThinMaterialDark : .systemUltraThinMaterialLight))
                precondition(glassView.contentView.backgroundColor == UIColor(alpha: isDark ? 0.06 : 0.08, palette: palette))
                precondition(edgeView?.image?.stroke.alpha == (isDark ? 0.58 : 0.48))
            }
            precondition(edgeGradient?.colors?.map(\.alpha) == [1, 0.48, 0.10, 0.20])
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
    let outgoing: Bool
    let wide: Bool

    init(ids: [MessageId], isDark: Bool, hasBubbles: Bool = true, allowsGlass: Bool = true, outgoing: Bool = false, wide: Bool = false) {
        self.item = Item(content: ids.map { (Message(id: $0), false) })
        self.isDark = isDark
        self.hasBubbles = hasBubbles
        self.allowsGlass = allowsGlass
        self.outgoing = outgoing
        self.wide = wide
        self.background.backdropNode = self.backdrop
        self.backdrop.maskView = UIView()
        self.render()
        self.background.loadFillImage()
    }

    func render() {
        self.background.updateNagramiXAppearance(isDark: self.isDark, bubbleCorners: PresentationChatBubbleCorners(bubbleMode: self.hasBubbles), allowsGlass: self.allowsGlass)
        let merge: ChatMessageBackgroundMergeType = self.wide ? .Extracted : .None
        let type: ChatMessageBackgroundType = self.outgoing ? .outgoing(merge) : .incoming(merge)
        self.backdrop.render(type: type, theme: ChatPresentationThemeData(isDark: self.isDark))
    }

    func checkOpacity(_ opacity: CGFloat, translucent: Bool = false, glass: Bool = false) {
        precondition(self.background.nagramiXFillOpacity == opacity)
        precondition(self.background.imageView?.alpha == opacity)
        if !glass {
            precondition(self.backdrop.backgroundContent?.alpha == opacity)
        }
        let palette = self.outgoing ? 2 : 1
        if translucent {
            precondition((self.backdrop.backgroundContent as? SolidBubbleBackgroundNode)?.color == UIColor(alpha: 1, palette: palette))
        } else {
            precondition(!(self.backdrop.backgroundContent is SolidBubbleBackgroundNode))
        }
        self.backdrop.checkGlass(glass, isDark: self.isDark, palette: palette)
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
            checkPreferences(translucent: true, glass: false)
            let chat = ChatMessageItemView(ids: [1], isDark: true)
            let widePost = ChatMessageItemView(ids: [2, 3], isDark: false, wide: true)
            let bubbleless = ChatMessageItemView(ids: [4], isDark: true, hasBubbles: false)
            let roundVideo = ChatMessageItemView(ids: [5], isDark: true, allowsGlass: false)
            let outgoing = ChatMessageItemView(ids: [6], isDark: true, outgoing: true)
            let narrowPost = ChatMessageItemView(ids: [7], isDark: true)
            let controller = ChatControllerProbe(rows: [chat, widePost, bubbleless, roundVideo, outgoing, narrowPost])

            chat.checkOpacity(0.44, translucent: true)
            outgoing.checkOpacity(0.44, translucent: true)
            narrowPost.checkOpacity(0.44, translucent: true)
            widePost.checkOpacity(0.57, translucent: true)
            bubbleless.checkOpacity(1.0)
            roundVideo.checkOpacity(0.78)

            NagramiXTabSettings.update { $0.glassMessages = true }
            checkPreferences(translucent: false, glass: true)
            precondition(controller.historyNode.updates == [1, 2, 3, 4, 5, 6, 7])
            chat.checkOpacity(0.0, glass: true)
            outgoing.checkOpacity(0.0, glass: true)
            narrowPost.checkOpacity(0.0, glass: true)
            widePost.checkOpacity(0.0, glass: true)
            bubbleless.checkOpacity(1.0)
            roundVideo.checkOpacity(1.0)
            let glass = widePost.backdrop.currentGlass()!
            let effect = glass.effect
            let heights: [CGFloat] = [104.0, 144.0, 200.0]
            for height in heights {
                glass.frame.size.height = height
                glass.layoutSubviews()
                widePost.backdrop.maskView = UIView()
                widePost.render()
                precondition(widePost.backdrop.currentGlass() === glass && glass.effect === effect)
            }
            widePost.checkOpacity(0.0, glass: true)
            chat.backdrop.render(type: .incoming(.Top(side: true)), theme: ChatPresentationThemeData(isDark: true))
            if supportsNativeGlass {
                precondition(chat.backdrop.currentGlass()?.cornerConfiguration?.radii == [17, 17, 6, 6])
            }
            chat.backdrop.render(type: .incoming(.Bottom), theme: ChatPresentationThemeData(isDark: false))
            chat.backdrop.checkGlass(true, isDark: false, palette: 1)
            if supportsNativeGlass {
                precondition(chat.backdrop.currentGlass()?.cornerConfiguration?.radii == [6, 17, 17, 17])
            }
            chat.render()
            ChatMessageItemView(ids: [8], isDark: true).checkOpacity(0.0, glass: true)

            NagramiXTabSettings.update { $0.glassMessages = false }
            checkPreferences(translucent: false, glass: false)
            chat.checkOpacity(1.0)
            widePost.checkOpacity(1.0)
            NagramiXTabSettings.update { $0.glassMessages = true }

            let previousGlass = chat.backdrop.currentGlass()!
            NagramiXTabSettings.update { $0.translucentMessages = true }
            checkPreferences(translucent: true, glass: false)
            chat.checkOpacity(0.44, translucent: true)
            widePost.checkOpacity(0.57, translucent: true)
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
            ChatMessageItemView(ids: [1], isDark: true).checkOpacity(0.44, translucent: true)
            NagramiXTabSettings.update { $0.translucentMessages = false }
            precondition(translucencyDefaults.synchronize())
        case "read-off":
            precondition(translucencyDefaults.object(forKey: key) as? Bool == false)
            precondition(translucencyDefaults.object(forKey: glassKey) as? Bool == false)
            checkPreferences(translucent: false, glass: false)
            ChatMessageItemView(ids: [1], isDark: true).checkOpacity(1.0)
            // Confirm the pre-glass preference survives an app update.
            translucencyDefaults.removeObject(forKey: glassKey)
            checkPreferences(translucent: false, glass: false)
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
