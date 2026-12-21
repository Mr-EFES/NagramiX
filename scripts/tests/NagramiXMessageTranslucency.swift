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
    class var layerClass: AnyClass { CALayer.self }
    lazy var layer = (type(of: self).layerClass as! CALayer.Type).init()
    var frame: CGRect {
        get { self.layer.frame }
        set { self.layer.frame = newValue }
    }
    var bounds: CGRect { CGRect(origin: .zero, size: self.frame.size) }
    var mask: UIView?
    var alpha: CGFloat = 1.0
    private(set) weak var superview: UIView?
    private(set) var subviews: [UIView] = []

    init(frame: CGRect = .zero) { self.frame = frame }
    func layoutSubviews() {}

    func addSubview(_ view: UIView) {
        view.superview = self
        self.subviews.append(view)
    }

    func removeFromSuperview() {
        self.superview?.subviews.removeAll(where: { $0 === self })
        self.superview = nil
    }
}

class CALayer {
    var frame = CGRect.zero
    required init() {}
}

final class CAGradientLayer: CALayer {
    var updates = 0
    var colors: [UIColor]? {
        didSet { self.updates += 1 }
    }
    var locations: [NSNumber]?
}

enum CATransaction {
    static func begin() {}
    static func setDisableActions(_ value: Bool) { precondition(value) }
    static func commit() {}
}

struct UIColor: Equatable {
    let alpha: CGFloat
    var palette = 0
    var highlight: CGFloat = 0
    var cgColor: UIColor { self }
    static let white = UIColor(alpha: 1)
    func withAlphaComponent(_ alpha: CGFloat) -> UIColor {
        UIColor(alpha: alpha, palette: self.palette, highlight: self.highlight)
    }
    func mixedWith(_ other: UIColor, alpha: CGFloat) -> UIColor {
        precondition(other == .white)
        return UIColor(alpha: self.alpha, palette: self.palette, highlight: alpha)
    }
}

class ASDisplayNode {
    private var viewBlock: () -> UIView = { UIView() }
    lazy var view = self.viewBlock()
    var layer: CALayer { self.view.layer }
    var frame: CGRect {
        get { self.view.frame }
        set { self.view.frame = newValue }
    }
    var bounds: CGRect { self.view.bounds }
    var alpha: CGFloat {
        get { self.view.alpha }
        set { self.view.alpha = newValue }
    }
    var isUserInteractionEnabled = true
    init() {}
    func setViewBlock(_ factory: @escaping () -> UIView) { self.viewBlock = factory }
    func removeFromSupernode() { self.view.removeFromSuperview() }
}

final class PortalView {
    let view = UIView()
    func reloadPortal() {}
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

struct UIImage { let name: String }

final class PrincipalThemeEssentialGraphics {
    // MASK_IMAGES
}

private let maskInset: CGFloat = 1.0

final class BubbleBackdropMaskView: UIView {
    var image: UIImage?
    func updateFrame(_ frame: CGRect, animator: ControlledTransitionAnimator) {
        animator.updateFrame(layer: self.layer, frame: frame, completion: nil)
    }
}

final class ControlledTransitionAnimator {
    private(set) var writes: [ObjectIdentifier: Int] = [:]
    func updateFrame(layer: CALayer, frame: CGRect, completion: ((Bool) -> Void)?) {
        self.writes[ObjectIdentifier(layer), default: 0] += 1
        layer.frame = frame
        completion?(true)
    }
}

enum ListViewItemUpdateAnimation { case None }

protocol WallpaperBubbleBackgroundNode: ASDisplayNode {
    func reloadBindings()
}

final class SolidBubbleBackgroundNode: ASDisplayNode, WallpaperBubbleBackgroundNode {
    let color: UIColor
    init(color: UIColor) {
        self.color = color
        super.init()
    }
    func reloadBindings() {}
}

class WallpaperBackgroundNode {
    enum Direction { case incoming, outgoing, free }
    var available = true
    private(set) var requests = 0
    func hasBubbleBackground(for type: Direction) -> Bool { self.available }

