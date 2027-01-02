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
    let layer = CALayer()
    var frame: CGRect {
        get { self.layer.frame }
        set {
            self.hadMaskDuringResize = self.mask != nil
            self.layer.frame = newValue
            self.frameWrites += 1
        }
    }
    private(set) var frameWrites = 0
    private(set) var hadMaskDuringResize = false
    private var needsLayout = false
    private var laidOutSize = CGSize.zero
    private(set) var sizeAtMaskInstall = CGSize.zero
    // Native effects copy the mask at assignment. Mutating a retained view
    // must not change this record without another assignment.
    private(set) var copiedFrame: CGRect?
    private(set) var copiedImage: UIImage?
    var bounds: CGRect { CGRect(origin: .zero, size: self.frame.size) }
    private(set) var maskAssignments = 0
    var mask: UIView? {
        didSet {
            self.maskAssignments += 1
            self.sizeAtMaskInstall = self.laidOutSize
            self.copiedFrame = self.mask?.frame
            self.copiedImage = (self.mask as? UIImageView)?.image
        }
    }
    var alpha: CGFloat = 1.0
    var isUserInteractionEnabled = true
    private(set) weak var superview: UIView?
    private(set) var subviews: [UIView] = []
    var window: UIWindow? { self as? UIWindow ?? self.superview?.window }

    init(frame: CGRect = .zero) { self.frame = frame }
    func setNeedsLayout() { self.needsLayout = true }
    func layoutIfNeeded() {
        if self.needsLayout {
            self.laidOutSize = self.bounds.size
            self.needsLayout = false
        }
    }
    func didMoveToWindow() {}
    func layoutSubviews() {}
    static func performWithoutAnimation(_ body: () -> Void) { body() }

    func addSubview(_ view: UIView) {
        view.superview = self
        self.subviews.append(view)
        if self.window != nil {
            view.notifyWindowChanged()
        }
    }

    func removeFromSuperview() {
        let wasInWindow = self.window != nil
        self.superview?.subviews.removeAll(where: { $0 === self })
        self.superview = nil
        if wasInWindow {
            self.notifyWindowChanged()
        }
    }

    private func notifyWindowChanged() {
        self.didMoveToWindow()
        self.subviews.forEach { $0.notifyWindowChanged() }
    }
}

final class UIWindow: UIView {}

class CALayer {
    var mask: CALayer?
    weak var superlayer: CALayer?
    private(set) var sublayers: [CALayer] = []
    func addSublayer(_ layer: CALayer) {
        layer.superlayer = self
        self.sublayers.append(layer)
    }
    func removeFromSuperlayer() {
        self.superlayer?.sublayers.removeAll { $0 === self }
        self.superlayer = nil
    }
    var opacity: Float = 1.0
    var transform = Transform()
    struct Transform { var m11: CGFloat = 1.0 }
    var position: CGPoint { self.frame.center }
    var frame = CGRect.zero
    var presentationStart: CGRect?
    var bounds: CGRect {
        get { CGRect(origin: .zero, size: self.frame.size) }
        set { self.frame.size = newValue.size }
    }
    var displayed: CALayer?
    private var animations: [String: CABasicAnimation] = [:]
    func presentation() -> CALayer? { self.displayed }
    func animationKeys() -> [String]? { Array(self.animations.keys) }
    func animation(forKey key: String) -> Any? { self.animations[key] }
    func add(_ animation: CABasicAnimation, forKey key: String) { self.animations[key] = animation }
    func removeAnimation(forKey key: String) { self.animations[key] = nil }
    var fades = 0
    func animateAlpha(from: CGFloat, to: CGFloat, duration: Double) { self.fades += 1 }
    required init() {}
}

struct UIColor: Equatable {
    let alpha: CGFloat
    var palette = 0
    static let white = UIColor(alpha: 1)
    static let clear = UIColor(alpha: 0)
    func withAlphaComponent(_ alpha: CGFloat) -> UIColor {
        UIColor(alpha: alpha, palette: self.palette)
    }
}

extension UIColor {
    init(white: CGFloat, alpha: CGFloat) { self.init(alpha: alpha) }
}

enum ComponentTransition { case immediate }

// The host records the component boundary. Geometry, mask selection, tint
// lookup and glass lifecycle come from the shipping Telegram sources.
final class GlassBackgroundView: UIView {
    // PANEL_API
    static var useCustomGlassImpl = false
    private(set) var nativeView: UIView? = useCustomGlassImpl ? nil : UIView()
    private(set) var renewals = 0

    func renewNativeView() {
        precondition(self.nativeView != nil && self.nativeView?.mask == nil)
        precondition(!self.bounds.isEmpty && self.nativeView?.bounds == self.bounds)
        self.nativeView = UIView(frame: self.bounds)
        self.renewals += 1
    }

    private(set) var updates = 0
    private(set) var radii: CornerRadii?
    private(set) var dark: Bool?

    func update(size: CGSize, cornerRadii: CornerRadii, isDark: Bool, tintColor: TintColor,
                isInteractive: Bool, transition: ComponentTransition) {
        if let nativeView, nativeView.bounds.size != size {
            nativeView.frame = CGRect(origin: .zero, size: size)
        }
        let effect = tintColor.nativeEffect(isDark: isDark)
        precondition(size == self.bounds.size && size == self.transitionView.bounds.size)
        precondition(!isInteractive && tintColor.kind == .untinted && tintColor.innerColor == nil)
        precondition(!effect.isClear && effect.color == nil)
        self.radii = cornerRadii
        self.dark = isDark
        self.updates += 1
    }
}

