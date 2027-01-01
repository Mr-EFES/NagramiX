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

// INSERT_READY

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
