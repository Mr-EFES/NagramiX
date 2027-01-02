import Foundation

// Host substitutes only the media player, node tree and Core Animation.
private final class CGImage {
    let width: Int
    var height: Int { width }
    init(_ width: Int) { self.width = width }
}
private struct UIImage { let cgImage: CGImage? }
private class CALayer {
    var isHidden = false
    var opacity: Float = 1
    var sublayers: [CALayer]?
    var frame = CGRect.zero
    var contents: CGImage?
    enum Gravity { case resizeAspectFill }
    var contentsGravity: Gravity?
    var masksToBounds = false
    var cornerRadius: CGFloat = 0
}
private final class AVSampleBufferDisplayLayer: CALayer {
    var preventsCapture = false
    var displayed: CGImage?
}
private class ASDisplayNode {
    let layer = CALayer()
    var isHidden = false
    var alpha: CGFloat = 1
    var subnodes: [ASDisplayNode]?
}
private final class TransformImageNode: ASDisplayNode {
    var captureProtected = false
    var image: UIImage?
}
private enum ShotHierarchy {
    private static func displayedImage(_ video: AVSampleBufferDisplayLayer, in root: CALayer) -> CGImage? {
        precondition(!video.preventsCapture)
        return video.displayed
    }
    // INSERT_STILL
}

private enum EngineMessage { typealias Id = Int }
private struct Item {
    var message: Self { self }
    let id: Int
}
private class ChatMessageItemView { var item: Item? }
private final class ChatMessageInteractiveInstantVideoNode: ASDisplayNode {}
private final class ChatMessageInstantVideoBubbleContentNode {
    var item: Item?
    let interactiveVideoNode = ChatMessageInteractiveInstantVideoNode()
}
private final class ChatMessageBubbleItemNode: ChatMessageItemView { var contentNodes = [Any]() }
private final class ChatMessageInstantVideoItemNode: ChatMessageItemView {
    let interactiveVideoNode = ChatMessageInteractiveInstantVideoNode()
}

@main private struct RoundTests {
    // INSERT_LOOKUP

    static func main() {
        let a = ChatMessageInstantVideoBubbleContentNode(), b = ChatMessageInstantVideoBubbleContentNode()
        a.item = Item(id: 5)
        b.item = Item(id: 8)
        let album = ChatMessageBubbleItemNode()
        album.contentNodes = [a, b]
        precondition(roundVideo(in: album, id: 8) === b.interactiveVideoNode)
        precondition(roundVideo(in: album, id: 9) == nil)
        let row = ChatMessageInstantVideoItemNode()
        row.item = a.item
        precondition(roundVideo(in: row, id: 5) === row.interactiveVideoNode)
        precondition(roundVideo(in: row, id: 8) == nil)

        let root = CALayer(), player = ASDisplayNode()
        let box = CGRect(x: 8, y: 7, width: 220, height: 220)
        func capture() -> CALayer? { ShotHierarchy.roundStill(player, box: box, in: root) }
        precondition(capture() == nil, "wallpaper must not count as a frame")
        let poster = TransformImageNode()
        player.subnodes = [poster]
        poster.image = UIImage(cgImage: CGImage(12))
        precondition(capture() == nil)
        let cover = CGImage(160)
        poster.image = UIImage(cgImage: cover)
        let still = capture()
        precondition(still?.contents === cover && still?.frame == box && still?.masksToBounds == true)
        precondition(still?.cornerRadius == 110 && still?.contentsGravity == .resizeAspectFill)
        let video = AVSampleBufferDisplayLayer()
        player.layer.sublayers = [video]
        precondition(capture()?.contents === cover)
        video.displayed = CGImage(720)
        precondition(capture()?.contents === video.displayed)
        video.preventsCapture = true
        precondition(capture() == nil)
        video.preventsCapture = false
        video.isHidden = true
        precondition(capture()?.contents === cover)
        poster.captureProtected = true
        precondition(capture() == nil)
        poster.captureProtected = false
        poster.alpha = 0
        precondition(capture() == nil)
        print("Round messages, album identity, missing frames, live frame, poster, clipping and capture protection passed")
    }
}