class ASDisplayNode {
    private(set) var view = UIView()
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
    func setViewBlock(_ create: () -> UIView) { self.view = create() }
    var isHidden = false
    var clipsToBounds = false
    var position: CGPoint { self.layer.position }
    private(set) weak var supernode: ASDisplayNode?
    func addSubnode(_ node: ASDisplayNode) {
        precondition(node.supernode == nil)
        node.supernode = self
        self.view.addSubview(node.view)
    }
    func insertSubnode(_ node: ASDisplayNode, belowSubnode sibling: ASDisplayNode) {
        precondition(sibling.supernode === self)
        self.addSubnode(node)
    }
    func removeFromSupernode() {
        self.supernode = nil
        self.view.removeFromSuperview()
    }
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

final class UIImage: NSObject {
    let name: String
    init(name: String) { self.name = name }
}

final class UIImageView: UIView {
    enum Autoresizing { case flexibleWidth, flexibleHeight }
    var autoresizingMask: Set<Autoresizing> = []
    var image: UIImage?
}

final class PrincipalThemeEssentialGraphics {
    // MASK_IMAGES
}

private let maskInset: CGFloat = 1.0

final class BubbleBackdropMaskView: UIView {
    let shapeLayer = CALayer()
    var image: UIImage?
    func updateFrame(_ frame: CGRect, animator: ControlledTransitionAnimator) {
        animator.updateFrame(layer: self.layer, frame: frame, completion: nil)
        animator.updateFrame(layer: self.shapeLayer, frame: CGRect(origin: .zero, size: frame.size), completion: nil)
    }
    func updateFrame(_ frame: CGRect, transition: ContainedViewLayoutTransition) {
        self.updateFrame(frame, animator: transition.animator)
    }
    func updateFrame(_ frame: CGRect, transition: CombinedTransition) {
        self.updateFrame(frame, animator: transition.animator)
    }
}

// Model the Core Animation boundary only. The interpolator, bounds
// registration, merge and completion paths below are extracted from Display.
func CACurrentMediaTime() -> Double { 0 }
struct CAMediaTimingFunction {
    enum Name { case linear }
    init(name: Name) {}
}
class CAPropertyAnimation {
    let keyPath: String
    init(keyPath: String) { self.keyPath = keyPath }
}
final class CABasicAnimation: CAPropertyAnimation {
    enum FillMode { case both }
    var speed = 0.0, beginTime = 0.0, timeOffset = 0.0, duration = 0.0
    var fillMode = FillMode.both
    var fromValue: Any?, toValue: Any?
    var timingFunction: CAMediaTimingFunction?
    var isRemovedOnCompletion = true
}

// CONTROLLED_SAMPLES

enum ControlledTransition {
    final class NativeAnimator: ControlledTransitionAnimator {
        private var animations: [ControlledTransitionProperty] = []
        override var duration: Double { 0.3 }
        func sample(_ fraction: CGFloat) {
            for animation in self.animations { animation.update(at: fraction) }
        }
        // NATIVE_ANIMATOR
    }
}

final class SharedDisplayLinkDriver {
    enum FramesPerSecond { case max }
    final class Link {
        var update: ((CGFloat) -> Void)?
        func invalidate() { self.update = nil }
    }
    static let shared = SharedDisplayLinkDriver()
    private(set) var link: Link?
    func add(framesPerSecond: FramesPerSecond, _ update: @escaping (CGFloat) -> Void) -> Link {
        let link = Link()
        link.update = update
        self.link = link
        return link
    }
}

final class CoreListAnimator: ControlledTransitionAnimator {
    override var duration: Double { 0.3 }
}

class ControlledTransitionAnimator {
    var duration: Double { 0.0 }
    var pendingSend: ((Bool) -> Void)?
    var defersCompletion = false
    var pendingResize: ((Bool) -> Void)?
    private(set) var fades: [ObjectIdentifier] = []
    private(set) var moves: [ObjectIdentifier: CGPoint] = [:]
    private(set) var scales: [ObjectIdentifier: CGFloat] = [:]
    func updateAlpha(layer: CALayer, alpha: CGFloat, completion: ((Bool) -> Void)?) {
        guard layer.opacity != Float(alpha) else { return }
        layer.opacity = Float(alpha)
        self.fades.append(ObjectIdentifier(layer))
        self.complete(completion)
    }
    func animatePosition(layer: CALayer, from: CGPoint, to: CGPoint, completion: ((Bool) -> Void)?) {
        self.moves[ObjectIdentifier(layer)] = from
        self.complete(completion)
    }
    func animateScale(layer: CALayer, from: CGFloat, to: CGFloat, completion: ((Bool) -> Void)?) {
        precondition(from.isFinite && to.isFinite)
        self.scales[ObjectIdentifier(layer)] = from
        self.complete(completion)
    }
    private var targetCenter: CGPoint?
    func complete(_ callback: ((Bool) -> Void)?) {
        guard let callback else { return }
        if self.defersCompletion {
            precondition(self.pendingResize == nil)
            self.pendingResize = callback
        } else {
            callback(true)
        }
    }

    func updatePosition(layer: CALayer, position: CGPoint, completion: ((Bool) -> Void)?) {
        self.targetCenter = position
        if position != CGPoint(x: layer.frame.midX, y: layer.frame.midY) {
            self.complete(completion)
        }
    }

    func updateBounds(layer: CALayer, bounds: CGRect, completion: ((Bool) -> Void)?) {
        let center = self.targetCenter!
        self.targetCenter = nil
        guard layer.frame.size != bounds.size else { return }
        self.updateFrame(layer: layer, frame: CGRect(x: center.x - bounds.width / 2, y: center.y - bounds.height / 2,
                                                     width: bounds.width, height: bounds.height), completion: completion)
    }

    private(set) var writes: [ObjectIdentifier: Int] = [:]
    func updateFrame(layer: CALayer, frame: CGRect, completion: ((Bool) -> Void)?) {
        self.writes[ObjectIdentifier(layer), default: 0] += 1
        layer.presentationStart = layer.frame
        layer.frame = frame
        self.complete(completion)
    }
}

struct ContainedViewLayoutTransition {
    let animator: ControlledTransitionAnimator
    var isAnimated = true
    static var immediate: Self { Self(animator: ControlledTransitionAnimator(), isAnimated: false) }
    func updateFrame(layer: CALayer, frame: CGRect) {
        self.animator.updateFrame(layer: layer, frame: frame, completion: nil)
    }
    func updateFrame(node: ASDisplayNode, frame: CGRect, completion: ((Bool) -> Void)?) {
        self.animator.updateFrame(layer: node.layer, frame: frame, completion: completion)
    }
}

struct CombinedTransition {
    let animator: ControlledTransitionAnimator
    var isAnimated: Bool { true }
    func animateFrame(layer: CALayer, from: CGRect, completion: ((Bool) -> Void)? = nil) {
        layer.presentationStart = from
        if let completion {
            precondition(self.animator.pendingSend == nil)
            self.animator.pendingSend = completion
        }
    }
    func updateFrame(layer: CALayer, frame: CGRect, completion: ((Bool) -> Void)? = nil) {
        self.animator.updateFrame(layer: layer, frame: frame, completion: completion)
    }
}

enum ListViewItemUpdateAnimation { case None }
typealias BubbleTearBand = CGRect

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
    func hasBubbleBackground(for type: Direction) -> Bool { self.available }

    func makeBubbleBackground(for type: Direction) -> WallpaperBubbleBackgroundNode? {
        self.available ? SolidBubbleBackgroundNode(color: .white) : nil
    }

}

final class WallpaperBackgroundNodeImpl: WallpaperBackgroundNode {
    var nagramiXHasVideoWallpaper = false
}

// GLASS_NODE
// MASK_SELECTOR
// BUBBLE_GEOMETRY

final class ChatMessageBubbleBackdrop: ASDisplayNode {
    let isNodeLoaded = true
    var maskView: BubbleBackdropMaskView?
    var overrideMask = false { didSet { self.maskView?.image = nil } }
    var hasImage: Bool { self.backgroundContent != nil }
    var solidFill: UIColor?
    private var theme: ChatPresentationThemeData?
    private var currentType: ChatMessageBackgroundType?
    private var currentMaskMode: Bool?
    private var fixedMaskMode: Bool?
    private var tearBands: [BubbleTearBand] = []
    private weak var backgroundNode: WallpaperBackgroundNode?
    private var essentialGraphics: PrincipalThemeEssentialGraphics?
    private var contentDrawsBubble: Bool?
    private var contentSolidFill: UIColor?
    private let graphics = PrincipalThemeEssentialGraphics()
    let wallpaper = WallpaperBackgroundNodeImpl()
    // BACKDROP_PROPERTIES
    // SET_TYPE
    // UPDATE_CONTENT
    // UPDATE_FRAMES

    func insertSubnode(_ node: WallpaperBubbleBackgroundNode, at index: Int) { self.view.addSubview(node.view) }
    func updateTearBands(animation: ListViewItemUpdateAnimation) {}

    func render(type: ChatMessageBackgroundType, theme: ChatPresentationThemeData, maskMode: Bool = true) {
        self.setType(type: type, theme: theme, essentialGraphics: self.graphics, maskMode: maskMode, backgroundNode: self.wallpaper)
    }

    func checkGlass(_ active: Bool, isDark: Bool) {
        if active {
            guard let panel = self.currentPanel(), let glass = self.currentGlass(), let mask = self.maskView else {
                preconditionFailure("Missing glass")
            }
            precondition(glass.alpha == 1 && glass.view.superview === self.view && glass.view.mask == nil)
            precondition(self.view.mask == nil)
            if panel.transitionView !== panel && self.tearBands.isEmpty && panel.transitionView.bounds.isEmpty {
                precondition(panel.transitionView.mask == nil)
            } else if panel.transitionView !== panel && self.tearBands.isEmpty {
                guard let silhouette = panel.transitionView.mask as? UIImageView else {
                    preconditionFailure("An effect must not copy the animated Telegram mask")
                }
                precondition(silhouette.image === mask.image && silhouette.frame == mask.frame,
                             "The glass must match the current Telegram silhouette and reaction footer")
                precondition(silhouette.autoresizingMask.isEmpty)
                precondition(panel.transitionView.copiedFrame == mask.frame && panel.transitionView.copiedImage === mask.image)
                precondition(panel.transitionView.sizeAtMaskInstall == panel.transitionView.bounds.size)
                precondition(silhouette.subviews.isEmpty && silhouette.layer.presentationStart == nil)
            } else {
                precondition(panel.transitionView.mask === mask)
            }
            precondition(!panel.isUserInteractionEnabled && !glass.isUserInteractionEnabled)
            precondition(self.view.subviews.count == 1 && glass.view.subviews.count == 1)
            precondition(panel.superview === glass.view)
            if !self.bounds.isEmpty {
                precondition(panel.dark == isDark)
                precondition(panel.frame.contains(self.bounds.insetBy(dx: -1, dy: -1)))
                precondition(panel.radii == .init(radius: 0))
                precondition(mask.frame.offsetBy(dx: panel.frame.minX, dy: panel.frame.minY) ==
                             self.bounds.insetBy(dx: -1, dy: -1))
            }
        } else {
            precondition(self.currentGlass() == nil && self.view.mask === self.maskView)
            precondition(self.maskView?.frame == self.bounds.insetBy(dx: -1, dy: -1))
        }
    }

