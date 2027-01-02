// Host boundaries only. The production traversal decides which visible layers must be ready.
private class CALayer {
    var isHidden = false
    var opacity: Float = 1
    var contents: Any?
    var delegate: AnyObject?
    var sublayers: [CALayer]?
}
private final class InlineStickerItemLayer: CALayer {
    var nagramiXReadyForScreenshot = false
}
private final class AnimatedAvatarSetView {
    var nagramiXReadyForScreenshot = false
}
private class View {
    var bounds = CGRect(x: 0, y: 0, width: 20, height: 20)
    let layer = CALayer()
    var window: Bool? = true
    var isHidden = false
    func convert(_ bounds: CGRect, to: View) -> CGRect { bounds }
}
private final class ReactionIconView: View {
    var iconFrame: CGRect?
    var superview: View?
}
private final class ReactionButtonAsyncNode {
    var iconView: ReactionIconView?
}
private enum EngineMessage { typealias Index = Int }
private struct UIImage {
    let size: CGSize
    let scale: CGFloat
}

private struct Pixels {
    let area: CGRect
    var width: Int { Int(area.width) }
    func cropping(to frame: CGRect) -> Pixels? {
        guard area.contains(frame) && !frame.isEmpty else { return nil }
        return Pixels(area: frame)
    }
}
private extension UIImage {
    enum Orientation { case up }
    init(cgImage: Pixels, scale: CGFloat, orientation: Orientation) {
        self.init(size: CGSize(width: cgImage.area.width / scale, height: cgImage.area.height / scale), scale: scale)
    }
    var cgImage: Pixels? {
        Pixels(area: CGRect(x: 0, y: 0, width: size.width * scale, height: size.height * scale))
    }
}
private struct EngineRawMessage {
    let index: Int
    var allowed = true
    var media: [Int] = []
    let stableVersion: UInt32 = 1
}
private enum NagramiXLongShotBridge {
    static func allowed(_ message: EngineRawMessage) -> Bool { message.allowed }
}
private final class ChatMessageItemView {
    struct Item { let content: [(EngineRawMessage, Int)] }
    let view = View()
    var item: Item?
    init(_ message: EngineRawMessage, y: CGFloat, height: CGFloat) {
        view.bounds = CGRect(x: 0, y: y, width: 390, height: height)
        item = Item(content: [(message, 0)])
    }
}
private final class ChatControllerImpl {
    var nagramiXAllowsLongShot = true
    let viewIfLoaded: View? = View()
    var chatDisplayNode: ChatControllerImpl { self }
    var historyNode: ChatControllerImpl { self }
    let navigateButtons = View()
    var rows: [ChatMessageItemView] = []
    func forEachVisibleMessageItemNode(_ body: (ChatMessageItemView) -> Void) { rows.forEach(body) }
}
private enum ShotHierarchy {
    static var captures = 0
    static func image(_ view: View, scale: CGFloat, afterLayout: Bool, roundVideos: [ObjectIdentifier: CALayer]) -> UIImage? {
        precondition(afterLayout)
        captures += 1
        return UIImage(size: view.bounds.size, scale: scale)
    }
}

// INSERT_READY

private enum Capture {
    static func canCaptureMedia(_ row: ChatMessageItemView, messages: [EngineRawMessage],
                                in view: View, viewport: CGRect, roundVideos: inout [ObjectIdentifier: CALayer]) -> Bool { true }
    // INSERT_CAPTURE
    static func check(_ scale: CGFloat) {
        let chat = ChatControllerImpl()
        chat.viewIfLoaded?.bounds = CGRect(x: 0, y: 0, width: 390, height: 844)
        let viewport = CGRect(x: 0, y: 115, width: 390, height: 650)
        let first = ChatMessageItemView(EngineRawMessage(index: 4), y: 90, height: 210)
        let middle = ChatMessageItemView(EngineRawMessage(index: 5), y: 300, height: 300)
        let video = ChatMessageItemView(EngineRawMessage(index: 6, media: [1]), y: 600, height: 400)
        chat.rows = [video, middle, first]
        var preview: UIImage?
        func capture(_ index: Int, screenOnly: Bool = false) -> [Int: ShotLiveRow] {
            preview = nil
            let rows = captureVisibleRows(in: chat, start: index, viewport: viewport, scale: scale,
                                          screenPreview: &preview, screenOnly: screenOnly)
            precondition(!chat.navigateButtons.isHidden)
            return rows
        }
        let count = ShotHierarchy.captures
        let menu = capture(5)
        precondition(ShotHierarchy.captures == count + 1)
        precondition(preview?.size == chat.viewIfLoaded?.bounds.size && preview?.scale == scale)
        precondition(menu.count == 1 && menu[5]?.image.size.height == 300)
        precondition(menu[6] == nil, "partial video must be reconstructed as one row")
        precondition(capture(4).isEmpty && preview?.size.height == 844, "rebuild the clipped start, preserve Screen")
        first.view.layer.sublayers = [InlineStickerItemLayer()]
        precondition(capture(5).count == 1 && preview == nil, "earlier placeholder only blocks Screen")
        first.view.layer.sublayers = nil
        video.view.layer.sublayers = [InlineStickerItemLayer()]
        precondition(capture(5).count == 1 && preview == nil, "unresolved emoji needs the renderer")
        video.view.layer.sublayers = nil
        precondition(capture(5, screenOnly: true).isEmpty && preview?.size.height == 844)
        let prior = ShotHierarchy.captures
        chat.rows.append(ChatMessageItemView(EngineRawMessage(index: 3, allowed: false), y: 15, height: 70))
        precondition(capture(5, screenOnly: true).isEmpty && preview == nil)
        precondition(capture(5).isEmpty && preview == nil)
        precondition(ShotHierarchy.captures == prior, "protected row behind translucent header")
    }
}

