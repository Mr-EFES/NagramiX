// Appended to the real background fixture by validate_message_translucency.py.
// Only the view hierarchy and the clock are simulated. The transition methods,
// including both round-video directions, come from the applied Telegram tree.
extension CGRect {
    var center: CGPoint { CGPoint(x: self.midX, y: self.midY) }
}

extension CGPoint {
    func offsetBy(dx: CGFloat, dy: CGFloat) -> CGPoint { CGPoint(x: x + dx, y: y + dy) }
}

extension UIView {
    var center: CGPoint { self.frame.center }
    func convert(_ rect: CGRect, to: UIView?) -> CGRect {
        rect.offsetBy(dx: self.frame.minX - (to?.frame.minX ?? 0), dy: self.frame.minY - (to?.frame.minY ?? 0))
    }
}

extension ControlledTransition {
    final class LegacyAnimator: ControlledTransitionAnimator {
        override var duration: Double { 0.18 }
        var transition: LegacyAnimator { self }
        func updateAlpha(layer: CALayer, alpha: CGFloat, beginWithCurrentState: Bool, completion: ((Bool) -> Void)? = nil) {
            precondition(beginWithCurrentState)
            self.updateAlpha(layer: layer, alpha: alpha, completion: completion)
        }
    }
}

final class VoiceProbe: ASDisplayNode {
    let dateAndStatusNode = ASDisplayNode()
    let fetchingTextNode = ASDisplayNode()
    let waveformView = UIView()
    let statusNode = ASDisplayNode()
    let audioTranscriptionButton = UIView()
    let textNode = ASDisplayNode()
    let textClippingNode = ASDisplayNode()
    var isWaitingForCollapse = false
    var value: String?
    // VOICE_MOTION
    func reuse() { self.resetTranscript() }
    func show(_ value: String?, _ frame: CGRect?, _ animator: ControlledTransitionAnimator) {
        self.updateTranscript(frame: frame, animator: animator) { self.value = value }
    }
}

final class PlayerProbe: ASDisplayNode {
    var canAttachContent = false
    var videoNode: ASDisplayNode? = ASDisplayNode()
    let infoBackgroundNode = ASDisplayNode()
    let playbackStatusNode: ASDisplayNode? = ASDisplayNode()
    let audioTranscriptionButton: UIView? = UIView()
    let dateAndStatusNode = ASDisplayNode()
    let durationNode: ASDisplayNode? = ASDisplayNode()
    let durationBackgroundNode: ASDisplayNode? = ASDisplayNode()
    var imageScale: CGFloat = 0.9
    // VIDEO_MOTION
}

typealias ChatMessageInteractiveInstantVideoNode = PlayerProbe
typealias ChatMessageInteractiveFileNode = VoiceProbe
// VIDEO_BRIDGE

extension ListViewItemUpdateAnimation {
    var animator: ControlledTransitionAnimator { ControlledTransitionAnimator() }
}

private final class CircleProbe: ASDisplayNode {
    struct Item {
        struct Message { let id: Int }
        let message: Message
    }
    var item: Item?
    var isExpanded = false
    let interactiveVideoNode = PlayerProbe()
    let interactiveFileNode = VoiceProbe()
    func layout(id: Int, expanded isExpanded: Bool, _ animator: ControlledTransitionAnimator) -> () -> Void {
        let item = Item(message: Item.Message(id: id))
        let animation = ContainedViewLayoutTransition(animator: animator)
        return {
            let strongSelf = self
            // VIDEO_STATE
            // VIDEO_CHANGE
        }
    }
}

private final class ClipProbe {
    let clippingNode = ASDisplayNode()
    private var clippingRevision: UInt64 = 0
    func resize(_ backgroundFrame: CGRect, animator: ControlledTransitionAnimator) {
        let strongSelf = self
        let animation = ContainedViewLayoutTransition(animator: animator)
        let shouldClipOnTransitions = true
        animator.updatePosition(layer: clippingNode.layer, position: backgroundFrame.center, completion: nil)
        // CLIP_MOTION
    }
}