    func currentGlass() -> ASDisplayNode? { self.backgroundContent as? NagramiXGlassBubbleBackgroundNode }
    func currentPanel() -> GlassBackgroundView? { (self.backgroundContent as? NagramiXGlassBubbleBackgroundNode)?.panel }
}

final class ChatMessageBackground {
    let layer = CALayer()
    var imageView: ASDisplayNode?
    // BACKGROUND_PROPERTIES

    func animateForeground(sourceView: UIView, into host: UIView) {
        // FOREGROUND_SEND
        host.addSubview(sourceView)
    }

    func loadFillImage() {
        let imageView = ASDisplayNode()
        self.imageView = imageView
        // INITIAL_IMAGE_OPACITY
    }
}

final class CircleMaskProbe {
    let maskLayer = CALayer()
    let backdropMaskForeground = CALayer()
    private var ownsBackdropMask = false
    var bubbleBackgroundNode: ChatMessageBackground?
    var bubbleBackdropNode: ChatMessageBubbleBackdrop?
    // CIRCLE_MASK_METHODS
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
    // BUBBLE_SEND_POLICY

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
    enum SendSource { case textInput, mediaInput }

    static func usesSendTransition(itemNode: ChatMessageItemView, source: SendSource, visibleHeight: CGFloat) -> Bool {
        // SEND_ANIMATION_GATE
        return true
    }

    static func checkOversizedSend(_ row: ChatMessageItemView, nativeGlass: Bool) {
        let backdrop = row.backdrop
        let height: CGFloat = 1100
        let viewport: CGFloat = 340
        backdrop.frame = CGRect(x: 12, y: 7, width: 320, height: height)
        precondition(usesSendTransition(itemNode: row, source: .textInput, visibleHeight: viewport) != nativeGlass,
                     "A tall native glass message must stay in the history while its text is sent")
        for visibleHeight in [height, height + 1, 0] {
            precondition(usesSendTransition(itemNode: row, source: .textInput, visibleHeight: visibleHeight))
        }
        precondition(usesSendTransition(itemNode: row, source: .mediaInput, visibleHeight: viewport))
        if nativeGlass {
            let panel = backdrop.currentPanel()!
            let surface = panel.transitionView
            let initial = surface.mask
            let layouts = surface.frameWrites
            let updates = panel.updates
            for offset: CGFloat in [0, 380, 760, 200, 760] {
                backdrop.frame = CGRect(x: 12, y: 7 - offset, width: 320, height: height)
                precondition(panel.transitionView === surface && surface.mask === initial && panel.updates == updates && surface.frameWrites == layouts)
                backdrop.checkGlass(true, isDark: row.isDark)
            }
            backdrop.frame.size.height = viewport
            precondition(panel.transitionView !== surface && panel.transitionView.frameWrites == 1)
            precondition(panel.transitionView.bounds.height == viewport + 16 && panel.transitionView.layer.presentationStart == nil,
                         "Immediate native resize must update the UIKit view without a layer animation")
            precondition(usesSendTransition(itemNode: row, source: .textInput, visibleHeight: viewport))
        }
    }

    static func checkReactionResize(_ row: ChatMessageItemView) {
        let backdrop = row.backdrop
        let material = backdrop.backgroundContent
        let mask = backdrop.maskView
        let panel = backdrop.currentPanel()
        let date = CGSize(width: 42, height: 15)
        let text = CGSize(width: 92, height: 48)
        let one = [CGSize(width: 62, height: 28)]
        let wrapped = [CGSize(width: 70, height: 28), CGSize(width: 75, height: 28)]
        let cases: [(CGFloat, [CGSize], Bool)] = [
            (180, [], false), (180, one, false), (100, wrapped, false),
            (180, one, true), (180, [], false), (180, one, false), (180, [], false),
        ]
        var emptyHeight: CGFloat?
        for (index, (width, buttons, additionalInset)) in cases.enumerated() {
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
            var completed = false
            switch index % 3 {
            case 0:
                backdrop.updateFrame(frame, animator: animator) { completed = true }
            case 1:
                backdrop.updateFrame(frame, transition: ContainedViewLayoutTransition(animator: animator)) { completed = true }
            default:
                backdrop.updateFrame(frame, transition: CombinedTransition(animator: animator)) { completed = true }
            }
            // A stable size does not reconfigure the glass. Every changed
            // layer receives at most one frame from this reaction animator.
            precondition(completed && animator.writes.values.allSatisfy { $0 == 1 })
            for layer in [backdrop.layer, material!.layer] {
                precondition(animator.writes[ObjectIdentifier(layer)] == 1)
            }
            for layer in [mask!.layer, mask!.shapeLayer] {
                if let panel, panel.transitionView !== panel {
                    precondition(animator.writes[ObjectIdentifier(layer)] == nil)
                } else {
                    precondition(animator.writes[ObjectIdentifier(layer)] == 1)
                }
            }
            precondition(backdrop.frame == frame && backdrop.maskView === mask)
            precondition(material?.frame.size == frame.size && mask?.frame.size == frame.insetBy(dx: -1, dy: -1).size)
            precondition(backdrop.backgroundContent === material && backdrop.currentPanel() === panel)
            backdrop.checkGlass(panel != nil, isDark: row.isDark)
            if let panel {
                precondition(panel.frame.height == frame.height + 16)
                precondition(panel.transitionView.bounds.size == panel.frame.size)
                if index > 0 && index < 3 {
                    precondition(animator.writes[ObjectIdentifier(panel.layer)] == 1)
                    if panel !== panel.transitionView {
                        precondition(animator.writes[ObjectIdentifier(panel.transitionView.layer)] == nil)
                    }
                }
            }
        }
    }