@main
private enum LongScreenshotReadyTests {
    static func main() {
        let row = CALayer(), footer = CALayer(), emoji = InlineStickerItemLayer()
        let icon = ReactionIconView(), button = ReactionButtonAsyncNode(), container = View()
        let avatars = AnimatedAvatarSetView(), people = CALayer(), reaction = CALayer()
        row.sublayers = [footer]
        footer.sublayers = [emoji, icon.layer, reaction, people]
        icon.layer.delegate = icon
        icon.superview = container
        button.iconView = icon
        reaction.delegate = button
        people.delegate = avatars
        func ready() -> Bool { ShotContentReadiness.ready(row) }

        footer.isHidden = true
        precondition(ready(), "collapsed reactions should not block the row")
        footer.isHidden = false
        precondition(!ready())
        emoji.nagramiXReadyForScreenshot = true
        precondition(!ready())
        icon.iconFrame = icon.bounds
        precondition(!ready())
        container.layer.contents = 1
        precondition(!ready(), "avatar is still loading")
        avatars.nagramiXReadyForScreenshot = true
        precondition(ready())
        emoji.nagramiXReadyForScreenshot = false
        precondition(!ready(), "an inline placeholder is not a displayed frame")
        emoji.opacity = 0
        precondition(ready())
        icon.iconFrame = nil
        precondition(!ready(), "visible reaction lacks an icon")
        icon.bounds = .zero
        precondition(ready())
        container.layer.contents = nil
        precondition(!ready(), "the reaction counter has no backing image yet")
        container.bounds = .zero
        precondition(ready())

        for scale: CGFloat in [2, 3] {
            Capture.check(scale)
            let pixel = 1 / scale
            let seam = ShotContinuation(height: 510, origin: -72 + 0.4 * pixel)
            let image = UIImage(size: CGSize(width: 390, height: 311), scale: scale)
            let live = ShotLiveRow(indices: [7, 8], versions: [3, 5], continuation: seam, image: image)
            precondition(live.matches(indices: [7, 8], versions: [3, 5], width: 390, scale: scale))
            precondition(!live.matches(indices: [8, 7], versions: [3, 5], width: 390, scale: scale))
            precondition(!live.matches(indices: [7, 8], versions: [3, 6], width: 390, scale: scale))
            precondition(!live.matches(indices: [7, 8], versions: [3, 5], width: 430, scale: scale))
            precondition(!live.matches(indices: [7, 8], versions: [3, 5], width: 390, scale: 1))
            precondition(seam.joinedHeight(body: 510, captured: 311, scale: scale) == 438)
            precondition(seam.joinedHeight(body: 510 + pixel, captured: 311, scale: scale) == nil)
            precondition(seam.joinedHeight(body: 510, captured: 438 - pixel, scale: scale) == 438)
            precondition(seam.joinedHeight(body: 510, captured: 438 - 0.4 * pixel, scale: scale) == nil)
            let next = ShotContinuation(height: 510, origin: 311)
            precondition(next.joinedHeight(body: 510, captured: 311, scale: scale) == nil)
            precondition(next.joinedHeight(body: 510, captured: 311 + pixel, scale: scale) == 821)
        }
        print("Long screenshot readiness, album identity and 2x/3x pixel seams passed")
    }
}