    func makeBubbleBackground(for type: Direction) -> WallpaperBubbleBackgroundNode? {
        self.available ? SolidBubbleBackgroundNode(color: .white) : nil
    }

    func makeFreeBackground() -> PortalView? {
        self.requests += 1
        return PortalView()
    }
}

final class WallpaperBackgroundNodeImpl: WallpaperBackgroundNode {
    var nagramiXHasVideoWallpaper = false
}

// GLASS_NODE
// MASK_SELECTOR

final class ChatMessageBubbleBackdrop: ASDisplayNode {
    let isNodeLoaded = true
    var maskView: BubbleBackdropMaskView?
    var overrideMask = false
    var solidFill: UIColor?
    private var theme: ChatPresentationThemeData?
    private var currentType: ChatMessageBackgroundType?
    private var currentMaskMode: Bool?
    private var fixedMaskMode: Bool?
    private weak var backgroundNode: WallpaperBackgroundNode?
    private var essentialGraphics: PrincipalThemeEssentialGraphics?
    private var contentDrawsBubble: Bool?
    private var contentSolidFill: UIColor?
    private let graphics = PrincipalThemeEssentialGraphics()
    let wallpaper = WallpaperBackgroundNodeImpl()
    // BACKDROP_PROPERTIES
    // SET_TYPE
    // UPDATE_CONTENT
    // UPDATE_FRAME

    func insertSubnode(_ node: WallpaperBubbleBackgroundNode, at index: Int) { self.view.addSubview(node.view) }
    func updateTearBands(animation: ListViewItemUpdateAnimation) {}

    func render(type: ChatMessageBackgroundType, theme: ChatPresentationThemeData, maskMode: Bool = true) {
        self.setType(type: type, theme: theme, essentialGraphics: self.graphics, maskMode: maskMode, backgroundNode: self.wallpaper)
    }

    func checkGlass(_ active: Bool, isDark: Bool, palette: Int) {
        precondition(self.view.mask === self.maskView)
        if active {
            guard let glass = self.currentGlass(), let gradient = glass.layer as? CAGradientLayer else {
                preconditionFailure("Missing glass")
            }
            precondition(glass.alpha == 1 && glass.view.superview === self.view && glass.view.mask == nil)
            precondition(gradient.locations == [0, 0.23, 1])
            precondition(gradient.colors?.map(\.palette) == [palette, palette, palette])
            precondition(gradient.colors?.map(\.highlight) == [isDark ? 0.22 : 0.30, 0.0, 0.06])
            let hasTexture = !self.wallpaper.nagramiXHasVideoWallpaper && self.wallpaper.available
            let opacity: CGFloat = hasTexture ? (isDark ? 0.56 : 0.50) : (isDark ? 0.64 : 0.72)
            precondition(gradient.colors?.map(\.alpha) == [opacity, opacity, opacity])
        } else {
            precondition(self.currentGlass() == nil)
        }
    }

    func currentGlass() -> ASDisplayNode? { self.backgroundContent as? NagramiXGlassBubbleBackgroundNode }
}

final class ChatMessageBackground {
    var imageView: ASDisplayNode?
    // BACKGROUND_PROPERTIES