    static func checkLiveTranscription(_ row: ChatMessageItemView) {
        let backdrop = row.backdrop
        let window = UIWindow()
        window.addSubview(backdrop.view)
        defer { backdrop.view.removeFromSuperview() }
        let panel = backdrop.currentPanel()!
        precondition(panel.transitionView !== panel)
        let collapsed = CGRect(x: 192, y: 7, width: 172, height: 59)
        let short = CGRect(x: 54, y: 7, width: 310, height: 101)
        let wider = CGRect(x: 32, y: 7, width: 332, height: 101)
        let long = CGRect(x: 32, y: 7, width: 332, height: 455)
        let taller = CGRect(x: 32, y: 7, width: 332, height: 700)
        // From the two recordings: edit a reply, then expand a narrow player.
        // Include a height-only edit, a width-only change and a partial transcript.
        let reply = CGRect(x: 39, y: 7, width: 331, height: 96)
        let edited = CGRect(x: 39, y: 7, width: 339, height: 116)
        let voice = CGRect(x: 157, y: 7, width: 215, height: 62)
        let transcript = CGRect(x: 33, y: 7, width: 345, height: 165)
        backdrop.frame = reply
        let sequence = [edited, edited.insetBy(dx: 0, dy: -10), reply, voice, transcript, voice, transcript,
                        collapsed, short, wider, collapsed, long, taller, long, collapsed, long, collapsed, short]
        for (index, rect) in sequence.enumerated() {
            row.render()
            let oldSurface = panel.transitionView
            let previous = oldSurface.mask
            let before = panel.renewals
            let animator = ControlledTransitionAnimator()
            switch index % 3 {
            case 0: backdrop.updateFrame(rect, animator: animator)
            case 1: backdrop.updateFrame(rect, transition: ContainedViewLayoutTransition(animator: animator))
            default: backdrop.updateFrame(rect, transition: CombinedTransition(animator: animator))
            }
            let surface = panel.transitionView
            precondition(surface !== oldSurface && panel.renewals == before + 1,
                         "The old native surface survived a live edit or transcript resize")
            precondition(previous != nil && oldSurface.mask == nil && surface.frameWrites == 1)
            precondition(animator.writes[ObjectIdentifier(surface.layer)] == nil)
            precondition(!surface.hadMaskDuringResize && surface.sizeAtMaskInstall == surface.bounds.size,
                         "The old mask must be detached before resizing and replaced after layout")
            precondition(surface.mask !== previous && surface.bounds.height == rect.height + 16)
            precondition(surface.bounds.size == panel.frame.size && backdrop.frame == rect)
            precondition(surface.mask?.frame.height == rect.height + 2 && surface.mask?.frame.width == rect.width + 2)
            backdrop.checkGlass(true, isDark: row.isDark)
            let installed = surface.mask
            row.render()
            precondition(surface.mask === installed && panel.transitionView === surface && panel.renewals == before + 1)
            precondition(surface.frameWrites == 1)
        }
    }

    static func checkTranscriptFrames(_ row: ChatMessageItemView) {
        let backdrop = row.backdrop
        let glass = backdrop.currentGlass() as! NagramiXGlassBubbleBackgroundNode
        let panel = glass.panel
        let small = CGRect(x: 0, y: 0, width: 220, height: 84)
        let full = CGRect(x: 0, y: 0, width: 338, height: 338)
        let partial = CGRect(x: 0, y: 0, width: 338, height: 145)
        backdrop.frame = small
        var surface: UIView { panel.transitionView }
        func verify(_ visible: CGRect) {
            let frame = NagramiXGlassBubbleBackgroundNode.materialFrame(in: visible)
            precondition(glass.bounds == visible && panel.frame.origin == frame.origin && panel.frame.contains(frame))
            precondition(surface.bounds == panel.bounds && backdrop.view.subviews.count == 1)
            if glass.resize == nil || surface === panel {
                precondition(panel.frame == frame)
            }
            if surface !== panel {
                precondition(surface.sizeAtMaskInstall == surface.bounds.size, "Native glass mask installed before layout caught up with transcript")
                precondition(surface.copiedFrame == backdrop.maskView?.frame && surface.copiedImage === backdrop.maskView?.image)
            }
            precondition(surface.mask?.frame == visible.insetBy(dx: -1, dy: -1)
                .offsetBy(dx: -panel.frame.minX, dy: -panel.frame.minY))
        }
        for native in [true, false] {
            for target in [full, small, partial, full, partial, small] {
                let from = backdrop.bounds
                let before = panel.renewals
                let animator: ControlledTransitionAnimator = native ? ControlledTransition.NativeAnimator() : CoreListAnimator()
                animator.defersCompletion = true
                var finished = 0
                backdrop.updateFrame(target, animator: animator) { finished += 1 }
                verify(from)
                let trackingSurface = surface
                let link = SharedDisplayLinkDriver.shared.link
                backdrop.layer.displayed = CALayer()
                for step in 0 ... 33 {
                    let fraction = CGFloat(step) / 32
                    let visible = from.interpolate(with: target, fraction: fraction)
                    if let animator = animator as? ControlledTransition.NativeAnimator {
                        animator.sample(fraction)
                    } else {
                        backdrop.layer.displayed?.bounds = visible
                        link!.update!(1 / 120)
                    }
                    verify(visible)
                    let updates = panel.updates
                    let mask = surface.mask
                    row.render()
                    verify(visible)
                    precondition(panel.updates == updates && surface.mask === mask && finished == 0)
                    precondition(surface === trackingSurface, "Do not replace the material on animation frames")
                }
                if let animator = animator as? ControlledTransition.NativeAnimator {
                    animator.finishAnimation()
                } else {
                    animator.pendingResize!(true)
                    precondition(link!.update == nil)
                }
                backdrop.layer.displayed = nil
                precondition(finished == 1 && glass.resize == nil)
                verify(target)
                if surface !== panel {
                    precondition(surface !== trackingSurface && trackingSurface.mask == nil)
                    precondition(panel.renewals - before <= 2)
                }
                backdrop.checkGlass(true, isDark: row.isDark)
            }
        }
        // Collapse before expansion finishes, reopen to the first target,
        // then deliver the first completion late.
        let first = ControlledTransition.NativeAnimator()
        backdrop.updateFrame(full, animator: first)
        first.sample(0.5)
        let mid = small.interpolate(with: full, fraction: 0.5)
        backdrop.layer.displayed = CALayer()
        backdrop.layer.displayed?.bounds = mid
        let collapse = ControlledTransition.NativeAnimator()
        backdrop.updateFrame(small, animator: collapse)
        verify(mid)
        collapse.sample(0.5)
        let quarter = small.interpolate(with: full, fraction: 0.25)
        backdrop.layer.displayed?.bounds = quarter
        let reopen = ControlledTransition.NativeAnimator()
        backdrop.updateFrame(full, animator: reopen)
        reopen.merge(with: collapse, forceRestart: true)
        first.finishAnimation()
        verify(quarter)
        reopen.sample(0.5)
        verify(quarter.interpolate(with: full, fraction: 0.5))
        reopen.finishAnimation()
        verify(full)
        backdrop.layer.displayed = nil
        let interrupted = CoreListAnimator()
        interrupted.defersCompletion = true
        backdrop.updateFrame(small, animator: interrupted)
        let stale = SharedDisplayLinkDriver.shared.link!
        backdrop.frame = partial
        interrupted.pendingResize!(false)
        precondition(stale.update == nil && glass.resize == nil)
        precondition(panel.frame == NagramiXGlassBubbleBackgroundNode.materialFrame(in: partial))
    }