func checkTranscriptMotion(_ row: ChatMessageItemView, opacity: CGFloat, translucent: Bool = false, glass: Bool = false) {
    for legacy in [true, false] {
        func clock() -> ControlledTransitionAnimator {
            let animator: ControlledTransitionAnimator = legacy ? ControlledTransition.LegacyAnimator() : ControlledTransition.NativeAnimator()
            animator.defersCompletion = true
            return animator
        }
        let immediate = ControlledTransitionAnimator()
        let voice = VoiceProbe()
        let clip = voice.textClippingNode
        clip.addSubnode(voice.textNode)
        let small = CGRect(x: 0, y: 0, width: 220, height: 84)
        let large = CGRect(x: 0, y: 0, width: 300, height: 278)
        let partial = CGRect(x: 10, y: 60, width: 200, height: 24)
        let full = CGRect(x: 10, y: 60, width: 280, height: 184)
        let backdrop = row.backdrop
        backdrop.frame = small
        let content = backdrop.backgroundContent
        func resize(_ frame: CGRect) {
            let animator = clock()
            backdrop.updateFrame(frame, animator: animator) {}
            if let native = animator as? ControlledTransition.NativeAnimator {
                native.sample(0.5)
                native.finishAnimation()
            }
            animator.pendingResize?(true)
            row.render()
            precondition(backdrop.frame == frame && backdrop.backgroundContent === content)
            precondition(backdrop.view.subviews.count == 1)
            row.checkOpacity(opacity, translucent: translucent, glass: glass)
        }

        let open = clock()
        voice.show(nil, nil, open)
        precondition(clip.supernode == nil && open.writes.isEmpty)
        voice.show("partial", partial, open)
        resize(large)
        voice.show("final", partial, open)
        precondition(voice.value == "final" && clip.bounds.height == partial.height + 8)
        precondition(open.writes[ObjectIdentifier(clip.layer)] == 1 && open.fades.count == 1)
        voice.show("longer", full, open)
        precondition(clip.bounds.height == full.height + 8 && voice.textNode.frame.size == full.size)
        let close = clock()
        voice.show(nil, nil, close)
        voice.show(nil, nil, close)
        precondition(close.writes[ObjectIdentifier(clip.layer)] == 1 && close.fades.count == 1)
        precondition(clip.supernode === voice && voice.value == "longer")
        resize(small)
        voice.show("again", partial, clock())
        close.pendingResize!(!legacy)
        precondition(voice.value == "again" && clip.layer.opacity == 1)
        precondition(voice.view.subviews.count == 1 && clip.view.subviews.count == 1)
        voice.show(nil, nil, immediate)
        precondition(clip.supernode == nil && voice.value == nil)
        voice.show("cached", full, immediate)
        let stale = clock()
        voice.show(nil, nil, stale)
        voice.reuse()
        voice.show("new message", partial, immediate)
        stale.pendingResize!(true)
        precondition(voice.value == "new message" && clip.supernode === voice)
        let end = clock()
        voice.show(nil, nil, end)
        end.pendingResize!(true)
        precondition(voice.view.subviews.isEmpty && voice.value == nil)

        let bubble = ClipProbe()
        let first = clock(), second = clock()
        bubble.resize(large, animator: first)
        bubble.resize(small, animator: second)
        bubble.resize(small, animator: clock())
        first.pendingResize!(false)
        precondition(bubble.clippingNode.clipsToBounds)
        second.pendingResize!(true)
        precondition(!bubble.clippingNode.clipsToBounds)

        // Both layouts are prepared before either is committed to the row.
        let circle = CircleProbe()
        circle.addSubnode(circle.interactiveVideoNode)
        let firstTap = clock(), duplicate = clock()
        let show = circle.layout(id: 1, expanded: true, firstTap)
        let refresh = circle.layout(id: 1, expanded: true, duplicate)
        let hide = circle.layout(id: 1, expanded: false, clock())
        show()
        refresh()
        precondition(firstTap.fades.count == 2 && duplicate.fades.isEmpty)
        hide()
        precondition(circle.interactiveVideoNode.layer.opacity == 1)
        circle.layout(id: 2, expanded: false, clock())()
        firstTap.pendingResize!(false)
        precondition(circle.view.subviews.count == 1 && !circle.interactiveVideoNode.isHidden)

        let host = ASDisplayNode(), player = PlayerProbe(), status = voice.statusNode
        host.addSubnode(player)
        let video = player.videoNode!
        video.frame = CGRect(x: 0, y: 0, width: 192, height: 192)
        status.frame = CGRect(x: 10, y: 10, width: 40, height: 40)
        let file = PlayerProbe.AnimateFileNodeDescription(voice)
        let expand = clock()
        player.animateTo(file, animator: expand)
        resize(large)
        precondition(expand.fades == [ObjectIdentifier(voice.layer), ObjectIdentifier(player.layer)])
        precondition(host.view.subviews.count == 2 && !player.isHidden)
        let visible = CALayer()
        visible.frame = CGRect(x: 20, y: 10, width: 70, height: 70)
        visible.transform.m11 = 0.6
        video.layer.displayed = visible
        let reverse = clock()
        player.animateFrom(file, animator: reverse)
        precondition(reverse.moves[ObjectIdentifier(video.layer)] == visible.position)
        precondition(reverse.scales[ObjectIdentifier(video.layer)] == 0.6)
        expand.pendingResize!(false)
        precondition(!player.isHidden && !player.canAttachContent)
        let reopen = clock()
        player.animateTo(file, animator: reopen)
        reopen.pendingResize!(true)
        reverse.pendingResize!(true)
        precondition(player.isHidden && player.canAttachContent && voice.supernode === host)
        precondition(host.view.subviews.count == 2 && voice.layer.opacity == 1)
        player.animateFrom(file, animator: immediate)
        precondition(!player.isHidden && !player.canAttachContent && voice.supernode == nil)
        status.frame = .zero
        player.animateTo(file, animator: immediate)
        player.videoNode = nil
        let last = clock()
        player.animateFrom(file, animator: last)
        last.pendingResize!(true)
        precondition(host.view.subviews.count == 1 && player.layer.opacity == 1 && !player.isHidden)
        resize(small)
    }
}