    func loadFillImage() {
        let imageView = ASDisplayNode()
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
            precondition((self.backdrop.backgroundContent as? SolidBubbleBackgroundNode)?.color == .white || self.backdrop.currentGlass() != nil)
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

private func finalizedTextSize(text: CGSize, footer: CGSize, hasDraft: Bool) -> CGSize {
    var boundingSize = text
    let statusSizeAndApply: (CGSize, Void)? = (footer, ())
    // TEXT_FOOTER_MEASUREMENT
    return boundingSize
}

private func measuredBubbleContent(proposed: CGFloat, finalized: CGSize, hasBubble: Bool, detached: Bool = false) -> CGFloat {
    enum Style { case bubble, bubbleless }
    struct Properties { let isDetached: Bool }
    let bubbleStyle: Style = hasBubble ? .bubble : .bubbleless
    let properties = Properties(isDetached: detached)
    let size = finalized
    var contentSize = CGSize(width: proposed, height: 0)
    // BUBBLE_WIDTH
    return contentSize.width
}

// FOOTER_TYPES

private func reactionFooter(width: CGFloat, itemSizes: [CGSize], layoutSize: CGSize, stackedContent: Bool, additionalInset: Bool) -> DateAndStatusVerticalLayout {
    let hasReactionButtons = !itemSizes.isEmpty
    let contentWidth: CGFloat? = stackedContent ? 90 : nil
    let verticalReactionsInset: CGFloat = additionalInset ? 8 : 3
    let additionalVerticalInset: CGFloat = additionalInset ? 1 : 0
    let verticalLayoutForWidth: (CGFloat) -> DateAndStatusVerticalLayout
    // FOOTER_LAYOUT
    return verticalLayoutForWidth(width)
}

@main struct MessageTranslucencyTests {
    static func checkReactionResize(_ row: ChatMessageItemView) {
        let backdrop = row.backdrop
        let material = backdrop.backgroundContent
        let mask = backdrop.maskView
        let requests = backdrop.wallpaper.requests
        let date = CGSize(width: 42, height: 15)
        let text = CGSize(width: 92, height: 48)
        let one = [CGSize(width: 62, height: 28)]
        let wrapped = [CGSize(width: 70, height: 28), CGSize(width: 75, height: 28)]
        let cases: [(CGFloat, [CGSize], Bool)] = [
            (180, [], false), (180, one, false), (100, wrapped, false),
            (180, one, true), (180, [], false), (180, one, false), (180, [], false),
        ]
        var emptyHeight: CGFloat?
        for (width, buttons, additionalInset) in cases {
            let footer = reactionFooter(width: width, itemSizes: buttons, layoutSize: date,
                                        stackedContent: true, additionalInset: additionalInset)
            precondition(footer.reactionPositions.count == buttons.count)
            for (position, button) in zip(footer.reactionPositions, buttons) {
                precondition(position.y + button.height <= footer.resultingHeight)
            }
            if !buttons.isEmpty {
                for scale: CGFloat in [2, 3] {
                    // The native date frame adds 1pt minus one device pixel.
                    precondition(footer.verticalInset + date.height + 1.0 - 1.0 / scale <= footer.resultingHeight,
                                 "Date must stay inside the reserved reaction footer")
                }
            }
            let finalSize = finalizedTextSize(text: text, footer: CGSize(width: width, height: footer.resultingHeight), hasDraft: false)
            let frame = CGRect(x: 8, y: 12, width: finalSize.width + 12, height: finalSize.height + 10)
            if buttons.isEmpty {
                precondition(emptyHeight == nil || emptyHeight == frame.height)
                emptyHeight = frame.height
            }
            row.render()
            let animator = ControlledTransitionAnimator()
            backdrop.updateFrame(frame, animator: animator)
            precondition(animator.writes.count == 3 && animator.writes.values.allSatisfy { $0 == 1 })
            precondition(backdrop.frame == frame && backdrop.view.mask === mask)
            precondition(material?.frame.size == frame.size && mask?.frame.size == frame.insetBy(dx: -1, dy: -1).size)
            precondition(backdrop.backgroundContent === material && backdrop.wallpaper.requests == requests)
        }
    }

    static func checkMasks(_ row: ChatMessageItemView) {
        let variants: [(ChatMessageBackgroundMergeType, String)] = [
            (.None, ""), (.Top(side: false), "MergedTop"), (.Top(side: true), "MergedTopSide"),
            (.Bottom, "MergedBottom"), (.Both, "MergedBoth"), (.Side, "MergedSide"), (.Extracted, "Extracted"),
        ]
        let backdrop = row.backdrop
        let mask = backdrop.maskView
        let glass = backdrop.currentGlass()
        let portal = glass?.view.subviews.first
        let requests = backdrop.wallpaper.requests
        let gradient = glass?.layer as? CAGradientLayer
        let colorUpdates = gradient?.updates
        let direction = row.outgoing ? "Outgoing" : "Incoming"
        for (merge, suffix) in variants {
            let type: ChatMessageBackgroundType = row.outgoing ? .outgoing(merge) : .incoming(merge)
            backdrop.render(type: type, theme: ChatPresentationThemeData(isDark: row.isDark))
            precondition(backdrop.maskView === mask && backdrop.view.mask === mask)
            precondition(mask?.image?.name == "chatMessageBackground" + direction + suffix + "MaskImage")
            precondition(backdrop.currentGlass() === glass && backdrop.wallpaper.requests == requests)
            precondition(gradient?.updates == colorUpdates && glass?.view.subviews.first === portal)
        }
        row.render()
    }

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
            let longReplyText = CGSize(width: 247, height: 168)
            let footer = CGSize(width: 287, height: 14)
            let longReply = finalizedTextSize(text: longReplyText, footer: footer, hasDraft: false)
            precondition(longReply == CGSize(width: 287, height: 182))
            precondition(finalizedTextSize(text: longReplyText, footer: footer, hasDraft: true) == longReplyText)
            for content in [longReply, CGSize(width: 298, height: 54), CGSize(width: 316, height: 190)] {
                precondition(measuredBubbleContent(proposed: 245, finalized: content, hasBubble: true) == content.width)
                precondition(measuredBubbleContent(proposed: 325, finalized: content, hasBubble: true) == 325)
                precondition(measuredBubbleContent(proposed: 245, finalized: content, hasBubble: true, detached: true) == 245)
                precondition(measuredBubbleContent(proposed: 245, finalized: content, hasBubble: false) == 245)
            }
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
            let rows = [chat, outgoing, narrowPost, widePost]
            rows.forEach(checkMasks)
            rows.forEach(checkReactionResize)

            NagramiXTabSettings.update { $0.glassMessages = true }
            checkPreferences(translucent: false, glass: true)
            precondition(controller.historyNode.updates == [1, 2, 3, 4, 5, 6, 7])
            chat.checkOpacity(0.0, glass: true)
            outgoing.checkOpacity(0.0, glass: true)
            narrowPost.checkOpacity(0.0, glass: true)
            widePost.checkOpacity(0.0, glass: true)
            bubbleless.checkOpacity(1.0)
            roundVideo.checkOpacity(1.0)
            rows.forEach(checkMasks)
            rows.forEach(checkReactionResize)
            for row in rows {
                let backdrop = row.backdrop
                let glass = backdrop.currentGlass()!
                let portal = glass.view.subviews.first!
                let mask = backdrop.maskView
                for size in [CGSize(width: 186, height: 48), CGSize(width: 340, height: 212), CGSize(width: 286, height: 120)] {
                    let animator = ControlledTransitionAnimator()
                    backdrop.updateFrame(CGRect(origin: CGPoint(x: 18, y: 7), size: size), animator: animator)
                    precondition(animator.writes.count == 3 && animator.writes.values.allSatisfy { $0 == 1 })
                    precondition(glass.frame == CGRect(origin: .zero, size: size))
                    precondition(mask?.frame == glass.frame.insetBy(dx: -1, dy: -1))
                    glass.view.layoutSubviews()
                    precondition(portal.frame == glass.frame)
                }
            }

            let chatGlass = chat.backdrop.currentGlass()!
            let requests = chat.backdrop.wallpaper.requests
            chat.backdrop.render(type: .incoming(.Bottom), theme: ChatPresentationThemeData(isDark: false))
            chat.backdrop.checkGlass(true, isDark: false, palette: 1)
            precondition(chat.backdrop.currentGlass() === chatGlass && chat.backdrop.wallpaper.requests == requests)

            chat.backdrop.wallpaper.nagramiXHasVideoWallpaper = true
            chat.render()
            chat.checkOpacity(0.0, glass: true)
            precondition(chat.backdrop.currentGlass() === chatGlass && chatGlass.view.subviews.isEmpty)
            chat.backdrop.wallpaper.nagramiXHasVideoWallpaper = false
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
            precondition(previousGlass.view.mask == nil && previousGlass.view.superview == nil)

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