    // Expand eight neighbouring voice notes in order. The last two stay
    // visible together while the list re-applies the earlier rows.
    static func checkVoiceSequence(glass: Bool) {
        func drainMainQueue() {
            var ready = false
            DispatchQueue.main.async(execute: DispatchWorkItem { ready = true })
            let deadline = Date(timeIntervalSinceNow: 2)
            while !ready && Date() < deadline {
                _ = RunLoop.main.run(mode: .default, before: deadline)
            }
            precondition(ready, "Main queue did not process pending glass updates")
        }
        let widths: [CGFloat] = [286, 215, 228, 338, 334, 164, 338, 278]
        let heights: [CGFloat] = [265, 150, 185, 387, 246, 85, 390, 205]
        let window = UIWindow()
        let theme = ChatPresentationThemeData(isDark: true)
        let rows = widths.indices.map { ChatMessageItemView(ids: [200 + $0], isDark: true, outgoing: true) }
        let types = widths.indices.map { i in
            ChatMessageBackgroundType.outgoing(.init(top: i < rows.count - 1, bottom: i > 0, side: false))
        }
        let masks = rows.enumerated().map { i, row -> UIImage in
            let backdrop = row.backdrop
            window.addSubview(backdrop.view)
            backdrop.frame = CGRect(x: 0, y: 0, width: widths[i], height: 62)
            backdrop.render(type: types[i], theme: theme)
            return backdrop.maskView!.image!
        }
        precondition(masks.last!.name == "chatMessageBackgroundOutgoingMergedBottomMaskImage")
        for i in rows.indices {
            let backdrop = rows[i].backdrop
            let target = CGRect(x: 0, y: 0, width: i == 5 ? 290 : 346, height: heights[i])
            if glass {
                var animator: ControlledTransition.NativeAnimator? = .init()
                backdrop.updateFrame(target, animator: animator!)
                animator!.sample(0.5)
                if i % 2 == 0 { animator!.finishAnimation() }
                // Otherwise discard the animator along with its bounds
                // property, without a final sample or completion.
                animator = nil
                drainMainQueue()
            } else {
                backdrop.frame = target
            }
            for j in rows.indices {
                let current = rows[j].backdrop
                current.render(type: types[j], theme: theme)
                precondition(current.maskView?.image === masks[j])
                precondition(current.bounds.height == (j <= i ? heights[j] : 62))
                precondition(current.backgroundContent?.bounds == current.bounds,
                             "The glass stayed at a player or intermediate size after the animator was discarded")
                precondition(current.clipsToBounds)
                current.checkGlass(glass, isDark: true)
            }
        }
        guard glass else { return }
        let last = rows.last!.backdrop
        let animator = CoreListAnimator()
        animator.defersCompletion = true
        last.updateFrame(CGRect(x: 0, y: 0, width: widths.last!, height: 62), animator: animator)
        last.layer.displayed = CALayer()
        let sampled = CGRect(x: 0, y: 0, width: 336, height: 180)
        last.layer.displayed?.bounds = sampled
        let link = SharedDisplayLinkDriver.shared.link!
        link.update!(1 / 120)
        // Core Animation can present the next, smaller rectangle before
        // the next display-link tick. It must not cut off the sampled tail.
        let next = CGRect(x: 0, y: 0, width: 330, height: 160)
        last.layer.displayed?.bounds = next
        let panel = last.currentPanel()!
        let shape = panel.transitionView.copiedFrame!.offsetBy(dx: panel.frame.minX, dy: panel.frame.minY)
        let visible = last.clipsToBounds ? shape.intersection(next) : shape
        precondition(visible.contains(sampled), "Parent rectangle clipped the glass tail between display-link samples")
        animator.pendingResize = nil
        last.layer.displayed = nil
        drainMainQueue()
        precondition(last.clipsToBounds && link.update == nil)
        last.checkGlass(true, isDark: true)

        // A delayed cleanup for an abandoned expansion must not end a
        // subsequent animation or remove its live Telegram mask.
        let abandoned = CoreListAnimator()
        abandoned.defersCompletion = true
        last.updateFrame(sampled, animator: abandoned)
        abandoned.pendingResize = nil
        let newer = ControlledTransition.NativeAnimator()
        last.updateFrame(next, animator: newer)
        newer.sample(0.5)
        let current = panel.transitionView.mask
        drainMainQueue()
        precondition(current != nil && panel.transitionView.mask === current && !last.clipsToBounds)
        newer.finishAnimation()
        precondition(last.clipsToBounds && last.bounds == next)
        last.checkGlass(true, isDark: true)
    }

    static func checkLongGlassResize(_ row: ChatMessageItemView) {
        let backdrop = row.backdrop
        let window = UIWindow()
        window.addSubview(backdrop.view)
        defer { backdrop.view.removeFromSuperview() }
        let panel = backdrop.currentPanel()!
        let glass = backdrop.currentGlass() as! NagramiXGlassBubbleBackgroundNode
        func rect(_ height: CGFloat) -> CGRect {
            // A stationary center never schedules the native position animation.
            return CGRect(x: 8, y: 120 - height / 2, width: 336, height: height)
        }
        backdrop.frame = rect(820)
        let initial = panel.transitionView
        let target = rect(1170)
        // Model a parent which has already resized the two layer bounds.
        // The last size actually committed to UIKit is still the smaller one.
        let frame = NagramiXGlassBubbleBackgroundNode.materialFrame(in: CGRect(origin: .zero, size: target.size))
        panel.layer.frame = frame
        initial.layer.frame = CGRect(origin: .zero, size: frame.size)
        backdrop.frame = target
        precondition(initial !== panel.transitionView, "Pre-sized layers hid a height-only edit")
        for i in 0 ..< 10 {
            for (step, height) in [CGFloat(820), 2400, 3980, 2400, 1170].enumerated() {
                let target = rect(height)
                let animator = ControlledTransitionAnimator()
                animator.defersCompletion = true
                var completions = 0
                switch (step + i) % 3 {
                case 0: backdrop.updateFrame(target, animator: animator) { completions += 1 }
                case 1: backdrop.updateFrame(target, transition: ContainedViewLayoutTransition(animator: animator)) { completions += 1 }
                default: backdrop.updateFrame(target, transition: CombinedTransition(animator: animator)) { completions += 1 }
                }
                let surface = panel.transitionView
                let firstMask = surface.mask
                precondition(completions == 0 && firstMask != nil)
                // Simulate a clipped content layer or a stale internal mask copy at the end of the animation.
                glass.layer.frame.size.height = 300
                animator.pendingResize!(true)
                precondition(completions == 1 && backdrop.frame == target && glass.frame == backdrop.bounds)
                precondition(panel.transitionView === surface && surface.mask !== firstMask)
                precondition(surface.bounds.height == height + 16 && surface.mask?.bounds.height == height + 2)
                backdrop.checkGlass(true, isDark: row.isDark)
            }
        }
        // Return to the same size before the first completion arrives.
        let delayed = ControlledTransitionAnimator()
        delayed.defersCompletion = true
        backdrop.updateFrame(rect(2400), animator: delayed)
        backdrop.frame = rect(850)
        backdrop.frame = rect(2400)
        let newest = panel.transitionView.mask
        delayed.pendingResize!(true)
        precondition(panel.transitionView.mask === newest)
        let cancelled = ControlledTransitionAnimator()
        cancelled.defersCompletion = true
        backdrop.updateFrame(rect(1170), animator: cancelled)
        let current = panel.transitionView.mask
        cancelled.pendingResize!(false)
        precondition(panel.transitionView.mask === current)
    }

    static func checkGlassSendAndReactions(_ row: ChatMessageItemView) {
        let backdrop = row.backdrop
        let window = UIWindow()
        window.addSubview(backdrop.view)
        defer { backdrop.view.removeFromSuperview() }
        let panel = backdrop.currentPanel()!
        var surface: UIView { panel.transitionView }
        let glass = backdrop.currentGlass() as! NagramiXGlassBubbleBackgroundNode
        let mask = backdrop.maskView!
        precondition(surface !== panel)
        let composer = UIView(frame: CGRect(x: 64, y: 400, width: 241, height: 36))
        for height: CGFloat in [34, 56, 240, 368, 368, 34, 34] {
            let target = CGRect(x: 12, y: 7, width: 320, height: height)
            backdrop.frame = target
            let original = surface.mask
            let count = panel.updates
            let animator = ControlledTransitionAnimator()
            backdrop.animateFrom(sourceView: composer, transition: CombinedTransition(animator: animator))
            precondition(backdrop.frame == target && backdrop.layer.fades == 0,
                         "Sending must not hide the glass or replace the final frame")
            precondition(backdrop.layer.presentationStart?.size == composer.bounds.size)
            precondition(glass.bounds == composer.bounds && surface.layer.presentationStart == nil)
            let moving = surface
            precondition(panel.updates <= count + 1 && surface.mask !== original)
            let link = SharedDisplayLinkDriver.shared.link!
            backdrop.layer.displayed = CALayer()
            for step in 0 ... 32 {
                let visible = composer.bounds.interpolate(with: backdrop.bounds, fraction: CGFloat(step) / 32)
                backdrop.layer.displayed?.bounds = visible
                link.update!(1 / 120)
                precondition(glass.bounds == visible && panel.frame.contains(NagramiXGlassBubbleBackgroundNode.materialFrame(in: visible)))
                precondition(surface === moving && surface.sizeAtMaskInstall == surface.bounds.size)
                precondition(surface.copiedFrame == mask.frame && surface.copiedImage === mask.image)
                precondition(surface.mask?.frame.offsetBy(dx: panel.frame.minX, dy: panel.frame.minY) == visible.insetBy(dx: -1, dy: -1))
                precondition(backdrop.view.subviews.count == 1)
            }
            backdrop.layer.displayed = nil
            animator.pendingSend!(true)
            precondition(link.update == nil && glass.resize == nil && surface.mask !== original && surface.bounds.size == panel.frame.size)
            precondition(surface !== moving && moving.mask == nil && panel.updates <= count + 2)
            backdrop.checkGlass(true, isDark: row.isDark)
        }
        let cancelled = ControlledTransitionAnimator()
        let unchanged = surface.mask
        backdrop.animateFrom(sourceView: composer, transition: CombinedTransition(animator: cancelled))
        cancelled.pendingSend!(false)
        precondition(surface.mask !== unchanged && glass.bounds == backdrop.bounds && glass.resize == nil)

        // Re-group while the message moves, then interrupt it with a new send.
        let delayed = ControlledTransitionAnimator()
        backdrop.animateFrom(sourceView: composer, transition: CombinedTransition(animator: delayed))
        let staleLink = SharedDisplayLinkDriver.shared.link!
        backdrop.render(type: row.outgoing ? .outgoing(.Both) : .incoming(.Both),
                        theme: ChatPresentationThemeData(isDark: row.isDark))
        let regrouped = surface.mask
        precondition(regrouped != nil && regrouped !== unchanged)
        let next = ControlledTransitionAnimator()
        backdrop.animateFrom(sourceView: composer, transition: CombinedTransition(animator: next))
        let latest = surface.mask
        delayed.pendingSend!(true)
        precondition(staleLink.update == nil && glass.resize != nil && surface.mask === latest)
        precondition(surface.copiedImage === mask.image && surface.copiedFrame == mask.frame)
        next.pendingSend!(true)
        precondition((surface.mask as? UIImageView)?.image === mask.image && glass.resize == nil)
        backdrop.checkGlass(true, isDark: row.isDark)
        row.render()
        // A cell can switch to glass while both live mask layers are still
        // presenting the old text-only size. Never give these to the effect.
        mask.layer.presentationStart = CGRect(x: -1, y: -1, width: 172, height: 36)
        mask.shapeLayer.presentationStart = mask.layer.presentationStart
        for height: CGFloat in [34, 64, 34, 64, 102, 34, 64] {
            let old = surface.mask
            let target = CGRect(x: 13, y: 7, width: 220, height: height)
            backdrop.updateFrame(target, animator: ControlledTransitionAnimator())
            precondition(surface.mask !== old && surface.bounds.height == height + 16,
                         "The old mask cannot be reused after resizing the reaction footer")
            let installed = surface.mask
            precondition(installed?.frame.height == height + 2)
            row.render()
            precondition(surface.mask === installed && backdrop.currentPanel() === panel)
            backdrop.checkGlass(true, isDark: row.isDark)
        }
        backdrop.setTearBands([CGRect(x: 0, y: 12, width: 200, height: 3)], animation: .None)
        precondition(surface.mask === mask)
        let torn = surface
        backdrop.frame.size.height += 30
        precondition(surface === torn && surface.mask === mask)
        backdrop.setTearBands([], animation: .None)
        backdrop.checkGlass(true, isDark: row.isDark)
    }

    static func checkFileUpload(_ row: ChatMessageItemView) {
        let backdrop = row.backdrop
        let panel = backdrop.currentPanel()!
        let composer = UIView(frame: CGRect(x: 0, y: 440, width: 220, height: 36))
        let file = CGRect(x: 145, y: 8, width: 236, height: 105)
        backdrop.frame = file
        // A media flight in the same window skips the text composer
        // animation. Its copied mask can be stale even with identical bounds.
        let extracted = panel.transitionView
        let original = extracted.mask
        backdrop.setMaskMode(true, returningToChat: false)
        precondition(extracted.mask !== original && panel.transitionView === extracted)
        backdrop.setMaskMode(true, returningToChat: true)
        precondition(extracted.mask == nil && panel.transitionView !== extracted)
        backdrop.checkGlass(true, isDark: row.isDark)

        // The text input path can also resize the bubble during upload.
        // Repeated progress layouts and keyboard moves must keep its mask.
        let send = ControlledTransitionAnimator()
        backdrop.animateFrom(sourceView: composer, transition: CombinedTransition(animator: send))
        let link = SharedDisplayLinkDriver.shared.link!
        let moving = panel.transitionView
        backdrop.layer.displayed = CALayer()
        for step in 0 ... 32 {
            let visible = composer.bounds.interpolate(with: backdrop.bounds, fraction: CGFloat(step) / 32)
            backdrop.layer.displayed?.bounds = visible
            link.update!(1 / 120)
            row.render()
            if step == 20 { backdrop.setMaskMode(true, returningToChat: true) }
            backdrop.frame = file.offsetBy(dx: 0, dy: step > 18 ? 291 : 0)
            precondition(panel.transitionView === moving && moving.sizeAtMaskInstall == moving.bounds.size)
            precondition(moving.copiedImage === backdrop.maskView?.image)
            precondition(moving.copiedFrame?.offsetBy(dx: panel.frame.minX, dy: panel.frame.minY) == visible.insetBy(dx: -1, dy: -1))
        }
        backdrop.layer.displayed = nil
        send.pendingSend!(true)
        let final = panel.transitionView
        precondition(final !== moving && moving.mask == nil && link.update == nil)
        for _ in 0 ..< 20 {
            row.render()
            backdrop.frame = file
            precondition(panel.transitionView === final && final.maskAssignments == 1)
            backdrop.checkGlass(true, isDark: row.isDark)
        }
    }

    static func checkTailRecovery(_ row: ChatMessageItemView) {
        let backdrop = row.backdrop
        let theme = ChatPresentationThemeData(isDark: row.isDark)
        let panel = backdrop.currentPanel()!
        let type: ChatMessageBackgroundType = row.outgoing ? .outgoing(.Bottom) : .incoming(.Bottom)
        let other: ChatMessageBackgroundType = row.outgoing ? .incoming(.Bottom) : .outgoing(.Bottom)
        backdrop.frame = CGRect(x: 0, y: 0, width: 180, height: 56)
        backdrop.render(type: type, theme: theme)
        let mask = backdrop.maskView!
        let original = mask.image!
        // A custom mask can clear the image without changing theme, type or size.
        mask.image = nil
        backdrop.render(type: type, theme: theme)
        precondition(mask.image === original && backdrop.currentPanel() === panel,
                     "Same-type reuse lost the Telegram tail mask and the entire glass background")
        let current = panel.transitionView
        if current !== panel {
            let window = UIWindow()
            window.addSubview(backdrop.view)
            let host = backdrop.currentGlass()!.view
            current.mask = nil
            host.layoutSubviews()
            precondition((current.mask as? UIImageView)?.image === original)
            let restored = current.mask
            for _ in 0 ..< 20 { host.layoutSubviews() }
            precondition(current.mask === restored, "An unchanged screen must not continuously copy the mask")
            mask.image = nil
            host.layoutSubviews()
            precondition(current.mask === restored, "Never install a blank template over a valid silhouette")
            backdrop.render(type: type, theme: theme)
            precondition(mask.image === original)
            (current.mask as? UIImageView)?.image = UIImage(name: "wrong direction")
            host.layoutSubviews()
            precondition((current.mask as? UIImageView)?.image === original)
            backdrop.view.removeFromSuperview()
        }
        backdrop.render(type: other, theme: theme)
        if current !== panel {
            precondition(panel.transitionView === current && (current.mask as? UIImageView)?.image !== original,
                         "A mirrored tail must replace only the mask")
        }
        backdrop.checkGlass(true, isDark: row.isDark)
        backdrop.maskView = nil
        backdrop.render(type: other, theme: theme)
        precondition(backdrop.maskView?.image != nil && backdrop.currentPanel() === panel)
        backdrop.checkGlass(true, isDark: row.isDark)
        // The same backed cell alternates between the end and middle of a group.
        let grouped: ChatMessageBackgroundType = row.outgoing ? .outgoing(.Both) : .incoming(.Both)
        for cycle in 0 ..< 100 {
            let rect = CGRect(x: 0, y: 0, width: cycle % 2 == 0 ? 180 : 240, height: cycle % 3 == 0 ? 156 : 56)
            backdrop.render(type: grouped, theme: theme)
            backdrop.updateFrame(rect, animator: ControlledTransitionAnimator())
            precondition(panel.frame.width == rect.width + 16)
            backdrop.render(type: type, theme: theme)
            precondition(panel.frame.width == rect.width + 16 && backdrop.maskView?.image === original)
            backdrop.checkGlass(true, isDark: row.isDark)
        }
        row.render()
    }

    static func checkFirstVisibleTail(_ row: ChatMessageItemView) {
        let backdrop = row.backdrop
        let theme = ChatPresentationThemeData(isDark: row.isDark)
        let grouped: ChatMessageBackgroundType = row.outgoing ? .outgoing(.Both) : .incoming(.Both)
        let withTail: ChatMessageBackgroundType = row.outgoing ? .outgoing(.Bottom) : .incoming(.Bottom)
        backdrop.render(type: grouped, theme: theme)
        backdrop.render(type: withTail, theme: theme)
        let surface = backdrop.currentPanel()!.transitionView
        let offscreen = surface.mask!
        let window = UIWindow()
        window.addSubview(backdrop.view)
        let firstVisible = surface.mask!
        precondition(firstVisible !== offscreen, "Rebind the current mask when UIKit attaches the effect")
        backdrop.checkGlass(true, isDark: row.isDark)
        backdrop.render(type: withTail, theme: theme)
        precondition(surface.mask === firstVisible, "A stable relayout must retain its visible mask")

        backdrop.render(type: withTail, theme: ChatPresentationThemeData(isDark: !row.isDark))
        precondition(surface.mask !== firstVisible, "A new effect needs its mask even when the image and frame match")
        backdrop.checkGlass(true, isDark: !row.isDark)
        backdrop.view.removeFromSuperview()
        row.render()
    }

    static func checkCircleReuse() {
        let row = ChatMessageItemView(ids: [33], isDark: true, allowsGlass: false)
        let backdrop = row.backdrop
        let circle = CircleMaskProbe()
        circle.bubbleBackgroundNode = row.background
        circle.bubbleBackdropNode = backdrop
        let first = backdrop.maskView!
        for _ in 0 ..< 3 { circle.updateBubbleMasks() }
        precondition(first.layer.sublayers.count == 1 && first.image == nil && backdrop.overrideMask)
        precondition(row.background.layer.mask === circle.maskLayer)
        let second = BubbleBackdropMaskView()
        backdrop.maskView = second
        circle.updateBubbleMasks()
        precondition(first.layer.sublayers.isEmpty && second.layer.sublayers.count == 1)
        backdrop.maskView = nil
        circle.updateBubbleMasks()
        precondition(second.layer.sublayers.isEmpty)
        backdrop.maskView = second
        circle.updateBubbleMasks()
        circle.releaseBubbleMasks()
        precondition(second.layer.sublayers.isEmpty && !backdrop.overrideMask && row.background.layer.mask == nil)
        row.background.updateNagramiXAppearance(isDark: true, bubbleCorners: .init(bubbleMode: true))
        backdrop.render(type: .incoming(.Both), theme: .init(isDark: true))
        precondition(second.image?.name == "chatMessageBackgroundIncomingMergedBothMaskImage")
        backdrop.checkGlass(true, isDark: true)
        let foreign = CALayer()
        row.background.layer.mask = foreign
        backdrop.overrideMask = true
        circle.updateBubbleMasks()
        circle.releaseBubbleMasks()
        precondition(row.background.layer.mask === foreign && backdrop.overrideMask && second.layer.sublayers.isEmpty)
    }

    static func checkMessageGroup(glass: Bool) {
        let theme = ChatPresentationThemeData(isDark: true)
        for outgoing in [false, true] {
            let rows = (0 ..< 3).map { ChatMessageItemView(ids: [80 + $0], isDark: true, outgoing: outgoing) }
            let direction = outgoing ? "Outgoing" : "Incoming"
            for row in rows {
                row.backdrop.frame = CGRect(x: 0, y: 0, width: 240, height: 214)
                let host = UIView()
                row.background.animateForeground(sourceView: UIView(), into: host)
                precondition(host.subviews.count == (glass ? 0 : 1), "No input snapshot above a glass message")
            }
            // Send three consecutive messages, preview the last, then delete one at a time.
            for count in [1, 2, 3, 2, 1] {
                var tails = 0
                for index in 0 ..< count {
                    let backdrop = rows[index].backdrop
                    let merge = ChatMessageBackgroundMergeType(top: index < count - 1, bottom: index > 0, side: false)
                    let type: ChatMessageBackgroundType = outgoing ? .outgoing(merge) : .incoming(merge)
                    backdrop.render(type: type, theme: theme)
                    let stock = backdrop.maskView!.image!
                    if index == count - 1 {
                        backdrop.render(type: outgoing ? .outgoing(.Extracted) : .incoming(.Extracted), theme: theme)
                        precondition(backdrop.maskView!.image!.name == "chatMessageBackground" + direction + "ExtractedMaskImage")
                        backdrop.render(type: type, theme: theme)
                        precondition(backdrop.maskView!.image === stock)
                    }
                    let neighbors: MessageBubbleImageNeighbors
                    switch stock.name {
                    case "chatMessageBackground" + direction + "MaskImage": neighbors = .none
                    case "chatMessageBackground" + direction + "MergedBottomMaskImage": neighbors = .bottom
                    case "chatMessageBackground" + direction + "MergedTopMaskImage": neighbors = .top(side: false)
                    case "chatMessageBackground" + direction + "MergedBothMaskImage": neighbors = .both
                    default: preconditionFailure("Unexpected group mask")
                    }
                    let args = messageBubbleArguments(maxCornerRadius: 14, minCornerRadius: 6, incoming: !outgoing, neighbors: neighbors)
                    precondition(args.drawTail == (index == count - 1))
                    if args.drawTail { tails += 1 }
                    backdrop.checkGlass(glass, isDark: true)
                    precondition(backdrop.view.subviews.count == 1)
                }
                precondition(tails == 1)
            }
        }
    }

    static func checkContourVariants() {
        let backdrop = ChatMessageBubbleBackdrop()
        let theme = ChatPresentationThemeData(isDark: true)
        let graphics = PrincipalThemeEssentialGraphics()
        let variants: [ChatMessageBackgroundMergeType] = [
            .None, .Top(side: false), .Top(side: true), .Bottom, .Both, .Side, .Extracted, .Bottom, .None
        ]
        for size in [CGSize(width: 106, height: 36), CGSize(width: 320, height: 245)] {
            backdrop.frame = CGRect(origin: .zero, size: size)
            for incoming in [true, false] {
                for merge in variants {
                    let type: ChatMessageBackgroundType = incoming ? .incoming(merge) : .outgoing(merge)
                    let stock = bubbleMaskForType(type, graphics: graphics)!
                    for style in [0, 1, 2, 1, 2, 0] {
                        backdrop.usesGlass = style == 2
                        backdrop.usesTranslucentFill = style == 1
                        backdrop.setType(type: type, theme: theme, essentialGraphics: graphics, maskMode: true,
                                         backgroundNode: backdrop.wallpaper)
                        precondition(backdrop.maskView?.image === stock)
                        backdrop.checkGlass(style == 2, isDark: true)
                        precondition(backdrop.view.subviews.count == 1)
                    }
                }
            }
        }
        backdrop.render(type: .none, theme: theme)
        precondition(backdrop.view.subviews.isEmpty)
    }

    static func checkMasks(_ row: ChatMessageItemView) {
        let variants: [(ChatMessageBackgroundMergeType, String)] = [
            (.None, ""), (.Top(side: false), "MergedTop"), (.Top(side: true), "MergedTopSide"),
            (.Bottom, "MergedBottom"), (.Both, "MergedBoth"), (.Side, "MergedSide"), (.Extracted, "Extracted"),
        ]
        let backdrop = row.backdrop
        let mask = backdrop.maskView
        let glass = backdrop.currentGlass()
        let panel = backdrop.currentPanel()
        let direction = row.outgoing ? "Outgoing" : "Incoming"
        let surface = panel?.transitionView
        for (merge, suffix) in variants {
            let type: ChatMessageBackgroundType = row.outgoing ? .outgoing(merge) : .incoming(merge)
            backdrop.render(type: type, theme: ChatPresentationThemeData(isDark: row.isDark))
            precondition(backdrop.maskView === mask && backdrop.currentGlass() === glass)
            precondition(mask?.image?.name == "chatMessageBackground" + direction + suffix + "MaskImage")
            backdrop.checkGlass(panel != nil, isDark: row.isDark)
            if let panel {
                precondition(panel.transitionView === surface)
                precondition(panel.frame == NagramiXGlassBubbleBackgroundNode.materialFrame(in: backdrop.bounds))
            }
        }
        row.render()
        if let panel {
            let updates = panel.updates
            let scrolledSurface = panel.transitionView
            let assignments = panel.transitionView.maskAssignments
            let originalFrame = backdrop.frame
            for index in 0 ..< 100 {
                backdrop.frame = originalFrame.offsetBy(dx: 0, dy: CGFloat(index) / 3)
                row.render()
            }
            backdrop.frame = originalFrame
            precondition(backdrop.currentPanel() === panel && panel.updates == updates)
            precondition(panel.transitionView === scrolledSurface && panel.transitionView.maskAssignments == assignments)
        }
    }

    static func checkLineDetection() {
        func jumpInRows(_ body: [Double], reference control: [Double]) -> Double {
            // LINE_MEASUREMENT
            return jump
        }
        for scale in [2, 3] {
            for height in [34, 56, 240] {
                let control = (0 ..< height * scale).map { 55.0 + Double($0) * 0.01 }
                var body = control
                precondition(jumpInRows(body, reference: control) == 0)
                // A thin extra highlight just above the timestamp is the regression.
                body[(height - 13) * scale] += 5.0
                precondition(jumpInRows(body, reference: control) > 3.0)
                precondition(jumpInRows(control, reference: body) > 3.0)
            }
        }
    }

    static func checkReusedRow(_ row: ChatMessageItemView) {
        let backdrop = row.backdrop
        let theme = ChatPresentationThemeData(isDark: row.isDark)
        let panel = backdrop.currentPanel()!
        let type: ChatMessageBackgroundType = row.outgoing ? .outgoing(.Both) : .incoming(.Both)
        for (radius, merge) in [(CGFloat(8), true), (CGFloat(16), false)] {
            var corners = PresentationChatBubbleCorners(bubbleMode: true)
            corners.mainRadius = radius
            corners.mergeBubbleCorners = merge
            row.background.updateNagramiXAppearance(isDark: row.isDark, bubbleCorners: corners)
            // The theme supplies new stock masks after a corner preference change.
            let previous = backdrop.maskView?.image
            let graphics = PrincipalThemeEssentialGraphics()
            backdrop.setType(type: type, theme: theme, essentialGraphics: graphics, maskMode: true,
                             backgroundNode: backdrop.wallpaper)
            let expected = bubbleMaskForType(type, graphics: graphics)!
            precondition(previous !== expected && backdrop.maskView?.image === expected)
            precondition(backdrop.currentPanel() === panel && panel.radii == .init(radius: 0))
            backdrop.checkGlass(true, isDark: row.isDark)
        }
        backdrop.render(type: type, theme: theme, maskMode: false)
        precondition(backdrop.currentPanel() == nil && panel.transitionView.mask == nil)
        precondition(backdrop.view.mask == nil && backdrop.maskView == nil)
        backdrop.render(type: .none, theme: theme)
        precondition(backdrop.currentPanel() == nil && backdrop.backgroundContent == nil)
        row.render()
        backdrop.checkGlass(true, isDark: row.isDark)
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
            checkLineDetection()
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
            checkTranscriptMotion(chat, opacity: 0.44, translucent: true)
            rows.forEach(checkMasks)
            checkMessageGroup(glass: false)
            checkVoiceSequence(glass: false)
            rows.forEach(checkReactionResize)
            rows.forEach { checkOversizedSend($0, nativeGlass: false) }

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
            checkMessageGroup(glass: true)
            checkVoiceSequence(glass: true)
            checkContourVariants()
            checkCircleReuse()
            rows.forEach(checkTailRecovery)
            rows.forEach(checkFirstVisibleTail)
            rows.forEach(checkLiveTranscription)
            checkTranscriptMotion(chat, opacity: 0, glass: true)
            rows.forEach(checkTranscriptFrames)
            rows.forEach(checkLongGlassResize)
            rows.forEach(checkReactionResize)
            rows.forEach(checkGlassSendAndReactions)
            checkFileUpload(outgoing)
            rows.forEach { checkOversizedSend($0, nativeGlass: true) }
            for row in rows {
                let backdrop = row.backdrop
                let glass = backdrop.currentGlass()!
                let panel = backdrop.currentPanel()!
                let mask = backdrop.maskView
                for size in [CGSize(width: 142, height: 32), CGSize(width: 186, height: 48),
                             CGSize(width: 340, height: 212), CGSize(width: 286, height: 120)] {
                    backdrop.frame = CGRect(origin: CGPoint(x: 18, y: 7), size: size)
                    precondition(glass.frame == CGRect(origin: .zero, size: size))
                    precondition(backdrop.maskView === mask && backdrop.currentPanel() === panel)
                    backdrop.checkGlass(true, isDark: row.isDark)
                }
            }

            let chatGlass = chat.backdrop.currentGlass()!
            let panel = chat.backdrop.currentPanel()!
            let nativeMask = chat.backdrop.maskView!.image
            chat.backdrop.render(type: .incoming(.None), theme: ChatPresentationThemeData(isDark: false))
            precondition(panel.dark == false && chat.backdrop.maskView!.image === nativeMask)
            chat.backdrop.render(type: .incoming(.Bottom), theme: ChatPresentationThemeData(isDark: false))
            chat.backdrop.checkGlass(true, isDark: false)
            precondition(chat.backdrop.currentGlass() === chatGlass && chat.backdrop.currentPanel() === panel)
            chat.backdrop.wallpaper.nagramiXHasVideoWallpaper = true
            chat.render()
            chat.checkOpacity(0.0, glass: true)
            precondition(chat.backdrop.currentGlass() === chatGlass && chatGlass.view.subviews.count == 1)
            chat.backdrop.wallpaper.nagramiXHasVideoWallpaper = false
            chat.backdrop.wallpaper.available = false
            chat.backdrop.render(type: .incoming(.None), theme: ChatPresentationThemeData(isDark: true, hasWallpaper: false))
            chat.checkOpacity(0.0, glass: true)
            chat.backdrop.wallpaper.available = true
            chat.render()
            ChatMessageItemView(ids: [8], isDark: true).checkOpacity(0.0, glass: true)

            GlassBackgroundView.useCustomGlassImpl = true
            checkMessageGroup(glass: true)
            let fallback = ChatMessageItemView(ids: [9], isDark: false, outgoing: true)
            fallback.backdrop.frame = CGRect(x: 0, y: 0, width: 128, height: 33)
            checkMasks(fallback)
            checkTailRecovery(fallback)
            checkReactionResize(fallback)
            checkTranscriptFrames(fallback)
            checkReusedRow(fallback)
            checkOversizedSend(fallback, nativeGlass: false)
            GlassBackgroundView.useCustomGlassImpl = false
            checkReusedRow(widePost)

            NagramiXTabSettings.update { $0.glassMessages = false }
            checkPreferences(translucent: false, glass: false)
            chat.checkOpacity(1.0)
            widePost.checkOpacity(1.0)
            checkTranscriptMotion(chat, opacity: 1)
            checkMessageGroup(glass: false)
            precondition(panel.transitionView.mask == nil)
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
