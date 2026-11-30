import Foundation
import UIKit
import AsyncDisplayKit
import SwiftSignalKit
import TelegramCore
import Display
import Postbox
import TelegramPresentationData
import UniversalMediaPlayer
import AccountContext
import RadialStatusNode
import TelegramUniversalVideoContent
import PresentationDataUtils
import OverlayStatusController
import StickerPackPreviewUI
import AppBundle
import AnimationUI
import ContextUI
import SaveToCameraRoll
import UndoUI
import TelegramUIPreferences
import OpenInExternalAppUI
import AVKit
import AVFoundation
import TelegramAudio
import NagramiXCore
import TextFormat
import SliderContextItem
import Pasteboard
import AdUI
import AdsInfoScreen
import AdsReportScreen
import SaveProgressScreen
import SectionTitleContextItem
import RasterizedCompositionComponent
import BadgeComponent
import ComponentFlow
import ComponentDisplayAdapters
import ToastComponent
import MultilineTextComponent
import BundleIconComponent
import VideoPlaybackControlsComponent
import PhotoResources
import GlassBackgroundComponent

// Embedded content uses its own public WebKit/AVPlayer system PiP source.
// Native/HLS sample-buffer playback and its visual handoff remain unchanged.
private func nagramiXUsesEmbeddedPictureInPicture(_ item: UniversalVideoGalleryItem?) -> Bool {
    guard let content = item?.content else { return false }
    return content is WebEmbedVideoContent || content is SystemVideoContent || content is PlatformVideoContent
}

private func nagramiXCanOfferPictureInPicture(_ item: UniversalVideoGalleryItem?) -> Bool {
    guard NagramiXTabSettings.videoPictureInPictureEnabled, AVPictureInPictureController.isPictureInPictureSupported(),
          let item, !item.isSecret else { return false }
    if case let .message(message, _) = item.contentInfo, message.paidContent != nil || message.adAttribute != nil {
        return false
    }
    return item.content is NativeVideoContent || item.content is HLSVideoContent || nagramiXUsesEmbeddedPictureInPicture(item)
}

private extension ViewController {
    var nagramiXPiPGalleryNode: GalleryControllerNode? {
        guard self.isViewLoaded else { return nil }
        return self.displayNode as? GalleryControllerNode
    }
}

public enum UniversalVideoGalleryItemContentInfo {
    case message(Message, GalleryMediaSubject?)
    case webPage(TelegramMediaWebpage, Media, ((@escaping () -> GalleryTransitionArguments?, NavigationController?, (ViewController, Any?) -> Void) -> Void)?)
}

public class UniversalVideoGalleryItem: GalleryItem {
    public var id: AnyHashable {
        return self.content.id
    }
    
    let context: AccountContext
    let presentationData: PresentationData
    let content: UniversalVideoContent
    let originData: GalleryItemOriginData?
    let indexData: GalleryItemIndexData?
    let contentInfo: UniversalVideoGalleryItemContentInfo?
    let caption: NSAttributedString
    let description: NSAttributedString?
    let credit: NSAttributedString?
    let displayInfoOnTop: Bool
    let hideControls: Bool
    let fromPlayingVideo: Bool
    let isSecret: Bool
    let landscape: Bool
    let timecode: Double?
    let peerIsCopyProtected: Bool
    let playbackRate: () -> Double?
    let configuration: GalleryConfiguration?
    let playbackCompleted: () -> Void
    let performAction: (GalleryControllerInteractionTapAction) -> Void
    let openActionOptions: (GalleryControllerInteractionTapAction, Message) -> Void
    let storeMediaPlaybackState: (MessageId, Double?, Double) -> Void
    let present: (ViewController, Any?) -> Void

    public init(context: AccountContext, presentationData: PresentationData, content: UniversalVideoContent, originData: GalleryItemOriginData?, indexData: GalleryItemIndexData?, contentInfo: UniversalVideoGalleryItemContentInfo?, caption: NSAttributedString, description: NSAttributedString? = nil, credit: NSAttributedString? = nil, displayInfoOnTop: Bool = false, hideControls: Bool = false, fromPlayingVideo: Bool = false, isSecret: Bool = false, landscape: Bool = false, timecode: Double? = nil, peerIsCopyProtected: Bool = false, playbackRate: @escaping () -> Double?, configuration: GalleryConfiguration? = nil, playbackCompleted: @escaping () -> Void = {}, performAction: @escaping (GalleryControllerInteractionTapAction) -> Void, openActionOptions: @escaping (GalleryControllerInteractionTapAction, Message) -> Void, storeMediaPlaybackState: @escaping (MessageId, Double?, Double) -> Void, present: @escaping (ViewController, Any?) -> Void) {
        self.context = context
        self.presentationData = presentationData
        self.content = content
        self.originData = originData
        self.indexData = indexData
        self.contentInfo = contentInfo
        self.caption = caption
        self.description = description
        self.credit = credit
        self.displayInfoOnTop = displayInfoOnTop
        self.hideControls = hideControls
        self.fromPlayingVideo = fromPlayingVideo
        self.isSecret = isSecret
        self.landscape = landscape
        self.timecode = timecode
        self.peerIsCopyProtected = peerIsCopyProtected
        self.playbackRate = playbackRate
        self.configuration = configuration
        self.playbackCompleted = playbackCompleted
        self.performAction = performAction
        self.openActionOptions = openActionOptions
        self.storeMediaPlaybackState = storeMediaPlaybackState
        self.present = present
    }
    
    public func node(synchronous: Bool) -> GalleryItemNode {
        let node = UniversalVideoGalleryItemNode(context: self.context, presentationData: self.presentationData, performAction: self.performAction, openActionOptions: self.openActionOptions, present: self.present)
        
        node.setupItem(self)
        
        return node
    }
    
    public func updateNode(node: GalleryItemNode, synchronous: Bool) {
        if let node = node as? UniversalVideoGalleryItemNode {
            node.setupItem(self)
        }
    }
    
    public func thumbnailItem() -> (Int64, GalleryThumbnailItem)? {
        guard let contentInfo = self.contentInfo else {
            return nil
        }
        if case let .message(message, mediaSubject) = contentInfo {
            if let paidContent = message.paidContent {
                var mediaReference: AnyMediaReference?
                var mediaIndex: Int = 0
                if case let .paidMediaIndex(index) = mediaSubject {
                    mediaIndex = index
                }
                if case let .full(fullMedia) = paidContent.extendedMedia[Int(mediaIndex)], let m = fullMedia as? TelegramMediaFile {
                    mediaReference = .message(message: MessageReference(message), media: m)
                }
                if let mediaReference = mediaReference {
                    if let item = ChatMediaGalleryThumbnailItem(account: self.context.account, userLocation: .peer(message.id.peerId), mediaReference: mediaReference) {
                        return (0, item)
                    }
                }
            } else if let poll = message.media.first(where: { $0 is TelegramMediaPoll }) as? TelegramMediaPoll, case let .pollOption(opaqueIdentifier) = mediaSubject {
                var mediaReference: AnyMediaReference?
                if let optionMedia = poll.options.first(where: { $0.opaqueIdentifier == opaqueIdentifier })?.media as? TelegramMediaFile {
                    mediaReference = .message(message: MessageReference(message), media: optionMedia)
                }
                if let mediaReference {
                    if let item = ChatMediaGalleryThumbnailItem(account: self.context.account, userLocation: .peer(message.id.peerId), mediaReference: mediaReference) {
                        return (0, item)
                    }
                }
            }  else if let id = message.groupInfo?.stableId {
                var mediaReference: AnyMediaReference?
                for m in message.media {
                    if let m = m as? TelegramMediaImage {
                        mediaReference = .message(message: MessageReference(message), media: m)
                    } else if let m = m as? TelegramMediaFile, m.isVideo {
                        mediaReference = .message(message: MessageReference(message), media: m)
                    }
                }
                if let mediaReference = mediaReference {
                    if let item = ChatMediaGalleryThumbnailItem(account: self.context.account, userLocation: .peer(message.id.peerId), mediaReference: mediaReference) {
                        return (Int64(id), item)
                    }
                }
            }
        } else if case let .webPage(webPage, media, _) = contentInfo, let file = media as? TelegramMediaFile  {
            if let item = ChatMediaGalleryThumbnailItem(account: self.context.account, userLocation: .other, mediaReference: .webPage(webPage: WebpageReference(webPage), media: file)) {
                return (0, item)
            }
        }
        return nil
    }
}

// Presentation readiness and AVKit stop are separate events. In particular,
// restoreUserInterface must be acknowledged before waiting for didStop.
// Observe the video surface itself: a portrait player's inner scroll view can
// consume the pan before the gallery's outer dismissal scroll view sees it.
// Recognition is simultaneous; zoom, scrubbing and downward dismissal stay native.
private final class NagramiXUpwardPiPGestureRecognizer: UIPanGestureRecognizer, UIGestureRecognizerDelegate {
    var canBegin: (() -> Bool)?
    var requested = false

    override init(target: Any?, action: Selector?) {
        super.init(target: target, action: action)
        self.maximumNumberOfTouches = 1
        self.cancelsTouchesInView = false
        self.delaysTouchesBegan = false
        self.delaysTouchesEnded = false
        self.delegate = self
    }

    func gestureRecognizerShouldBegin(_ gestureRecognizer: UIGestureRecognizer) -> Bool {
        let velocity = self.velocity(in: self.view)
        return self.canBegin?() == true && velocity.x.isFinite && velocity.y.isFinite
            && velocity.y < 0.0 && -velocity.y >= abs(velocity.x) * 1.25
    }

    func gestureRecognizer(_ gestureRecognizer: UIGestureRecognizer, shouldReceive touch: UITouch) -> Bool {
        var view = touch.view
        while let current = view, current !== self.view {
            if current is UIControl { return false }
            view = current.superview
        }
        return true
    }

    func gestureRecognizer(_ gestureRecognizer: UIGestureRecognizer, shouldRecognizeSimultaneouslyWith otherGestureRecognizer: UIGestureRecognizer) -> Bool {
        guard let scrollView = otherGestureRecognizer.view as? UIScrollView else { return false }
        return otherGestureRecognizer === scrollView.panGestureRecognizer
    }
}

private enum NagramiXPiPVideoGeometry {
    static func isValid(_ size: CGSize) -> Bool {
        return size.width.isFinite && size.height.isFinite && size.width > 0.0 && size.height > 0.0
    }
    static func fittedFrame(_ size: CGSize, in bounds: CGRect) -> CGRect? {
        guard self.isValid(size), self.isValid(bounds.size), bounds.minX.isFinite, bounds.minY.isFinite else { return nil }
        let scale = min(bounds.width / size.width, bounds.height / size.height)
        let fitted = CGSize(width: size.width * scale, height: size.height * scale)
        guard scale.isFinite, scale > 0.0, self.isValid(fitted) else { return nil }
        return CGRect(x: bounds.midX - fitted.width * 0.5, y: bounds.midY - fitted.height * 0.5, width: fitted.width, height: fitted.height)
    }
}

private struct NagramiXNativePiPVisualState {
    enum Phase { case idle, waiting, starting, active, restoring }
    private(set) var phase: Phase = .idle
    private(set) var generation = 0
    private(set) var presentationComplete = false
    private(set) var hasStopped = false

    mutating func request() {
        self.generation += 1
        self.phase = .waiting
        self.presentationComplete = false
        self.hasStopped = false
    }

    mutating func begin() {
        self.generation += 1
        self.phase = .starting
        self.presentationComplete = false
        self.hasStopped = false
    }

    mutating func didStart() -> Bool {
        guard self.phase == .starting else { return false }
        self.phase = .active
        return true
    }

    mutating func restore() {
        self.generation += 1
        self.phase = .restoring
        self.presentationComplete = false
        self.hasStopped = false
    }

    mutating func presented(generation: Int) -> Bool {
        guard generation == self.generation, self.phase == .restoring else { return false }
        self.presentationComplete = true
        return true
    }

    mutating func stopped() {
        self.hasStopped = true
    }

    mutating func restoreFailed() {
        self.generation += 1
        self.phase = .active
        self.presentationComplete = false
    }

    func canReveal(sourceMatches: Bool, ownsContent: Bool, hasWindow: Bool, rendererReady: Bool) -> Bool {
        return self.phase == .restoring && self.presentationComplete && self.hasStopped
            && sourceMatches && ownsContent && hasWindow && rendererReady
    }

    mutating func cancel() {
        self.generation += 1
        self.phase = .idle
        self.presentationComplete = false
        self.hasStopped = false
    }
}

// Only client-owned ancestors are relaxed. AVKit keeps sole ownership of the
// sample-buffer layer and the four corners of its moving window.
private final class NagramiXNativePiPSourceClipping {
    private struct Entry {
        weak var layer: CALayer?
        weak var parent: CALayer?
        let clips: Bool
        let mask: CALayer?
        let requiresSameParent: Bool
    }
    private var entries: [Entry] = []

    init?(source: CALayer, root: CALayer) {
        var ancestors: [CALayer] = []
        var current = source.superlayer
        while let layer = current, layer !== root {
            ancestors.append(layer)
            current = layer.superlayer
        }
        guard current === root else { return nil }
        // The gallery root can clip the upper edge too. Treat all client-owned
        // ancestors equally, without touching AVKit's own source/window mask.
        ancestors.append(root)
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        for layer in ancestors where layer.masksToBounds || layer.mask != nil {
            self.entries.append(Entry(layer: layer, parent: layer.superlayer, clips: layer.masksToBounds, mask: layer.mask, requiresSameParent: layer !== root))
            layer.masksToBounds = false
            layer.mask = nil
        }
        CATransaction.commit()
    }

    func restore() {
        let entries = self.entries
        self.entries.removeAll()
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        for entry in entries {
            guard let layer = entry.layer, (!entry.requiresSameParent || layer.superlayer === entry.parent),
                  !layer.masksToBounds, layer.mask == nil else { continue }
            layer.masksToBounds = entry.clips
            layer.mask = entry.mask
        }
        CATransaction.commit()
    }

    deinit { self.restore() }
}

private final class NagramiXNativePiPPresentationAcknowledgement {
    private var completion: ((Bool) -> Void)?
    init(_ completion: @escaping (Bool) -> Void) { self.completion = completion }
    func finish(_ restored: Bool) {
        let completion = self.completion
        self.completion = nil
        completion?(restored)
    }
    deinit { self.completion?(false) }
}

private let pictureInPictureButtonImage = generateTintedImage(image: UIImage(bundleImageName: "Media Gallery/PictureInPictureButton"), color: .white)
private let moreButtonImage = generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/More"), color: .white)


private final class UniversalVideoGalleryItemPictureInPictureNode: ASDisplayNode {
    private let imageNode = TransformImageNode()
    private let imageSize: CGSize

    init(item: UniversalVideoGalleryItem, imageSize: CGSize? = nil) {
        self.imageSize = imageSize ?? item.content.dimensions
        super.init()
        self.isUserInteractionEnabled = false
        self.addSubnode(self.imageNode)
        // Use the same cached poster as the unopened post, never a second player
        // or an AVKit/source-layer snapshot containing the technical placard.
        if let content = item.content as? NativeVideoContent {
            self.imageNode.setSignal(mediaGridMessageVideo(postbox: item.context.account.postbox, userLocation: content.userLocation, videoReference: content.fileReference, useLargeThumbnail: true, synchronousLoad: true, useMiniThumbnailIfAvailable: true), attemptSynchronously: true)
        } else if let content = item.content as? HLSVideoContent {
            self.imageNode.setSignal(mediaGridMessageVideo(postbox: item.context.account.postbox, userLocation: content.userLocation, videoReference: content.fileReference, useLargeThumbnail: true, synchronousLoad: true, useMiniThumbnailIfAvailable: true), attemptSynchronously: true)
        } else if let content = item.content as? WebEmbedVideoContent, let image = content.webpageContent.image {
            self.imageNode.setSignal(chatMessagePhoto(postbox: item.context.account.postbox, userLocation: .other, photoReference: .standalone(media: image), synchronousLoad: true, highQuality: true), attemptSynchronously: true)
        } else {
            let media: Media?
            switch item.contentInfo {
            case let .message(message, subject): media = selectedMediaForMessage(message: message, mediaSubject: subject)
            case let .webPage(_, value, _): media = value
            case nil: media = nil
            }
            if let file = media as? TelegramMediaFile {
                self.imageNode.setSignal(mediaGridMessageVideo(postbox: item.context.account.postbox, userLocation: .other, videoReference: .standalone(media: file), useLargeThumbnail: true, synchronousLoad: true, useMiniThumbnailIfAvailable: true), attemptSynchronously: true)
            } else if let image = media as? TelegramMediaImage {
                self.imageNode.setSignal(chatMessagePhoto(postbox: item.context.account.postbox, userLocation: .other, photoReference: .standalone(media: image), synchronousLoad: true, highQuality: true), attemptSynchronously: true)
            } else if let webpage = media as? TelegramMediaWebpage, case let .Loaded(page) = webpage.content, let image = page.image {
                self.imageNode.setSignal(chatMessagePhoto(postbox: item.context.account.postbox, userLocation: .other, photoReference: .standalone(media: image), synchronousLoad: true, highQuality: true), attemptSynchronously: true)
            }
        }
        nagramiXSetLayerDisableScreenshots(self.imageNode.layer, item.isSecret || item.peerIsCopyProtected, allowsBypass: !item.isSecret)
    }

    func updateLayout(_ size: CGSize, transition: ContainedViewLayoutTransition) {
        guard let frame = NagramiXPiPVideoGeometry.fittedFrame(self.imageSize, in: CGRect(origin: .zero, size: size)) else { return }
        transition.updateFrame(node: self.imageNode, frame: frame)
        self.imageNode.asyncLayout()(TransformImageArguments(corners: ImageCorners(), imageSize: self.imageSize, boundingSize: frame.size, intrinsicInsets: UIEdgeInsets(), resizeMode: .aspectFill))()
    }
}

private final class UniversalVideoGalleryItemOverlayNode: GalleryOverlayContentNode {
    private var context: AccountContext?
        
    private var adView = ComponentView<Empty>()
    private var livePhotoButton: LivePhotoButton?
    private var livePhotoButtonIsPlaying = false
    
    private var message: Message?
    private var adContext: AdMessagesHistoryContext?
    private var adState: (startDelay: Int32?, betweenDelay: Int32?, messages: [Message])?
    private let adDisposable = MetaDisposable()
    
    private var adSchedule: [(Int32, Message?)] = []

    var performAction: ((GalleryControllerInteractionTapAction) -> Void)?
    var presentPremiumDemo: (() -> Void)?
    var openMoreMenu: ((UIView, Message) -> Void)?
    
    private var validLayout: (size: CGSize, metrics: LayoutMetrics, insets: UIEdgeInsets, isHidden: Bool)?
        
    deinit {
        self.adDisposable.dispose()
    }
    
    func setMessage(context: AccountContext, message: Message) {
        self.context = context
        guard self.message?.id != message.id else {
            return
        }
        self.message = message
        
        let adContext = context.engine.messages.adMessages(peerId: message.id.peerId, messageId: message.id)
        self.adContext = adContext
        self.adDisposable.set((adContext.state
        |> deliverOnMainQueue).start(next: { [weak self] state in
            guard let self else {
                return
            }
            if !state.messages.isEmpty {
                self.adState = (state.startDelay, state.betweenDelay, state.messages)
                
                var startTime = Int32(CFAbsoluteTimeGetCurrent()) + (state.startDelay ?? 0)
                var schedule: [(Int32, Message?)] = []
                var maxDisplayDuration: Int32 = 30
                for message in state.messages {
                    if !schedule.isEmpty {
                        schedule.append((startTime, nil))
                        startTime += (state.betweenDelay ?? 0)
                    }
                    schedule.append((startTime, message))
                    
                    if let adAttribute = message.adAttribute {
                        maxDisplayDuration = adAttribute.maxDisplayDuration ?? 30
                        startTime += maxDisplayDuration
                    }
                }
                schedule.append((startTime + maxDisplayDuration, nil))
                self.adSchedule = schedule
            } else {
                self.adState = nil
                
                self.adSchedule = []
            }
            
            if let validLayout = self.validLayout {
                self.updateLayout(size: validLayout.size, metrics: validLayout.metrics, insets: validLayout.insets, isHidden: validLayout.isHidden, transition: .immediate)
            }
        }))
    }
    
    func setLivePhotoButton(context: AccountContext, isVisible: Bool, isPlaying: Bool, pressed: @escaping () -> Void) {
        self.livePhotoButtonIsPlaying = isPlaying

        if isVisible {
            let livePhotoButton: LivePhotoButton
            if let current = self.livePhotoButton {
                livePhotoButton = current
            } else {
                livePhotoButton = LivePhotoButton(context: context)
                self.livePhotoButton = livePhotoButton
            }
            livePhotoButton.pressed = pressed

            if let validLayout = self.validLayout {
                self.updateLayout(size: validLayout.size, metrics: validLayout.metrics, insets: validLayout.insets, isHidden: validLayout.isHidden, transition: .immediate)
            }
        } else if let livePhotoButton = self.livePhotoButton {
            self.livePhotoButton = nil
            livePhotoButton.removeFromSuperview()
        }
    }

    var timer: SwiftSignalKit.Timer?
    var hiddenMessages = Set<MessageId>()
    var isAnimatingOut = false
    var reportedMessages = Set<Data>()
    
    override func updateLayout(size: CGSize, metrics: LayoutMetrics, insets: UIEdgeInsets, isHidden: Bool, transition: ContainedViewLayoutTransition) {
        self.validLayout = (size, metrics, insets, isHidden)
        
        if self.timer == nil && self.adState != nil {
            self.timer = SwiftSignalKit.Timer(timeout: 0.5, repeat: true, completion: { [weak self] progress in
                guard let self else {
                    return
                }
                if let validLayout = self.validLayout {
                    self.updateLayout(size: validLayout.size, metrics: validLayout.metrics, insets: validLayout.insets, isHidden: validLayout.isHidden, transition: .immediate)
                }
            }, queue: Queue.mainQueue())
            self.timer?.start()
        }
        
        if let livePhotoButton = self.livePhotoButton {
            let livePhotoButtonSize = livePhotoButton.update(isPlaying: self.livePhotoButtonIsPlaying)
            if livePhotoButton.superview == nil {
                self.view.addSubview(livePhotoButton)
            }
            // Clear of a side strip on the left (iPhone Duo, folded landscape-right) and the back button in it.
            transition.updateFrame(view: livePhotoButton, frame: CGRect(origin: CGPoint(x: (insets.left != insets.right ? insets.left : 0.0) + 16.0, y: insets.top + 10.0), size: livePhotoButtonSize))
        }

        let currentTime = Int32(CFAbsoluteTimeGetCurrent())
        var currentAd: (Int32, Message?)?
        
        for (time, maybeMessage) in self.adSchedule {
            if currentTime > time {
                currentAd = (time, maybeMessage)
            }
        }
        
        if let context = self.context, let (initialTimestamp, maybeMessage) = currentAd, let adMessage = maybeMessage, !self.hiddenMessages.contains(adMessage.id) {
            if let adAttribute = adMessage.adAttribute {
                if !self.reportedMessages.contains(adAttribute.opaqueId) {
                    self.reportedMessages.insert(adAttribute.opaqueId)
                    context.engine.messages.markAdAsSeen(opaqueId: adAttribute.opaqueId)
                }
            }
                        
            let sideInset: CGFloat = 16.0
                                    
            var maxWidth = min(size.width, size.height) - sideInset * 2.0
            if case .regular = metrics.widthClass {
                maxWidth = 414.0
            }
            // In the band beside a side strip (iPhone Duo), like the footer below it.
            maxWidth = min(maxWidth, size.width - insets.left - insets.right - sideInset * 2.0)
            
            let presentationData = context.sharedContext.currentPresentationData.with { $0 }
            let adSize = self.adView.update(
                transition: .immediate,
                component: AnyComponent(
                    VideoAdComponent(
                        context: context,
                        theme: presentationData.theme,
                        strings: presentationData.strings,
                        message: EngineMessage(adMessage),
                        initialTimestamp: initialTimestamp,
                        action: { [weak self] available in
                            guard let self else {
                                return
                            }
                            if available {
                                self.hiddenMessages.insert(adMessage.id)
                                if let validLayout = self.validLayout {
                                    self.updateLayout(size: validLayout.size, metrics: validLayout.metrics, insets: validLayout.insets, isHidden: validLayout.isHidden, transition: .immediate)
                                }
                            } else {
                                self.presentPremiumDemo?()
                            }
                        },
                        adAction: { [weak self] in
                            if let self, let ad = adMessage.adAttribute {
                                self.hiddenMessages.insert(adMessage.id)
                                if let validLayout = self.validLayout {
                                    self.updateLayout(size: validLayout.size, metrics: validLayout.metrics, insets: validLayout.insets, isHidden: validLayout.isHidden, transition: .immediate)
                                }
                                context.engine.messages.markAdAction(opaqueId: ad.opaqueId, media: false, fullscreen: false)
                                self.performAction?(.url(url: ad.url, concealed: false, forceExternal: true, dismiss: false))
                            }
                        },
                        moreAction: { [weak self] sourceNode in
                            if let self {
                                self.openMoreMenu?(sourceNode.view, adMessage)
                            }
                        }
                    )
                ),
                environment: {},
                containerSize: CGSize(width: maxWidth, height: 200.0)
            )
            if let adView = self.adView.view {
                if adView.superview == nil {
                    self.view.addSubview(adView)
                    
                    adView.layer.animateAlpha(from: 0.0, to: 1.0, duration: 0.25)
                    adView.layer.animatePosition(from: CGPoint(x: 0.0, y: 64.0), to: .zero, duration: 0.4, timingFunction: kCAMediaTimingFunctionSpring, additive: true)
                }
                transition.updateFrame(view: adView, frame: CGRect(origin: CGPoint(x: insets.left + floor((size.width - insets.left - insets.right - adSize.width) / 2.0), y: size.height - adSize.height - insets.bottom), size: adSize))
            }
        } else if let adView = self.adView.view, !self.isAnimatingOut {
            self.isAnimatingOut = true
            adView.layer.animateAlpha(from: 1.0, to: 0.0, duration: 0.25, removeOnCompletion: false)
            adView.layer.animatePosition(from: .zero, to: CGPoint(x: 0.0, y: 64.0), duration: 0.4, timingFunction: kCAMediaTimingFunctionSpring, removeOnCompletion: false, additive: true, completion: { _ in
                adView.removeFromSuperview()
                if self.adView.view === adView {
                    self.adView = ComponentView<Empty>()
                }
                Queue.mainQueue().after(0.1) {
                    adView.layer.removeAllAnimations()
                }
                self.isAnimatingOut = false
            })
        }
    }
    
    override func animateIn(previousContentNode: GalleryOverlayContentNode?, transition: ContainedViewLayoutTransition) {
        if let livePhotoButton = self.livePhotoButton {
            livePhotoButton.layer.animateAlpha(from: 0.0, to: 1.0, duration: 0.25)
        }
    }
    
    override func animateOut(nextContentNode: GalleryOverlayContentNode?, transition: ContainedViewLayoutTransition, completion: @escaping () -> Void) {
        
    }
    
    override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? {
        if let livePhotoButton = self.livePhotoButton {
            let buttonPoint = self.view.convert(point, to: livePhotoButton)
            if let result = livePhotoButton.hitTest(buttonPoint, with: event) {
                return result
            }
        }
        if let adView = self.adView.view, adView.superview === self.view, !self.isAnimatingOut, adView.frame.contains(point) {
            return super.hitTest(point, with: event)
        }
        return nil
    }
}

private struct FetchControls {
    let fetch: () -> Void
    let cancel: () -> Void
}

func optionsBackgroundImage(dark: Bool) -> UIImage? {
    return generateImage(CGSize(width: 28.0, height: 28.0), contextGenerator: { size, context in
        context.clear(CGRect(origin: CGPoint(), size: size))

        context.setFillColor(UIColor(rgb: dark ? 0x1c1c1e : 0x2c2c2e).cgColor)
        context.fillEllipse(in: CGRect(origin: CGPoint(), size: size))
    })?.stretchableImage(withLeftCapWidth: 14, topCapHeight: 14)
}

func optionsCircleImage(dark: Bool) -> UIImage? {
    return generateImage(CGSize(width: 44.0, height: 44.0), contextGenerator: { size, context in
        context.clear(CGRect(origin: CGPoint(), size: size))

        context.setFillColor(UIColor.white.cgColor)
        
        let spacing: CGFloat = 3.66
        let width: CGFloat = 4.33
        for i in 0 ..< 3 {
            let x: CGFloat = floorToScreenPixels((size.width - width * 3.0 - spacing * 2.0) * 0.5) + CGFloat(i) * (width + spacing)
            let y: CGFloat = floorToScreenPixels((size.height - width) * 0.5)
            context.fillEllipse(in: CGRect(origin: CGPoint(x: x, y: y), size: CGSize(width: width, height: width)))
        }
    })
}

private func optionsRateImage(rate: String, isLarge: Bool, color: UIColor = .white) -> UIImage? {
    return generateImage(isLarge ? CGSize(width: 30.0, height: 30.0) : CGSize(width: 24.0, height: 24.0), rotatedContext: { size, context in
        UIGraphicsPushContext(context)

        context.clear(CGRect(origin: CGPoint(), size: size))

        if let image = generateTintedImage(image: UIImage(bundleImageName: isLarge ? "Chat/Context Menu/Playspeed30" : "Chat/Context Menu/Playspeed24"), color: .white) {
            image.draw(at: CGPoint(x: 0.0, y: 0.0))
        }

        let string = NSMutableAttributedString(string: rate, font: Font.with(size: isLarge ? 11.0 : 10.0, design: .round, weight: .semibold), textColor: color)

        var offset = CGPoint(x: 1.0, y: 0.0)
        if rate.count >= 3 {
            if rate == "0.5x" {
                string.addAttribute(.kern, value: -0.8 as NSNumber, range: NSRange(string.string.startIndex ..< string.string.endIndex, in: string.string))
                offset.x += -0.5
            } else {
                string.addAttribute(.kern, value: -0.5 as NSNumber, range: NSRange(string.string.startIndex ..< string.string.endIndex, in: string.string))
                offset.x += -0.3
            }
        } else {
            offset.x += -0.3
        }

        if !isLarge {
            offset.x *= 0.5
            offset.y *= 0.5
        }

        let boundingRect = string.boundingRect(with: size, options: [], context: nil)
        string.draw(at: CGPoint(x: offset.x + floor((size.width - boundingRect.width) / 2.0), y: offset.y + floor((size.height - boundingRect.height) / 2.0)))

        UIGraphicsPopContext()
    })
}

final class MoreHeaderButton: HighlightableButtonNode {
    enum Content {
        case image(UIImage?)
        case more(UIImage?)
    }

    let referenceNode: ContextReferenceContentNode
    let containerNode: ContextControllerSourceNode
    private let iconNode: ASImageNode

    var contextAction: ((ASDisplayNode, ContextGesture?) -> Void)?

    private let wide: Bool

    init(wide: Bool = false) {
        self.wide = wide

        self.referenceNode = ContextReferenceContentNode()
        self.containerNode = ContextControllerSourceNode()
        self.containerNode.animateScale = false
        self.iconNode = ASImageNode()
        self.iconNode.displaysAsynchronously = false
        self.iconNode.displayWithoutProcessing = true
        self.iconNode.contentMode = .scaleToFill

        super.init()

        self.containerNode.addSubnode(self.referenceNode)
        self.referenceNode.addSubnode(self.iconNode)
        self.addSubnode(self.containerNode)

        self.containerNode.shouldBegin = { [weak self] location in
            guard let strongSelf = self, let _ = strongSelf.contextAction else {
                return false
            }
            return true
        }
        self.containerNode.activated = { [weak self] gesture, _ in
            guard let strongSelf = self else {
                return
            }
            strongSelf.contextAction?(strongSelf.containerNode, gesture)
        }

        self.containerNode.frame = CGRect(origin: CGPoint(), size: CGSize(width: 44.0, height: 44.0))
        self.referenceNode.frame = self.containerNode.bounds

        self.iconNode.image = optionsCircleImage(dark: false)
        if let image = self.iconNode.image {
            self.iconNode.frame = CGRect(origin: CGPoint(x: floor((self.containerNode.bounds.width - image.size.width) / 2.0), y: floor((self.containerNode.bounds.height - image.size.height) / 2.0)), size: image.size)
        }
    }

    private var content: Content?
    func setContent(_ content: Content, animated: Bool = false) {
        if animated {
            if let snapshotView = self.referenceNode.view.snapshotContentTree() {
                snapshotView.frame = self.referenceNode.frame
                self.view.addSubview(snapshotView)

                snapshotView.layer.animateAlpha(from: 1.0, to: 0.0, duration: 0.3, removeOnCompletion: false, completion: { [weak snapshotView] _ in
                    snapshotView?.removeFromSuperview()
                })
                snapshotView.layer.animateScale(from: 1.0, to: 0.1, duration: 0.3, removeOnCompletion: false)

                self.iconNode.layer.animateAlpha(from: 0.0, to: 1.0, duration: 0.3)
                self.iconNode.layer.animateScale(from: 0.1, to: 1.0, duration: 0.3)
            }

            switch content {
                case let .image(image):
                    if let image = image {
                        self.iconNode.frame = CGRect(origin: CGPoint(x: floor((self.containerNode.bounds.width - image.size.width) / 2.0), y: floor((self.containerNode.bounds.height - image.size.height) / 2.0)), size: image.size)
                    }

                    self.iconNode.image = image
                    self.iconNode.isHidden = false
                case let .more(image):
                    if let image = image {
                        self.iconNode.frame = CGRect(origin: CGPoint(x: floor((self.containerNode.bounds.width - image.size.width) / 2.0), y: floor((self.containerNode.bounds.height - image.size.height) / 2.0)), size: image.size)
                    }

                    self.iconNode.image = image
                    self.iconNode.isHidden = false
            }
        } else {
            self.content = content
            switch content {
                case let .image(image):
                    if let image = image {
                        self.iconNode.frame = CGRect(origin: CGPoint(x: floor((self.containerNode.bounds.width - image.size.width) / 2.0), y: floor((self.containerNode.bounds.height - image.size.height) / 2.0)), size: image.size)
                    }

                    self.iconNode.image = image
                    self.iconNode.isHidden = false
                case let .more(image):
                    if let image = image {
                        self.iconNode.frame = CGRect(origin: CGPoint(x: floor((self.containerNode.bounds.width - image.size.width) / 2.0), y: floor((self.containerNode.bounds.height - image.size.height) / 2.0)), size: image.size)
                    }

                    self.iconNode.image = image
                    self.iconNode.isHidden = false
            }
        }
    }

    override func didLoad() {
        super.didLoad()
        self.view.isOpaque = false
    }

    override func calculateSizeThatFits(_ constrainedSize: CGSize) -> CGSize {
        return CGSize(width: 44.0, height: 44.0)
    }

    func onLayout() {
    }

    func play() {
    }
}

@available(iOS 15.0, *)
private final class NativePictureInPictureContentImpl: NSObject, AVPictureInPictureControllerDelegate {
    private final class PlaybackDelegate: NSObject, AVPictureInPictureSampleBufferPlaybackDelegate {
        private let node: UniversalVideoNode
        private var statusDisposable: Disposable?
        private var status: MediaPlayerStatus?
        weak var pictureInPictureController: AVPictureInPictureController?
        
        var setPlaying: ((Bool) -> Void)?
        var retiringForReplacement = false
        private var playbackIsPaused: Bool {
            guard let status = self.status else { return true }
            switch status.status {
            case .playing: return false
            case let .buffering(_, whilePlaying, _, _): return !whilePlaying
            case .paused: return true
            }
        }
        init(node: UniversalVideoNode) {
            self.node = node

            super.init()

            var previousPaused: Bool?
            self.statusDisposable = (self.node.status
            |> deliverOnMainQueue).start(next: { [weak self] status in
                guard let strongSelf = self else {
                    return
                }
                strongSelf.status = status
                let paused = strongSelf.playbackIsPaused
                if previousPaused != paused {
                    previousPaused = paused
                    strongSelf.pictureInPictureController?.invalidatePlaybackState()
                }
            }).strict()
        }

        deinit {
            self.statusDisposable?.dispose()
        }
        
        public func pictureInPictureController(_ pictureInPictureController: AVPictureInPictureController, setPlaying playing: Bool) {
            guard self.pictureInPictureController === pictureInPictureController,
                  !self.retiringForReplacement else { return }
            self.setPlaying?(playing)
        }

        public func pictureInPictureControllerTimeRangeForPlayback(_ pictureInPictureController: AVPictureInPictureController) -> CMTimeRange {
            guard let status = self.status else {
                return CMTimeRange(start: CMTime(seconds: 0.0, preferredTimescale: CMTimeScale(30.0)), duration: CMTime(seconds: 0.0, preferredTimescale: CMTimeScale(30.0)))
            }
            return CMTimeRange(start: CMTime(seconds: 0.0, preferredTimescale: CMTimeScale(30.0)), duration: CMTime(seconds: status.duration, preferredTimescale: CMTimeScale(30.0)))
        }

        public func pictureInPictureControllerIsPlaybackPaused(_ pictureInPictureController: AVPictureInPictureController) -> Bool {
            return self.playbackIsPaused
        }

        public func pictureInPictureController(_ pictureInPictureController: AVPictureInPictureController, didTransitionToRenderSize newRenderSize: CMVideoDimensions) {
        }

        public func pictureInPictureController(_ pictureInPictureController: AVPictureInPictureController, skipByInterval skipInterval: CMTime, completion completionHandler: @escaping () -> Void) {
            let node = self.node
            let _ = (self.node.status
            |> take(1)
            |> deliverOnMainQueue).start(next: { [weak self, weak node] status in
                if self?.retiringForReplacement == false, let node = node, let timestamp = status?.timestamp, let duration = status?.duration {
                    let nextTimestamp = timestamp + skipInterval.seconds
                    if nextTimestamp > duration {
                        node.seek(0.0)
                        node.pause()
                    } else {
                        node.seek(min(duration, nextTimestamp))
                    }
                }

                completionHandler()
            })
        }

        public func pictureInPictureControllerShouldProhibitBackgroundAudioPlayback(_ pictureInPictureController: AVPictureInPictureController) -> Bool {
            return !NagramiXTabSettings.backgroundVideoPlaybackEnabled
        }
    }

    private let context: AccountContext
    private let accountId: AccountRecordId
    private let hiddenMedia: (MessageId, Media)?
    private weak var mediaManager: MediaManager?
    private var pictureInPictureController: AVPictureInPictureController?
    private weak var nagramiXOriginalSourceLayer: AVSampleBufferDisplayLayer?
    private var nagramiXStartCancelled = false
    private var contentDelegate: PlaybackDelegate?
    private let node: UniversalVideoNode
    private let willBegin: (NativePictureInPictureContentImpl) -> Void
    private let didBegin: (NativePictureInPictureContentImpl) -> Void
    private let didEnd: (NativePictureInPictureContentImpl) -> Void
    private let expand: (@escaping (Bool) -> Void) -> Void
    private let failedToBegin: (NativePictureInPictureContentImpl) -> Void
    private(set) var isStarting = false
    private var nagramiXOwnsHierarchyPlayback = false
    private var hasExplicitStart = false
    private let contentId: AnyHashable?
    private var pictureInPictureTimer: SwiftSignalKit.Timer?
    private var didExpand: Bool = false
    private var nagramiXRestoreCompletions: [(Bool) -> Void] = []
    private var nagramiXRestoreGeneration = 0
    private var nagramiXRestoreInFlight = false
    private var nagramiXExpandWhenStarted = false

    private var hiddenMediaManagerIndex: Int?

    private var messageRemovedDisposable: Disposable?
    
    private var isNativePictureInPictureActiveDisposable: Disposable?

    init(context: AccountContext, mediaManager: MediaManager, accountId: AccountRecordId, hiddenMedia: (MessageId, Media)?, videoNode: UniversalVideoNode, canSkip: Bool, willBegin: @escaping (NativePictureInPictureContentImpl) -> Void, didBegin: @escaping (NativePictureInPictureContentImpl) -> Void, didEnd: @escaping (NativePictureInPictureContentImpl) -> Void, expand: @escaping (@escaping (Bool) -> Void) -> Void, failedToBegin: @escaping (NativePictureInPictureContentImpl) -> Void = { _ in }, contentId: AnyHashable? = nil) {
        self.context = context
        self.mediaManager = mediaManager
        self.accountId = accountId
        self.hiddenMedia = hiddenMedia
        self.node = videoNode
        self.willBegin = willBegin
        self.didBegin = didBegin
        self.didEnd = didEnd
        self.expand = expand
        self.failedToBegin = failedToBegin
        self.contentId = contentId

        super.init()

        if let videoLayer = videoNode.getVideoLayer() {
            self.nagramiXOriginalSourceLayer = videoLayer
            let contentDelegate = PlaybackDelegate(node: self.node)
            self.contentDelegate = contentDelegate
            
            let pictureInPictureController = AVPictureInPictureController(contentSource: AVPictureInPictureController.ContentSource(sampleBufferDisplayLayer: videoLayer, playbackDelegate: contentDelegate))
            self.pictureInPictureController = pictureInPictureController
            contentDelegate.pictureInPictureController = pictureInPictureController
            
            pictureInPictureController.canStartPictureInPictureAutomaticallyFromInline = false
            pictureInPictureController.requiresLinearPlayback = !canSkip
            pictureInPictureController.delegate = self
            self.pictureInPictureController = pictureInPictureController
        }

        if let (messageId, _) = hiddenMedia {
            var hadMessage: Bool?
            self.messageRemovedDisposable = (context.engine.data.subscribe(TelegramEngine.EngineData.Item.Messages.Message(id: messageId))
            |> map { message -> Bool in
                if let _ = message {
                    return true
                } else {
                    return false
                }
            }
            |> deliverOnMainQueue).start(next: { [weak self] value in
                guard let self else {
                    return
                }
                if let hadMessage, hadMessage {
                    if value {
                    } else {
                        if let pictureInPictureController = self.pictureInPictureController {
                            pictureInPictureController.stopPictureInPicture()
                        }
                    }
                    
                    return
                }
                hadMessage = value
            })
        }
    }

    deinit {
        self.messageRemovedDisposable?.dispose()
        self.isNativePictureInPictureActiveDisposable?.dispose()
        self.pictureInPictureTimer?.invalidate()
        self.nagramiXCancelInterfaceRestore()
        self.nagramiXReleaseHierarchyPlayback()

        if let hiddenMediaManagerIndex = self.hiddenMediaManagerIndex, let mediaManager = self.mediaManager {
            mediaManager.galleryHiddenMediaManager.removeSource(hiddenMediaManagerIndex)
        }
    }
    
    func updateIsCentral(isCentral: Bool) {
        guard let pictureInPictureController = self.pictureInPictureController else {
            return
        }
        
        if isCentral && self.hasExplicitStart && NagramiXTabSettings.videoPictureInPictureEnabled {
            pictureInPictureController.canStartPictureInPictureAutomaticallyFromInline = true
        } else {
            pictureInPictureController.canStartPictureInPictureAutomaticallyFromInline = false
        }
    }
    
    private func nagramiXReleaseHierarchyPlayback() {
        guard self.nagramiXOwnsHierarchyPlayback else { return }
        self.nagramiXOwnsHierarchyPlayback = false
        if let contentId = self.contentId,
           let currentOwner = self.mediaManager?.currentPictureInPictureNode as? UniversalVideoGalleryItemNode,
           currentOwner.item?.content.id == contentId,
           currentOwner.nagramiXHasAnotherActiveNativePictureInPictureContent(self) {
            return
        }
        self.node.setCanPlaybackWithoutHierarchy(false)
    }

    func bindPlaybackControls(_ setPlaying: @escaping (Bool) -> Void) {
        self.contentDelegate?.setPlaying = setPlaying
    }

    func setRetiringForReplacement(_ value: Bool) {
        self.contentDelegate?.retiringForReplacement = value
    }

    var isStartingOrActive: Bool {
        return self.isStarting || self.pictureInPictureController?.isPictureInPictureActive == true
    }

    var matchesSourceLayer: Bool {
        return self.nagramiXOriginalSourceLayer != nil && self.node.getVideoLayer() === self.nagramiXOriginalSourceLayer
    }

    func cancelPendingStart() {
        self.nagramiXStartCancelled = true
        self.isStarting = false
        self.pictureInPictureController?.stopPictureInPicture()
        self.nagramiXReleaseHierarchyPlayback()
        self.nagramiXCancelInterfaceRestore()
    }

    var canBeginPictureInPicture: Bool {
        guard let pictureInPictureController = self.pictureInPictureController else { return false }
        return !self.isStarting && !pictureInPictureController.isPictureInPictureActive && pictureInPictureController.isPictureInPicturePossible
    }

    @discardableResult
    func beginPictureInPicture() -> Bool {
        guard self.canBeginPictureInPicture, let pictureInPictureController = self.pictureInPictureController else { return false }
        self.nagramiXStartCancelled = false
        self.isStarting = true
        self.hasExplicitStart = true
        pictureInPictureController.startPictureInPicture()
        return true
    }
    
    func invalidatePlaybackState() {
        guard let pictureInPictureController = self.pictureInPictureController else {
            return
        }
        if pictureInPictureController.isPictureInPictureActive {
            pictureInPictureController.invalidatePlaybackState()
        }
    }

    public func pictureInPictureControllerWillStartPictureInPicture(_ pictureInPictureController: AVPictureInPictureController) {
        guard NagramiXTabSettings.videoPictureInPictureEnabled, !self.nagramiXStartCancelled else {
            self.cancelPendingStart()
            self.failedToBegin(self)
            return
        }
        self.nagramiXCancelInterfaceRestore()
        self.didExpand = false
        self.isStarting = true
        if !self.nagramiXOwnsHierarchyPlayback {
            self.nagramiXOwnsHierarchyPlayback = true
            self.node.setCanPlaybackWithoutHierarchy(true)
        }
        
        if let hiddenMedia = self.hiddenMedia, let mediaManager = self.mediaManager, !"".isEmpty {
            let accountId = self.accountId
            self.hiddenMediaManagerIndex = mediaManager.galleryHiddenMediaManager.addSource(Signal<(MessageId, Media)?, NoError>.single(hiddenMedia)
            |> map { messageIdAndMedia in
                if let (messageId, media) = messageIdAndMedia {
                    return .chat(accountId, messageId, media)
                } else {
                    return nil
                }
            })
        }
        
        self.willBegin(self)
    }

    public func pictureInPictureControllerDidStartPictureInPicture(_ pictureInPictureController: AVPictureInPictureController) {
        guard NagramiXTabSettings.videoPictureInPictureEnabled, !self.nagramiXStartCancelled else { pictureInPictureController.stopPictureInPicture(); return }
        guard self.isStarting else { return }
        self.isStarting = false
        self.didBegin(self)
        if self.nagramiXExpandWhenStarted {
            self.nagramiXExpandWhenStarted = false
            DispatchQueue.main.async { [weak self] in self?.requestExpand() }
        }
    }

    public func pictureInPictureController(_ pictureInPictureController: AVPictureInPictureController, failedToStartPictureInPictureWithError error: Error) {
        self.isStarting = false
        self.nagramiXReleaseHierarchyPlayback()
        if let hiddenMediaManagerIndex = self.hiddenMediaManagerIndex, let mediaManager = self.mediaManager {
            mediaManager.galleryHiddenMediaManager.removeSource(hiddenMediaManagerIndex)
            self.hiddenMediaManagerIndex = nil
        }
        self.nagramiXExpandWhenStarted = false
        self.nagramiXCancelInterfaceRestore()
        self.failedToBegin(self)
        print(error)
    }

    public func pictureInPictureControllerWillStopPictureInPicture(_ pictureInPictureController: AVPictureInPictureController) {
    }

    public func pictureInPictureControllerDidStopPictureInPicture(_ pictureInPictureController: AVPictureInPictureController) {
        self.isStarting = false
        self.nagramiXExpandWhenStarted = false
        self.nagramiXReleaseHierarchyPlayback()
        if let hiddenMediaManagerIndex = self.hiddenMediaManagerIndex, let mediaManager = self.mediaManager {
            mediaManager.galleryHiddenMediaManager.removeSource(hiddenMediaManagerIndex)
            self.hiddenMediaManagerIndex = nil
        }
        self.didEnd(self)
    }

    private func nagramiXCancelInterfaceRestore() {
        self.nagramiXRestoreGeneration &+= 1
        self.nagramiXRestoreInFlight = false
        let callbacks = self.nagramiXRestoreCompletions
        self.nagramiXRestoreCompletions.removeAll()
        callbacks.forEach { $0(false) }
    }

    private func nagramiXRestoreInterface(_ completion: @escaping (Bool) -> Void) {
        guard self.contentDelegate?.retiringForReplacement != true else { completion(false); return }
        if self.didExpand { completion(true); return }
        self.nagramiXRestoreCompletions.append(completion)
        guard !self.nagramiXRestoreInFlight else { return }
        self.nagramiXRestoreInFlight = true
        self.nagramiXRestoreGeneration &+= 1
        let generation = self.nagramiXRestoreGeneration
        self.expand { [weak self] restored in
            guard let self, self.nagramiXRestoreInFlight, self.nagramiXRestoreGeneration == generation else { return }
            self.nagramiXRestoreInFlight = false
            self.didExpand = restored
            let callbacks = self.nagramiXRestoreCompletions
            self.nagramiXRestoreCompletions.removeAll()
            callbacks.forEach { $0(restored) }
        }
    }

    public func pictureInPictureController(_ pictureInPictureController: AVPictureInPictureController, restoreUserInterfaceForPictureInPictureStopWithCompletionHandler completionHandler: @escaping (Bool) -> Void) {
        self.nagramiXRestoreInterface(completionHandler)
    }
    
    public func requestExpand() {
        if self.isStarting { self.nagramiXExpandWhenStarted = true; return }
        guard !self.didExpand, !self.nagramiXRestoreInFlight, self.pictureInPictureController?.isPictureInPictureActive == true else { return }
        // Programmatic stop alone does not ask AVKit to restore the app UI.
        // Present the existing gallery first; failed presentation keeps PiP alive.
        self.nagramiXRestoreInterface { [weak self] restored in
            if restored { self?.pictureInPictureController?.stopPictureInPicture() }
        }
    }
    
    public func stop() {
        self.pictureInPictureController?.stopPictureInPicture()
    }
}


final class UniversalVideoGalleryItemNode: ZoomableContentGalleryItemNode {
    private let context: AccountContext
    private let presentationData: PresentationData
    
    fileprivate let _ready = Promise<Void>()
    fileprivate let _title = Promise<String>()
    fileprivate let _titleContent = Promise<GalleryTitleView.Content?>(nil)
    fileprivate let _rightBarButtonItems = Promise<[UIBarButtonItem]?>()
    
    fileprivate var titleContentView: GalleryTitleView?
    private var scrubberView: ChatVideoGalleryItemScrubberView?
    private let footerContentNode: ChatItemGalleryFooterContentNode
    private let overlayContentNode: UniversalVideoGalleryItemOverlayNode

    private let moreBarButton: MoreHeaderButton
    private var moreBarButtonRate: Double = 1.0
    private var moreBarButtonRateTimestamp: Double?
    
    private var imageNode: TransformImageNode?
    private var videoNode: UniversalVideoNode?
    private var videoNodeUserInteractionEnabled: Bool = false
    private var videoFramePreview: FramePreview?
    private var pictureInPictureNode: UniversalVideoGalleryItemPictureInPictureNode?
    private var disablePictureInPicturePlaceholder: Bool = false
    private let statusButtonNode: HighlightableButtonNode
    private let statusNode: RadialStatusNode
    private var statusNodeShouldBeHidden = true
    
    private let playbackControls = ComponentView<Empty>()
    
    private var isCentral: Bool?
    private var _isVisible: Bool?
    private var initiallyActivated = false
    private var hideStatusNodeUntilCentrality = false
    private var playOnContentOwnership = false
    private var playbackBeforePaging: (timestamp: Double, playing: Bool)?
    private var ignorePauseStatus = false
    private var validLayout: (layout: ContainerViewLayout, navigationBarHeight: CGFloat)?
    private var didPause = false
    private var isPaused = true
    private var dismissOnOrientationChange = false
    private var keepSoundOnDismiss = false
    var waitsForEmbeddedPictureInPicture: Bool { nagramiXUsesEmbeddedPictureInPicture(self.item) }
    private var nagramiXYoutubeAvailability: NagramiXYoutubeAvailability = .loading
    private let nagramiXYoutubeSubscription = MetaDisposable()
    private weak var nagramiXYoutubeSource: NagramiXYoutubePlaybackSource?
    private var nagramiXYoutubeId: String? {
        guard let content = self.item?.content as? WebEmbedVideoContent,
              case let .youtube(id, _) = webEmbedType(content: content.webpageContent) else { return nil }
        return id
    }
    private var nagramiXYoutubeFeedback: UIButton?
    private var nagramiXUsesWatchControls: Bool {
        self.nagramiXYoutubeId != nil && self.nagramiXYoutubeAvailability.showsWatchControls
    }
    private var hasPictureInPicture: Bool {
        guard !self.isLivePhoto, nagramiXCanOfferPictureInPicture(self.item) else { return false }
        return self.nagramiXYoutubeId == nil || self.nagramiXYoutubeAvailability.canPlayInPiP
            || (self.nagramiXWebPiPHasStarted && self.nagramiXYoutubeAvailability == .loading)
    }
    private var nagramiXOtherBarButtons: [UIBarButtonItem] = []
    private var nagramiXWebPiPTransitionStarted = false
    private var nagramiXWebPiPEntryAccepted = false
    private var nagramiXWebPiPHasStarted = false
    private var nagramiXSystemWebPiPWasRestored = false
    private var nagramiXSystemWebPiPRestoring = false
    private var nagramiXSystemWebPiPGeneration: UUID?
    private var nagramiXSystemWebPiPKeeper: UniversalVideoGalleryItemNode?
    private let nagramiXSystemWebPiPDisposable = MetaDisposable()
    private var displayStickersButton: Bool = false
    private var settingsButtonState: ChatItemGalleryFooterContentNode.SettingsButtonState?

    private var pictureInPictureButton: UIBarButtonItem?

    
    private var requiresDownload = false
    
    private(set) var item: UniversalVideoGalleryItem?
    private var playbackRate: Double?
    private var videoQuality: UniversalVideoContentVideoQuality = .auto
    private let playbackRatePromise = ValuePromise<Double>()
    private let videoQualityPromise = ValuePromise<UniversalVideoContentVideoQuality>()
    
    private let nagramiXBackgroundVideoId = UUID()
    private weak var nagramiXBackgroundPlaybackVideoNode: UniversalVideoNode?
    private var nagramiXDidEnterBackgroundObserver: NSObjectProtocol?
    private var nagramiXBackgroundPlaybackObserver: NSObjectProtocol?
    private var playerStatusValue: MediaPlayerStatus?
    private let statusDisposable = MetaDisposable()
    
    private let moreButtonStateDisposable = MetaDisposable()
    private let mediaPlaybackStateDisposable = MetaDisposable()
    
    private let fetchDisposable = MetaDisposable()
    private var fetchStatus: MediaResourceStatus?
    private var fetchControls: FetchControls?
    
    private var scrubbingFrame = Promise<FramePreviewResult?>(nil)
    private var scrubbingFrames = false
    private var scrubbingFrameDisposable: Disposable?
    
    private var isPlaying = false
    private var hasStartedOnce = false
    private let isPlayingPromise = ValuePromise<Bool>(false, ignoreRepeated: true)
    private let isInteractingPromise = ValuePromise<Bool>(false, ignoreRepeated: true)
    private var areControlsVisible: Bool = true
    private let controlsVisiblePromise = ValuePromise<Bool>(true, ignoreRepeated: true)
    private let isShowingContextMenuPromise = ValuePromise<Bool>(false, ignoreRepeated: true)
    private let isShowingSettingsMenuPromise = ValuePromise<Bool>(false, ignoreRepeated: true)
    private let isShowingAdMenuPromise = ValuePromise<Bool>(false, ignoreRepeated: true)
    private let hasExpandedCaptionPromise = Promise<Bool>()
    private var hideControlsDisposable: Disposable?
    private var automaticPictureInPictureDisposable: Disposable?
    
    var playbackCompleted: (() -> Void)?
    

    // Gallery requests and AVKit/WebKit notifications are delivered on the main queue.
    private static weak var nagramiXPendingPiPRequest: UniversalVideoGalleryItemNode?
    private var nagramiXRetiringPiP = false
    private weak var nagramiXCompetingGallery: UniversalVideoGalleryItemNode?
    private var nagramiXCheckingReplacement = false
    private weak var nagramiXSilentStart: UniversalVideoNode?
    private var nagramiXObservedPlaying = false
    private var nagramiXHasPlayedCurrentVideo = false
    private var nagramiXAwaitingPause = false
    private var nagramiXPlaybackFinished = false
    private let nagramiXPlaybackCommandId = Atomic<UInt64>(value: 0)
    private var nagramiXReplacingPausedVideo = false
    private var nativePictureInPictureContent: AnyObject?
    private var nagramiXPiPVisualState = NagramiXNativePiPVisualState()
    private var nagramiXPiPHandoffGeneration: Int { self.nagramiXPiPVisualState.generation }
    private weak var nagramiXPiPSourceVideoNode: UniversalVideoNode?
    private weak var nagramiXPiPSourceLayer: AVSampleBufferDisplayLayer?
    private var nagramiXPiPOriginalVideoBackground: UIColor?
    private var nagramiXPiPSourceClipping: NagramiXNativePiPSourceClipping?
    private var nagramiXPiPRestoreTimer: SwiftSignalKit.Timer?
    private var nagramiXPiPPresentationTimer: SwiftSignalKit.Timer?
    private var nagramiXPiPPresentationAcknowledgement: NagramiXNativePiPPresentationAcknowledgement?
    private var nagramiXPiPRestoreDeadline: Double = 0.0
    private var nagramiXPiPRevealScheduled = false
    private var nagramiXPiPHandoffStarted = false
    private var nagramiXPiPHandoffFadeFinished = false
    private var nagramiXPiPHandoffCompleted = false
    private var nagramiXPiPEntryTimer: SwiftSignalKit.Timer?
    private var nagramiXPiPEntryGeneration = 0
    private var nagramiXPiPEntryDeadline: Double = 0.0
    private weak var nagramiXPiPEntryVideoNode: UniversalVideoNode?
    private var nagramiXPiPDeferredDimensions: CGSize?
    private var nagramiXWebRestoreCompletions: [(Bool) -> Void] = []
    private var nagramiXWebExpandWhenStarted = false
    
    private var nagramiXPiPPresentationWindow: WindowHost?
    private var activePictureInPictureController: ViewController?
    
    private var activeEdgeRateState: (initialRate: Double, currentRate: Double)?
    private var activeEdgeRateIndicator: ComponentView<Empty>?
    
    private var isAnimatingOut: Bool = false
    
    private var isLivePhoto = false
    private var didAutoplayLivePhotoOnce = false
    private var isLivePhotoPlaybackActive = false
    private var isLivePhotoGestureActive = false
    
    init(context: AccountContext, presentationData: PresentationData, performAction: @escaping (GalleryControllerInteractionTapAction) -> Void, openActionOptions: @escaping (GalleryControllerInteractionTapAction, Message) -> Void, present: @escaping (ViewController, Any?) -> Void) {
        self.context = context
        self.presentationData = presentationData

        
        self.footerContentNode = ChatItemGalleryFooterContentNode(context: context, presentationData: presentationData, present: present)
        self.hasExpandedCaptionPromise.set(self.footerContentNode.hasExpandedCaption)
        
        self.footerContentNode.performAction = performAction
        self.footerContentNode.openActionOptions = openActionOptions
        
        self.overlayContentNode = UniversalVideoGalleryItemOverlayNode()
        
        self.statusButtonNode = HighlightableButtonNode()
        self.statusNode = RadialStatusNode(backgroundNodeColor: UIColor(white: 0.0, alpha: 0.5))
        self.statusNode.frame = CGRect(origin: CGPoint(), size: CGSize(width: 50.0, height: 50.0))
        
        self._title.set(.single(""))

        self.moreBarButton = MoreHeaderButton()
        self.moreBarButton.isUserInteractionEnabled = true
        self.moreBarButton.setContent(.more(optionsCircleImage(dark: false)))
        
        super.init()

        self.clipsToBounds = true
        let pipSwipe = NagramiXUpwardPiPGestureRecognizer(target: self, action: #selector(self.nagramiXUpwardPiPSwipe(_:)))
        pipSwipe.canBegin = { [weak self] in
            guard let self else { return false }
            return self.usesNativePictureInPictureSwipe && self.videoNode?.ownsContentNode == true
                && self.scrollNode.view.zoomScale <= self.scrollNode.view.minimumZoomScale + 0.0001
        }
        self.scrollNode.view.addGestureRecognizer(pipSwipe)
        self.nagramiXBackgroundPlaybackObserver = NotificationCenter.default.addObserver(forName: NagramiXTabSettings.changedNotification, object: nil, queue: .main) { [weak self] _ in
            self?.nagramiXUpdatePlaybackSettings()
        }
        self.nagramiXDidEnterBackgroundObserver = NotificationCenter.default.addObserver(forName: UIApplication.didEnterBackgroundNotification, object: nil, queue: .main) { [weak self] _ in
            guard let self, !NagramiXTabSettings.backgroundVideoPlaybackEnabled,
                  self.isCentral == true || self.context.sharedContext.mediaManager.currentPictureInPictureNode === self,
                  let videoNode = self.videoNode, videoNode.ownsContentNode else { return }
            videoNode.pause()
        }
        
        self.footerContentNode.shareMediaParameters = { [weak self] in
            guard let self, let playerStatusValue = self.playerStatusValue else {
                return nil
            }
            
            if playerStatusValue.duration >= 60.0 * 10.0 {
                var publicLinkPrefix: ShareControllerSubject.PublicLinkPrefix?
                if case let .message(message, _) = self.item?.contentInfo, message.id.namespace == Namespaces.Message.Cloud, let peer = message.peers[message.id.peerId] as? TelegramChannel, let username = peer.username ?? peer.usernames.first?.username {
                    let visibleString = "t.me/\(username)/\(message.id.id)"
                    publicLinkPrefix = ShareControllerSubject.PublicLinkPrefix(
                        visibleString: visibleString,
                        actualString: "https://\(visibleString)"
                    )
                }
                
                return ShareControllerSubject.MediaParameters(
                    startAtTimestamp: Int32(playerStatusValue.timestamp),
                    publicLinkPrefix: publicLinkPrefix
                )
            } else {
                return nil
            }
        }
        
        self.moreBarButton.addTarget(self, action: #selector(self.moreButtonPressed), forControlEvents: .touchUpInside)
        
        self.footerContentNode.interacting = { [weak self] value in
            self?.isInteractingPromise.set(value)
        }
                
        self.statusButtonNode.addSubnode(self.statusNode)
        self.statusButtonNode.addTarget(self, action: #selector(self.statusButtonPressed), forControlEvents: .touchUpInside)
        
        self.footerContentNode.playbackControl = { [weak self] in
            if let strongSelf = self {
                if strongSelf.isPaused, let video = strongSelf.videoNode {
                    strongSelf.nagramiXResumePlayback(video)
                    return
                }
                if !strongSelf.isPaused {
                    strongSelf.didPause = true
                    strongSelf.nagramiXSilentStart = nil
                }
                strongSelf.videoNode?.togglePlayPause()
            }
        }
        self.footerContentNode.seekBackward = { [weak self] delta in
            if let strongSelf = self, let videoNode = strongSelf.videoNode {
                let _ = (videoNode.status |> take(1)).start(next: { [weak videoNode] status in
                    if let strongVideoNode = videoNode, let timestamp = status?.timestamp {
                        strongVideoNode.seek(max(0.0, timestamp - delta))
                    }
                })
            }
        }
        self.footerContentNode.seekForward = { [weak self] delta in
            if let strongSelf = self, let videoNode = strongSelf.videoNode {
                let _ = (videoNode.status |> take(1)).start(next: { [weak videoNode] status in
                    if let strongVideoNode = videoNode, let timestamp = status?.timestamp, let duration = status?.duration {
                        let nextTimestamp = timestamp + delta
                        if nextTimestamp > duration {
                            strongVideoNode.seek(0.0)
                            strongVideoNode.play()
                        } else {
                            strongVideoNode.seek(min(duration, timestamp + delta))
                        }
                    }
                })
            }
        }
        
        self.footerContentNode.setPlayRate = { [weak self] rate in
            if let strongSelf = self, let videoNode = strongSelf.videoNode {
                videoNode.setBaseRate(rate)

                if let controller = strongSelf.galleryController() as? GalleryController {
                    controller.updateSharedPlaybackRate(rate)
                }
            }
        }
        
        self.footerContentNode.fetchControl = { [weak self] in
            guard let strongSelf = self, let fetchStatus = strongSelf.fetchStatus, let fetchControls = strongSelf.fetchControls else {
                return
            }
            switch fetchStatus {
                case .Fetching:
                    fetchControls.cancel()
                case .Remote, .Paused:
                    fetchControls.fetch()
                case .Local:
                    break
            }
        }

        self.footerContentNode.toggleFullscreen = { [weak self] in
            guard let strongSelf = self else {
                return
            }
            var toLandscape = false
            let size = strongSelf.bounds.size
            if size.width < size.height {
                toLandscape = true
            }
            strongSelf.updateControlsVisibility(!toLandscape)
            strongSelf.updateOrientation(toLandscape ? .landscapeRight : .portrait)
        }
        
        self.scrubbingFrameDisposable = (self.scrubbingFrame.get()
        |> deliverOnMainQueue).start(next: { [weak self] result in
            guard let strongSelf = self else {
                return
            }
            if let result = result, strongSelf.scrubbingFrames, let item = strongSelf.item {
                switch result {
                case .waitingForData:
                    strongSelf.footerContentNode.setFramePreviewImageIsLoading()
                case let .image(image):
                    strongSelf.footerContentNode.setFramePreviewImage(image: image, isSecret: item.isSecret)
                }
            } else {
                strongSelf.footerContentNode.setFramePreviewImage(image: nil, isSecret: false)
            }
        }).strict()
        
        self.alternativeDismiss = { [weak self] in
            guard let strongSelf = self, strongSelf.hasPictureInPicture else {
                return false
            }
            return strongSelf.nagramiXRequestPictureInPicture()
        }

        self.moreBarButton.contextAction = { [weak self] sourceNode, gesture in
            guard let self else {
                return
            }
            var adMessage: Message?
            if case let .message(message, _) = self.item?.contentInfo, let _ = message.adAttribute {
                adMessage = message
            }
            self.openMoreMenu(sourceView: self.moreBarButton.referenceNode.view, gesture: gesture, adMessage: adMessage, isSettings: false)
        }
        
        let shouldHideControlsSignal: Signal<Void, NoError> = combineLatest(self.isPlayingPromise.get(), self.isInteractingPromise.get(), self.controlsVisiblePromise.get(), self.isShowingContextMenuPromise.get(), self.isShowingSettingsMenuPromise.get(), self.isShowingAdMenuPromise.get(), self.hasExpandedCaptionPromise.get())
        |> mapToSignal { isPlaying, isInteracting, controlsVisible, isShowingContextMenu, isShowingSettingsMenu, isShowingAdMenu, hasExpandedCaptionPromise -> Signal<Void, NoError> in
            if isShowingContextMenu || isShowingSettingsMenu || isShowingAdMenu || hasExpandedCaptionPromise {
                return .complete()
            }
            if isPlaying && !isInteracting && controlsVisible {
                return .single(Void())
                |> delay(4.0, queue: Queue.mainQueue())
            } else {
                return .complete()
            }
        }

        self.hideControlsDisposable = (shouldHideControlsSignal
        |> deliverOnMainQueue).start(next: { [weak self] _ in
            if let strongSelf = self, !strongSelf.isAnimatingOut {
                strongSelf.updateControlsVisibility(false)
            }
        }).strict()
    }
    
    deinit {
        self.nagramiXYoutubeSubscription.dispose()
        self.nagramiXPiPEntryTimer?.invalidate()
        self.nagramiXSystemWebPiPDisposable.dispose()
        if let observer = self.nagramiXDidEnterBackgroundObserver { NotificationCenter.default.removeObserver(observer) }
        if let observer = self.nagramiXBackgroundPlaybackObserver {
            NotificationCenter.default.removeObserver(observer)
        }
        self.nagramiXBackgroundPlaybackVideoNode?.setNagramiXBackgroundPlayback(id: self.nagramiXBackgroundVideoId, active: false)
        self.context.sharedContext.mediaManager.setNagramiXBackgroundVideoPlayback(id: self.nagramiXBackgroundVideoId, active: false)
        self.context.sharedContext.mediaManager.setNagramiXVideoNowPlaying(id: self.nagramiXBackgroundVideoId, state: nil)
        self.nagramiXPiPRestoreTimer?.invalidate()
        self.nagramiXPiPSourceClipping?.restore()
        (self.nagramiXPiPSourceVideoNode?.decoration as? GalleryVideoDecoration)?.setNagramiXPiPTransitionActive(false)
        self.nagramiXPiPPresentationTimer?.invalidate()
        self.statusDisposable.dispose()
        self.moreButtonStateDisposable.dispose()
        self.mediaPlaybackStateDisposable.dispose()
        self.scrubbingFrameDisposable?.dispose()
        self.hideControlsDisposable?.dispose()
        self.automaticPictureInPictureDisposable?.dispose()
    }
    
    override func ready() -> Signal<Void, NoError> {
        return self._ready.get()
    }
    
    
    override func contentTapAction() -> Bool {
        if case let .message(message, _) = self.item?.contentInfo, let _ = message.adAttribute {
            self.item?.performAction(.ad(message.id))
            return true
        }
        return false
    }
    
    override func contentDoubleTapAction(location: CGPoint) -> Bool {
        if case let .message(message, _) = self.item?.contentInfo, let _ = message.adAttribute {
            self.item?.performAction(.ad(message.id))
            return true
        }
        
        if case let .playback(_, seekable) = self.footerContentNode.content, seekable {
            if location.x >= self.bounds.width * 0.3 {
                self.footerContentNode.seekForward?(15.0)
            } else {
                self.footerContentNode.seekBackward?(15.0)
            }
            return true
        }
        
        return false
    }
    
    override func screenFrameUpdated(_ frame: CGRect) {
        let center = frame.midX - self.frame.width / 2.0
        self.subnodeTransform = CATransform3DMakeTranslation(-center * 0.16, 0.0, 0.0)
    }
    
    override func containerLayoutUpdated(_ layout: ContainerViewLayout, navigationBarHeight: CGFloat, transition: ContainedViewLayoutTransition) {
        let screen = CGRect(origin: .zero, size: layout.size)
        var viewport = screen
        if self.nagramiXUsesWatchControls && self.areControlsVisible, let item = self.item {
            let safe = self.nagramiXYoutubeControlArea(layout, navigationBarHeight: navigationBarHeight)
            let mediaSize = item.content.dimensions.fitted(layout.size)
            viewport = Self.nagramiXWatchViewport(screen: screen, safe: safe, mediaSize: mediaSize)
        }
        super.containerLayoutUpdated(layout.withUpdatedSize(viewport.size), navigationBarHeight: navigationBarHeight, transition: transition)
        if viewport != screen && self.scrollNode.frame != viewport {
            transition.updateFrame(node: self.scrollNode, frame: viewport)
        }
        
        var dismiss = false
        if let (previousLayout, _) = self.validLayout, self.dismissOnOrientationChange, previousLayout.size.width > previousLayout.size.height && previousLayout.size.height == layout.size.width {
            dismiss = true
        }
        let hadLayout = self.validLayout != nil
        self.validLayout = (layout, navigationBarHeight)
        
        if !hadLayout {
            self.zoomableContent = zoomableContent
        }
        
        self.statusButtonNode.alpha = self.nagramiXUsesWatchControls ? 0.0 : 1.0
        let statusDiameter: CGFloat = 50.0
        let statusFrame = CGRect(origin: CGPoint(x: floor((layout.size.width - statusDiameter) / 2.0), y: floor((layout.size.height - statusDiameter) / 2.0)), size: CGSize(width: statusDiameter, height: statusDiameter))
        transition.updateFrame(node: self.statusButtonNode, frame: statusFrame)
        transition.updateFrame(node: self.statusNode, frame: CGRect(origin: CGPoint(), size: statusFrame.size))
        
        let hideControls = self.item?.hideControls ?? true
        
        var playbackControlsIsPlaying: Bool = false
        var playbackControlsIsSeekable: Bool = false
        var playbackControlsIsVisible: Bool = false
        if case let .playback(paused, seekable) = self.footerContentNode.content {
            playbackControlsIsVisible = true
            playbackControlsIsSeekable = seekable
            playbackControlsIsPlaying = !paused
        }
        if !self.controlsVisibility() || hideControls || self.nagramiXUsesWatchControls {
            playbackControlsIsVisible = false
        }
        
        let playbackControlsSize = self.playbackControls.update(
            transition: ComponentTransition(transition),
            component: AnyComponent(VideoPlaybackControlsComponent(
                layoutParams: VideoPlaybackControlsComponent.LayoutParams(
                    sideButtonSize: 64.0,
                    centerButtonSize: 92.0,
                    spacing: 30.0
                ),
                isVisible: playbackControlsIsVisible,
                isPlaying: playbackControlsIsPlaying,
                displaySeekControls: playbackControlsIsSeekable,
                togglePlayback: { [weak self] in
                    guard let self else {
                        return
                    }
                    self.footerContentNode.playbackControlPressed()
                },
                seek: { [weak self] isForward in
                    guard let self else {
                        return
                    }
                    if isForward {
                        self.footerContentNode.seekForward?(15.0)
                    } else {
                        self.footerContentNode.seekBackward?(15.0)
                    }
                },
                accessibilityStrings: self.presentationData.strings
            )),
            environment: {},
            containerSize: CGSize(width: 1000.0, height: 1000.0)
        )
        let playbackControlsFrame = CGRect(origin: CGPoint(x: floor((layout.size.width - playbackControlsSize.width) / 2.0), y: floor((layout.size.height - playbackControlsSize.height) / 2.0)), size: playbackControlsSize)
        if let playbackControlsView = self.playbackControls.view {
            if playbackControlsView.superview == nil {
                self.view.addSubview(playbackControlsView)
            }
            let transition = ComponentTransition(transition)
            transition.setFrame(view: playbackControlsView, frame: playbackControlsFrame)
        }

        
        
        self.nagramiXLayoutYoutubeFeedback(layout, navigationBarHeight: navigationBarHeight)
        if let pictureInPictureNode = self.pictureInPictureNode {
            if let item = self.item {
                var placeholderSize = item.content.dimensions.fitted(layout.size)
                placeholderSize.height += 2.0
                transition.updateFrame(node: pictureInPictureNode, frame: CGRect(origin: CGPoint(x: floor((layout.size.width - placeholderSize.width) / 2.0), y: floor((layout.size.height - placeholderSize.height) / 2.0)), size: placeholderSize))
                pictureInPictureNode.updateLayout(placeholderSize, transition: transition)
            }
        }
        
        if let activeEdgeRateState = self.activeEdgeRateState {
            var activeEdgeRateIndicatorTransition = transition
            let activeEdgeRateIndicator: ComponentView<Empty>
            if let current = self.activeEdgeRateIndicator {
                activeEdgeRateIndicator = current
            } else {
                activeEdgeRateIndicator = ComponentView()
                self.activeEdgeRateIndicator = activeEdgeRateIndicator
                activeEdgeRateIndicatorTransition = .immediate
            }
            
            let activeEdgeRateIndicatorSize = activeEdgeRateIndicator.update(
                transition: ComponentTransition(activeEdgeRateIndicatorTransition),
                component: AnyComponent(GalleryRateToastComponent(
                    rate: activeEdgeRateState.currentRate,
                    displayTooltip: self.presentationData.strings.Gallery_ToastVideoSpeedSwipe
                )),
                environment: {},
                containerSize: CGSize(width: layout.size.width - layout.safeInsets.left - layout.safeInsets.right, height: 100.0)
            )
            // Centered in the band between the side insets (the screen's center unless one is iPhone Duo's strip).
            let activeEdgeRateIndicatorFrame = CGRect(origin: CGPoint(x: layout.safeInsets.left + floor((layout.size.width - layout.safeInsets.left - layout.safeInsets.right - activeEdgeRateIndicatorSize.width) * 0.5), y: max(navigationBarHeight, layout.statusBarHeight ?? 0.0) + 8.0), size: activeEdgeRateIndicatorSize)
            if let activeEdgeRateIndicatorView = activeEdgeRateIndicator.view {
                if activeEdgeRateIndicatorView.superview == nil {
                    self.view.addSubview(activeEdgeRateIndicatorView)
                    transition.animateTransformScale(view: activeEdgeRateIndicatorView, from: 0.001)
                    if transition.isAnimated {
                        activeEdgeRateIndicatorView.layer.animateAlpha(from: 0.0, to: 1.0, duration: 0.2)
                    }
                }
                activeEdgeRateIndicatorTransition.updateFrame(view: activeEdgeRateIndicatorView, frame: activeEdgeRateIndicatorFrame)
            }
        } else if let activeEdgeRateIndicator = self.activeEdgeRateIndicator {
            self.activeEdgeRateIndicator = nil
            if let activeEdgeRateIndicatorView = activeEdgeRateIndicator.view {
                transition.updateAlpha(layer: activeEdgeRateIndicatorView.layer, alpha: 0.0, completion: { [weak activeEdgeRateIndicatorView] _ in
                    activeEdgeRateIndicatorView?.removeFromSuperview()
                })
                transition.updateTransformScale(layer: activeEdgeRateIndicatorView.layer, scale: 0.001)
            }
        }
                
        if dismiss {
            self.dismiss()
        }
    }

    func setupItem(_ item: UniversalVideoGalleryItem) {
        let changedContent = self.item?.content.id != item.content.id
        if changedContent {
            self.nagramiXFinishSystemWebPiP(stop: true)
            if self.nagramiXPiPVisualState.phase != .idle {
                self.nagramiXAbortPiPEntry()
            }
            self.nativePictureInPictureContent = nil
            self.initiallyActivated = false
            self.playOnContentOwnership = false
            self.playbackBeforePaging = nil
            self.playerStatusValue = nil
            var chapters = parseMediaPlayerChapters(item.caption)
            if chapters.isEmpty, let description = item.description {
                chapters = parseMediaPlayerChapters(description)
            }
            let scrubberView = ChatVideoGalleryItemScrubberView(chapters: chapters)
            self.scrubberView = scrubberView
            let accessibilityStrings = self.presentationData.strings
            scrubberView.accessibilityTitle = accessibilityStrings.VoiceOver_Gallery_PlaybackPosition
            scrubberView.accessibilityValueFormat = { position, duration in
                return accessibilityStrings.Items_NOfM(position, duration).string
            }
            scrubberView.seek = { [weak self] timecode in
                _ = self?.nagramiXPlaybackCommandId.modify { $0 &+ 1 }
                self?.videoNode?.seek(timecode)
            }
            scrubberView.updateScrubbing = { [weak self] timecode in
                guard let strongSelf = self else {
                    return
                }
                
                strongSelf.isInteractingPromise.set(timecode != nil)
                
                if let videoFramePreview = strongSelf.videoFramePreview {
                    if let timecode = timecode {
                        if !strongSelf.scrubbingFrames {
                            strongSelf.scrubbingFrames = true
                            strongSelf.scrubbingFrame.set(videoFramePreview.generatedFrames
                            |> map(Optional.init))
                        }
                        videoFramePreview.generateFrame(at: timecode)
                    } else {
                        strongSelf.isInteractingPromise.set(false)
                        strongSelf.scrubbingFrame.set(.single(nil))
                        videoFramePreview.cancelPendingFrames()
                        strongSelf.scrubbingFrames = false
                    }
                }
            }
            self.footerContentNode.scrubberView = scrubberView
            
            self.isPlaying = false
            self.isPlayingPromise.set(false)
            
            if item.hideControls {
                self.statusButtonNode.isHidden = true
            }
                        
            self.resetLivePhotoPlayback()
            // Поворот полноэкранного видео меняет layout, а не закрывает галерею.
            self.dismissOnOrientationChange = false
            self.isLivePhoto = false
            self.didAutoplayLivePhotoOnce = false
            self.isLivePhotoPlaybackActive = false
            
            var hasLinkedStickers = false
            if let content = item.content as? NativeVideoContent {
                hasLinkedStickers = content.fileReference.media.hasLinkedStickers
            } else if let content = item.content as? HLSVideoContent {
                hasLinkedStickers = content.fileReference.media.hasLinkedStickers
            }
            
            var disablePlayerControls = false
            var forceEnableUserInteraction = false
            var isAnimated = false
            var isEnhancedWebPlayer = false
            var isAdaptive = false
            if let content = item.content as? NativeVideoContent {
                isAnimated = content.fileReference.media.isAnimated
                self.videoFramePreview = MediaPlayerFramePreview(postbox: item.context.account.postbox, userLocation: content.userLocation, userContentType: .video, fileReference: content.fileReference)
                if case let .message(message, _) = item.contentInfo, let _ = message.effectiveMedia.first(where: { $0 is TelegramMediaImage }) {
                    self.isLivePhoto = true
                    disablePlayerControls = true
                    isAnimated = false
                }
            } else if let _ = item.content as? SystemVideoContent {
                self._title.set(.single(item.presentationData.strings.Message_Video))
            } else if let content = item.content as? WebEmbedVideoContent {
                let type = webEmbedType(content: content.webpageContent)
                switch type {
                    case .youtube:
                        isEnhancedWebPlayer = true
                        forceEnableUserInteraction = true
                        self.videoFramePreview = YoutubeEmbedFramePreview(context: item.context, content: content)
                    case .vimeo:
                        isEnhancedWebPlayer = true
                    case .iframe:
                        disablePlayerControls = true
                    default:
                        break
                }
            } else if let _ = item.content as? PlatformVideoContent {
                disablePlayerControls = true
            } else if let content = item.content as? HLSVideoContent {
                isAdaptive = true
                
                if let qualitySet = HLSQualitySet(baseFile: content.fileReference, codecConfiguration: HLSCodecConfiguration(isHardwareAv1Supported: false, isSoftwareAv1Supported: true)), let (quality, playlistFile) = qualitySet.playlistFiles.sorted(by: { $0.key < $1.key }).first, let dataFile = qualitySet.qualityFiles[quality] {
                    if !qualitySet.thumbnails.isEmpty {
                        var selectedThumbnails: (file: FileMediaReference, fileMap: FileMediaReference)?
                        let thumbnailQualities = qualitySet.thumbnails.keys.sorted()
                        for quality in thumbnailQualities.reversed() {
                            if quality <= 230 {
                                selectedThumbnails = qualitySet.thumbnails[quality]
                                break
                            }
                        }
                        if selectedThumbnails == nil, let quality = thumbnailQualities.last {
                            selectedThumbnails = qualitySet.thumbnails[quality]
                        }
                        
                        if let selectedThumbnails {
                            self.videoFramePreview = MediaPlayerFramePreviewHLSThumbnails(
                                postbox: item.context.account.postbox,
                                userLocation: content.userLocation,
                                userContentType: .video,
                                file: selectedThumbnails.file,
                                fileMap: selectedThumbnails.fileMap
                            )
                        }
                    } else {
                        var alternativeQualities: [(playlist: FileMediaReference, dataFile: FileMediaReference)] = []
                        for (otherQuality, otherPlaylistFile) in qualitySet.playlistFiles {
                            if otherQuality != quality, let otherDataFile = qualitySet.qualityFiles[otherQuality] {
                                alternativeQualities.append((otherPlaylistFile, dataFile: otherDataFile))
                            }
                        }
                        self.videoFramePreview = MediaPlayerFramePreviewHLS(
                            postbox: item.context.account.postbox,
                            userLocation: content.userLocation,
                            userContentType: .video,
                            playlistFile: playlistFile,
                            mainDataFile: dataFile,
                            alternativeQualities: alternativeQualities
                        )
                    }
                }
            }
            
            let _ = isAdaptive
               
            if let videoNode = self.videoNode {
                videoNode.canAttachContent = false
                videoNode.removeFromSupernode()
            }
            
            if isAnimated || disablePlayerControls {
                self.footerContentNode.scrubberView = nil
            }
            
            let mediaManager = item.context.sharedContext.mediaManager
            
            let videoNode = UniversalVideoNode(context: item.context, postbox: item.context.account.postbox, audioSession: mediaManager.audioSession, manager: mediaManager.universalVideoManager, decoration: GalleryVideoDecoration(), content: item.content, priority: .gallery, snapshotContentWhenGone: true)
            let videoScale: CGFloat
            if item.content is WebEmbedVideoContent {
                videoScale = 1.0
            } else {
                videoScale = 2.0
            }
            let videoSize = CGSize(width: item.content.dimensions.width * videoScale, height: item.content.dimensions.height * videoScale)
            let actualVideoSize = CGSize(width: item.content.dimensions.width, height: item.content.dimensions.height)
            videoNode.updateLayout(size: videoSize, actualSize: actualVideoSize, transition: .immediate)
            videoNode.ownsContentNodeUpdated = { [weak self, weak videoNode] value in
                if let strongSelf = self, strongSelf.videoNode === videoNode {
                    if value {
                        if let media = item.content as? NativeVideoContent, !media.fileReference.media.isInstantVideo {
                            videoNode?.setForceAudioToSpeaker(true)
                        }
                        strongSelf.nagramiXRestoreNativePictureInPicturePlaceholderIfOwned()
                    }
                    strongSelf.nagramiXBindYoutubePlayback()
                    strongSelf.updateDisplayPlaceholder(!value)
                    strongSelf.nagramiXTryFinishNativePiPRestore()
                    strongSelf.nagramiXUpdateBackgroundVideoPlayback()
                    
                    if value && strongSelf.playOnContentOwnership {
                        strongSelf.activateAsInitial()
                    }
                }
            }
            self.nagramiXSilentStart = nil
            self.nagramiXCompetingGallery = nil
            self.nagramiXObservedPlaying = false
            self.nagramiXAwaitingPause = false
            self.nagramiXPlaybackFinished = false
            _ = self.nagramiXPlaybackCommandId.modify { $0 &+ 1 }
            self.nagramiXHasPlayedCurrentVideo = false
            self.playerStatusValue = nil
            self.videoNode = videoNode
            self.videoNodeUserInteractionEnabled = disablePlayerControls || forceEnableUserInteraction
            videoNode.isUserInteractionEnabled = disablePlayerControls || forceEnableUserInteraction
            videoNode.backgroundColor = UIColor.black
            if item.fromPlayingVideo {
                videoNode.canAttachContent = false
            } else {
                self.updateDisplayPlaceholder()
            }
            
            scrubberView.setStatusSignal(videoNode.status |> map { value -> MediaPlayerStatus in
                if let value = value, !value.duration.isZero {
                    return value
                } else {
                    return MediaPlayerStatus(generationTimestamp: 0.0, duration: max(Double(item.content.duration), 0.01), dimensions: CGSize(), timestamp: 0.0, baseRate: 1.0, seekId: 0, status: .paused, soundEnabled: true)
                }
            })
            
            scrubberView.setBufferingStatusSignal(videoNode.bufferingStatus)
            
            self.requiresDownload = true
            var mediaFileStatus: Signal<MediaResourceStatus?, NoError> = .single(nil)
            
            var hintSeekable = false
            if let contentInfo = item.contentInfo, case let .message(message, _) = contentInfo {
                if message.paidContent == nil {
                    let throttledSignal = videoNode.status
                    |> mapToThrottled { next -> Signal<MediaPlayerStatus?, NoError> in
                        return .single(next) |> then(.complete() |> delay(0.5, queue: Queue.concurrentDefaultQueue()))
                    }
                    
                    self.mediaPlaybackStateDisposable.set((throttledSignal
                    |> deliverOnMainQueue).start(next: { [weak self] status in
                        guard let self else {
                            return
                        }

                        if let status {
                            self.maybeStorePlaybackStatus(status: status)
                        }
                    }))
                }
                
                var file: TelegramMediaFile?
                var isWebpage = false
                for m in message.effectiveMedia {
                    if let m = m as? TelegramMediaFile, m.isVideo {
                        file = m
                        break
                    } else if let m = m as? TelegramMediaWebpage, case let .Loaded(content) = m.content, let f = content.file, f.isVideo {
                        file = f
                        isWebpage = true
                        break
                    }
                }
                if let file = file {
                    for attribute in file.attributes {
                        if case let .Video(duration, _, _, _, _, _) = attribute, duration >= 30 {
                            hintSeekable = true
                            break
                        }
                    }
                    let status = messageMediaFileStatus(context: item.context, messageId: message.id, file: file)
                    if !isWebpage && message.adAttribute == nil && !NativeVideoContent.isHLSVideo(file: file) {
                        scrubberView.setFetchStatusSignal(status |> map(EngineMediaResource.FetchStatus.init), strings: self.presentationData.strings, decimalSeparator: self.presentationData.dateTimeFormat.decimalSeparator, fileSize: file.size)
                    }
                    
                    self.requiresDownload = !isMediaStreamable(message: EngineMessage(message), media: file)
                    mediaFileStatus = status |> map(Optional.init)
                    self.fetchControls = FetchControls(fetch: { [weak self] in
                        if let strongSelf = self {
                            strongSelf.fetchDisposable.set(messageMediaFileInteractiveFetched(context: item.context, message: message, file: file, userInitiated: true).start())
                        }
                    }, cancel: {
                        messageMediaFileCancelInteractiveFetch(context: item.context, messageId: message.id, file: file)
                    })
                }
            }

            self.moreButtonStateDisposable.set(combineLatest(queue: .mainQueue(),
                self.playbackRatePromise.get(),
                self.videoQualityPromise.get()
            ).start(next: { [weak self] playbackRate, videoQuality in
                guard let self else {
                    return
                }
                
                var rateString: String?
                if abs(playbackRate - 1.0) > 0.05 {
                    var stringValue = String(format: "%.1fx", playbackRate)
                    if stringValue.hasSuffix(".0x") {
                        stringValue = stringValue.replacingOccurrences(of: ".0x", with: "x")
                    }
                    rateString = stringValue
                }
                
                var qualityString: String?
                if case let .quality(quality) = videoQuality {
                    if quality <= 360 {
                        qualityString = self.presentationData.strings.Gallery_VideoSettings_IconQualityLow
                    } else if quality <= 480 {
                        qualityString = self.presentationData.strings.Gallery_VideoSettings_IconQualityMedium
                    } else if quality <= 720 {
                        qualityString = self.presentationData.strings.Gallery_VideoSettings_IconQualityHD
                    } else if quality <= 1080 {
                        qualityString = self.presentationData.strings.Gallery_VideoSettings_IconQualityFHD
                    } else {
                        qualityString = self.presentationData.strings.Gallery_VideoSettings_IconQualityQHD
                    }
                }

                if self.settingsButtonState != nil {
                    let settingsButtonState = ChatItemGalleryFooterContentNode.SettingsButtonState(
                        speed: rateString,
                        quality: qualityString
                    )
                    if self.settingsButtonState != settingsButtonState {
                        self.settingsButtonState = settingsButtonState
                        if let validLayout = self.validLayout {
                            if let contentInfo = item.contentInfo {
                                switch contentInfo {
                                    case let .message(message, mediaSubject):
                                    self.footerContentNode.setMessage(message, mediaSubject: mediaSubject, displayInfo: !item.displayInfoOnTop, peerIsCopyProtected: item.peerIsCopyProtected, displayPictureInPictureButton: self.hasPictureInPicture, settingsButtonState: self.settingsButtonState, displayStickersButton: self.displayStickersButton, animated: true)
                                    case let .webPage(webPage, media, _):
                                        self.footerContentNode.setWebPage(webPage, media: media)
                                }
                            }
                            
                            self.containerLayoutUpdated(validLayout.layout, navigationBarHeight: validLayout.navigationBarHeight, transition: .animated(duration: 0.4, curve: .spring))
                        }
                    }
                }
            }))
            
            self.statusDisposable.set((combineLatest(queue: .mainQueue(), videoNode.status, mediaFileStatus)
            |> deliverOnMainQueue).start(next: { [weak self, weak videoNode] value, fetchStatus in
                if let strongSelf = self, let videoNode, strongSelf.videoNode === videoNode {
                    strongSelf.playerStatusValue = value
                    strongSelf.nagramiXObservePlayback(value, node: videoNode)
                    strongSelf.nagramiXUpdateBackgroundVideoPlayback()
                    
                    var initialBuffering = false
                    var isPlaying = false
                    var isPaused = true
                    var seekable = hintSeekable
                    var hasStarted = strongSelf.hasStartedOnce
                    var displayProgress = true
                    if let value = value {
                        if value.timestamp > 0 {
                            hasStarted = true
                        }
                        
                        strongSelf.nagramiXApplyVideoDimensions(value.dimensions)
                        switch value.status {
                            case .playing:
                                isPaused = false
                                isPlaying = true
                                strongSelf.ignorePauseStatus = false
                            case let .buffering(_, whilePlaying, _, display):
                                displayProgress = display
                                initialBuffering = !whilePlaying
                                if item.content is HLSVideoContent && display {
                                    initialBuffering = true
                                }
                                isPaused = !whilePlaying
                                if strongSelf.isLivePhotoPlaybackActive {
                                    isPaused = false
                                }
                                var isStreaming = false
                                if let fetchStatus = strongSelf.fetchStatus {
                                    switch fetchStatus {
                                        case .Local:
                                            break
                                        default:
                                            isStreaming = true
                                    }
                                } else {
                                    switch fetchStatus {
                                        case .Local:
                                            break
                                        default:
                                            isStreaming = true
                                    }
                                }
                                if let content = item.content as? NativeVideoContent, !isStreaming {
                                    initialBuffering = false
                                    if !content.enableSound {
                                        isPaused = false
                                    }
                                }
                            default:
                                if let content = item.content as? NativeVideoContent, !content.streamVideo.enabled {
                                    if !content.enableSound {
                                        isPaused = false
                                    }
                                } else if strongSelf.actionAtEnd == .stop {
                                    if strongSelf.isPlaying {
                                        strongSelf.isPlayingPromise.set(false)
                                        strongSelf.isPlaying = false
                                        if strongSelf.isCentral == true {
                                            if !item.isSecret && !strongSelf.playOnDismiss {
                                                strongSelf.updateControlsVisibility(true)
                                            }
                                        }
                                    }
                                }
                        }
                        if !value.duration.isZero {
                            seekable = value.duration >= 30.0
                        }
                    }
                    
                    strongSelf.hasStartedOnce = hasStarted
                    
                    if !disablePlayerControls && strongSelf.isCentral == true && isPlaying {
                        strongSelf.isPlayingPromise.set(true)
                        strongSelf.isPlaying = true
                    } else if !isPlaying {
                        strongSelf.isPlayingPromise.set(false)
                        strongSelf.isPlaying = false
                    }
                    
                    var fetching = false
                    if initialBuffering {
                        if displayProgress {
                            strongSelf.statusNode.transitionToState(.progress(color: .white, lineWidth: nil, value: nil, cancelEnabled: false, animateRotation: true), animated: false, completion: {})
                        } else {
                            strongSelf.statusNode.transitionToState(.none, animated: false, completion: {})
                        }
                    } else {
                        var state: RadialStatusNodeState = .play(.white)
                        
                        if let fetchStatus = fetchStatus {
                            if strongSelf.requiresDownload {
                                switch fetchStatus {
                                    case .Remote:
                                        state = .download(.white)
                                    case let .Fetching(_, progress):
                                        if !isPlaying {
                                            fetching = true
                                            isPaused = true
                                        }
                                        state = .progress(color: .white, lineWidth: nil, value: CGFloat(progress), cancelEnabled: true, animateRotation: true)
                                    default:
                                        break
                                }
                            }
                        }
                        strongSelf.statusNode.transitionToState(state, animated: false, completion: {})
                    }
                    
                    strongSelf.isPaused = isPaused
                    strongSelf.fetchStatus = fetchStatus
                    
                    if !item.hideControls {
                        strongSelf.statusNodeShouldBeHidden = strongSelf.ignorePauseStatus || (!initialBuffering && (strongSelf.didPause || !isPaused) && !fetching)
                        strongSelf.statusButtonNode.isHidden = strongSelf.hideStatusNodeUntilCentrality || strongSelf.statusNodeShouldBeHidden
                    }
                    
                    let footerContent: ChatItemGalleryFooterContent
                    if isAnimated || disablePlayerControls {
                        footerContent = .info
                    } else if isPaused && !strongSelf.ignorePauseStatus && strongSelf.isCentral == true {
                        if hasStarted || strongSelf.didPause {
                            footerContent = .playback(paused: true, seekable: seekable)
                        } else if let fetchStatus = fetchStatus, !strongSelf.requiresDownload {
                            if item.content is HLSVideoContent {
                                footerContent = .playback(paused: true, seekable: seekable)
                            } else {
                                footerContent = .fetch(status: EngineMediaResource.FetchStatus(fetchStatus), seekable: seekable)
                            }
                        } else {
                            footerContent = .info
                        }
                    } else {
                        footerContent = .playback(paused: false, seekable: seekable)
                    }
                    
                    if strongSelf.footerContentNode.content != footerContent {
                        strongSelf.footerContentNode.content = footerContent
                        
                        if let validLayout = strongSelf.validLayout {
                            strongSelf.containerLayoutUpdated(validLayout.layout, navigationBarHeight: validLayout.navigationBarHeight, transition: .animated(duration: 0.2, curve: .easeInOut))
                        }
                    }
                }
            }))
            
            self.zoomableContent = (videoSize, videoNode)
            
            
            if case let .message(message, _) = item.contentInfo, let content = item.content as? NativeVideoContent, let image = message.effectiveMedia.first(where: { $0 is TelegramMediaImage }), let imageReference = content.fileReference.abstract.withUpdatedMedia(image).concrete(TelegramMediaImage.self) {
                let imageNode = TransformImageNode()
                imageNode.alpha = 1.0
                imageNode.isUserInteractionEnabled = false
                imageNode.setSignal(chatMessagePhoto(postbox: context.account.postbox, userLocation: content.userLocation, photoReference: imageReference, synchronousLoad: true, highQuality: true))
                imageNode.frame = CGRect(origin: .zero, size: videoSize)
                let imageLayout = imageNode.asyncLayout()
                let arguments = TransformImageArguments(corners: ImageCorners(), imageSize: videoSize, boundingSize: videoSize, intrinsicInsets: UIEdgeInsets(), resizeMode: .aspectFill, emptyColor: .clear, custom: nil)
                let apply = imageLayout(arguments)
                apply()
                
                videoNode.addSubnode(imageNode)
                self.imageNode = imageNode
            }
            
            var hasSettingsButton = false
                        
            var barButtonItems: [UIBarButtonItem] = []
            if hasLinkedStickers {
                self.displayStickersButton = true
            }
            
            if let contentInfo = item.contentInfo, case let .message(message, mediaSubject) = contentInfo {
                var hasMoreButton = false
                var file: TelegramMediaFile?
                for m in message.media {
                    if let _ = m as? TelegramMediaImage {
                        hasMoreButton = true
                    } else if let m = m as? TelegramMediaFile, m.isVideo {
                        file = m
                        break
                    } else if let m = m as? TelegramMediaWebpage, case let .Loaded(content) = m.content, let f = content.file, f.isVideo {
                        file = f
                        break
                    } else if let paidContent = m as? TelegramMediaPaidContent {
                        var mediaIndex: Int = 0
                        if case let .paidMediaIndex(index) = mediaSubject {
                            mediaIndex = index
                        }
                        let media = paidContent.extendedMedia[mediaIndex]
                        if case let .full(fullMedia) = media, let m = fullMedia as? TelegramMediaFile {
                            file = m
                        }
                        break
                    } else if let poll = m as? TelegramMediaPoll {
                        switch mediaSubject {
                        case .pollDescription:
                            if let f = poll.attachedMedia as? TelegramMediaFile {
                                file = f
                            }
                        case let .pollOption(opaqueIdentifier):
                            if let f = poll.options.first(where: { $0.opaqueIdentifier == opaqueIdentifier })?.media as? TelegramMediaFile {
                                file = f
                            }
                        case .pollSolution:
                            if let f = poll.results.solution?.media as? TelegramMediaFile {
                                file = f
                            }
                        default:
                            break
                        }
                    }
                }

                if isEnhancedWebPlayer {
                    hasMoreButton = true
                } else if let file = file, !file.isAnimated {
                    hasMoreButton = true
                }
                
                if let _ = message.paidContent, message.id.namespace == Namespaces.Message.Local {
                    hasMoreButton = false
                }
                
                if let _ = message.adAttribute {
                    hasMoreButton = true
                }
                
                if !isAnimated && !disablePlayerControls {
                    hasSettingsButton = true
                }
                
                if hasMoreButton {
                    let moreMenuItem = UIBarButtonItem(customDisplayNode: self.moreBarButton)!
                    moreMenuItem.accessibilityLabel = self.presentationData.strings.Common_More
                    barButtonItems.append(moreMenuItem)
                }
            }

            if hasSettingsButton {
                self.settingsButtonState = ChatItemGalleryFooterContentNode.SettingsButtonState(
                    speed: nil,
                    quality: nil
                )
            }
            self.nagramiXOtherBarButtons = barButtonItems
        
            videoNode.playbackCompleted = { [weak self, weak videoNode] in
                let command = self?.nagramiXPlaybackCommandId.with { $0 }
                Queue.mainQueue().async {
                    guard let self, let videoNode, self.videoNode === videoNode,
                          self.nagramiXPlaybackCommandId.with({ $0 }) == command else { return }
                    item.playbackCompleted()
                    guard !isAnimated else { return }
                    if self.isLivePhoto {
                        if self.isLivePhotoPlaybackActive {
                            videoNode.playOnceWithSound(playAndRecord: false, actionAtEnd: .loop)
                        } else {
                            self.setLivePhotoVideoVisible(false, animated: true)
                            if self.isCentral == true {
                                self.isPlayingPromise.set(false)
                                self.isPlaying = false
                            }
                        }
                    } else {
                        self.nagramiXFinishPlayback(videoNode)
                    }
                }
            }

            self._ready.set(videoNode.ready)
        }
        
        self.item = item
        if changedContent { self.nagramiXBindYoutubePlayback() }
        if changedContent && self.isCentral == true && self.shouldAutoplayOnCentrality() {
            self.activateAsInitial()
        }
        self.nagramiXRefreshPiPControls()

        if let _ = item.content as? NativeVideoContent {
            self.playbackRate = item.playbackRate()
        } else if let _ = item.content as? HLSVideoContent {
            self.playbackRate = item.playbackRate()
        } else if let _ = item.content as? WebEmbedVideoContent {
            self.playbackRate = item.playbackRate()
        }

        self.playbackRatePromise.set(self.playbackRate ?? 1.0)
        self.videoQualityPromise.set(self.videoQuality)
        
        var isAd = false
        if let contentInfo = item.contentInfo {
            switch contentInfo {
                case let .message(message, mediaSubject):
                    isAd = message.adAttribute != nil
                    self.footerContentNode.setMessage(message, mediaSubject: mediaSubject, displayInfo: !item.displayInfoOnTop, peerIsCopyProtected: item.peerIsCopyProtected, displayPictureInPictureButton: self.hasPictureInPicture, settingsButtonState: self.settingsButtonState, displayStickersButton: self.displayStickersButton)
                case let .webPage(webPage, media, _):
                    self.footerContentNode.setWebPage(webPage, media: media)
            }
        }
        self.footerContentNode.setup(origin: item.originData, caption: item.caption, isAd: isAd)
        
        if let contentInfo = item.contentInfo, case let .message(message, _) = contentInfo {
            self.overlayContentNode.performAction = { [weak self] action in
                guard let self, let item = self.item else {
                    return
                }
                if case .url = action {
                    self.pictureInPictureButtonPressed()
                    Queue.mainQueue().after(0.3) {
                        item.performAction(action)
                    }
                } else {
                    item.performAction(action)
                }
            }
            self.overlayContentNode.presentPremiumDemo = { [weak self] in
                self?.presentPremiumDemo()
            }
            self.overlayContentNode.openMoreMenu = { [weak self] sourceView, adMessage in
                self?.openMoreMenu(sourceView: sourceView, gesture: nil, adMessage: adMessage, isSettings: false, actionsOnTop: true)
            }
            self.overlayContentNode.setMessage(context: item.context, message: message)
        }
        
        var title: String?
        if let indexData = item.indexData {
            title = self.presentationData.strings.Items_NOfM("\(indexData.position + 1)", "\(indexData.totalCount)").string
        } else if case let .message(message, _) = item.contentInfo, let _ = message.adAttribute {
            title = self.presentationData.strings.Gallery_Ad
        }
        
        if case let .message(message, _) = item.contentInfo {
            self._titleContent.set(.single(GalleryTitleView.Content(message: EngineMessage(message), title: title, action: message.adAttribute == nil ? { [weak self] in
                guard let self else {
                    return
                }
                guard let controller = self.galleryController() as? GalleryController else {
                    return
                }
                controller.dismissAndNavigateToMessageContext(message: message)
            } : nil)))
        }
        
        self.updateLivePhotoButton()
    }
    
    func nagramiXMakePiPPreviewPoster() -> ASDisplayNode? {
        guard let controller = self.activePictureInPictureController ?? self.galleryController() else { return nil }
        if self.nagramiXPiPVisualState.phase == .restoring {
            let backdrop = ASDisplayNode()
            backdrop.isUserInteractionEnabled = false
            backdrop.backgroundColor = .black
            backdrop.frame = controller.view.bounds
            return backdrop
        }
        guard let item = self.item, let videoNode = self.videoNode else { return nil }
        let decoded = self.nagramiXPiPDeferredDimensions ?? self.playerStatusValue?.dimensions ?? item.content.dimensions
        let dimensions = NagramiXPiPVideoGeometry.isValid(decoded) ? decoded : item.content.dimensions
        let frame = videoNode.view.convert(videoNode.bounds, to: controller.view)
        guard NagramiXPiPVideoGeometry.isValid(frame.size), frame.minX.isFinite, frame.minY.isFinite else { return nil }
        let poster = UniversalVideoGalleryItemPictureInPictureNode(item: item, imageSize: dimensions)
        poster.backgroundColor = .black
        poster.frame = frame
        poster.updateLayout(frame.size, transition: .immediate)
        return poster
    }

    override func controlsVisibilityUpdated(isVisible: Bool, animated: Bool) {
        self.areControlsVisible = isVisible
        self.controlsVisiblePromise.set(isVisible)
        
        self.videoNode?.isUserInteractionEnabled = self.nagramiXUsesWatchControls || (isVisible && self.videoNodeUserInteractionEnabled)
        self.videoNode?.notifyPlaybackControlsHidden(!isVisible)
        
        if let validLayout = self.validLayout {
            self.containerLayoutUpdated(validLayout.layout, navigationBarHeight: validLayout.navigationBarHeight, transition: animated ? .animated(duration: 0.2, curve: .easeInOut) : .immediate)
        }
    }
    

    

    
    @discardableResult
    private func nagramiXBeginNativePiPVisualTransition() -> Bool {
        if self.nagramiXPiPVisualState.phase != .idle && self.nagramiXPiPVisualState.phase != .waiting {
            return self.nagramiXPiPVisualState.phase == .starting
        }
        guard let videoNode = self.videoNode, videoNode.ownsContentNode,
              let controller = self.galleryController(), let gallery = controller.nagramiXPiPGalleryNode else { return false }
        let embedded = nagramiXUsesEmbeddedPictureInPicture(self.item)
        let layer = videoNode.getVideoLayer()
        guard embedded || layer != nil else { return false }
        controller.view.layoutIfNeeded()
        guard NagramiXPiPVideoGeometry.isValid(videoNode.bounds.size) else { return false }
        guard gallery.nagramiXPrepareNativePiPBackdrop() else { return false }
        (videoNode.decoration as? GalleryVideoDecoration)?.setNagramiXPiPTransitionActive(true)
        self.nagramiXPiPSourceClipping = NagramiXNativePiPSourceClipping(source: layer ?? videoNode.layer, root: controller.view.layer)
        self.nagramiXPiPVisualState.begin()
        self.nagramiXPiPSourceVideoNode = videoNode
        self.nagramiXPiPSourceLayer = layer
        self.nagramiXPiPOriginalVideoBackground = videoNode.backgroundColor
        // AVKit supplies one continuous outline for all four corners. An
        // opaque source rectangle must not remain behind that outline.
        videoNode.backgroundColor = .clear
        self.nagramiXSetNativePictureInPicturePlaceholderSuppressed(true)
        return true
    }

    private func nagramiXFinishNativePiPVisualTransition(animated: Bool) {
        self.nagramiXRetiringPiP = false
        if self.nagramiXPiPHandoffStarted && !self.nagramiXPiPHandoffCompleted {
            if self.nagramiXPiPVisualState.phase == .active {
                // Closing PiP during the native fade must still remove the
                // gallery once, even if DidStop precedes animation completion.
                self.nagramiXPiPHandoffCompleted = true
                self.completeCustomDismiss(true)
            } else if self.nagramiXPiPVisualState.phase == .starting {
                let controller = self.activePictureInPictureController ?? self.galleryController()
                controller?.view.layer.removeAnimation(forKey: "opacity")
                controller?.view.alpha = 1.0
            }
        }
        self.nagramiXCancelPiPEntryTimer()
        self.nagramiXPiPPresentationTimer?.invalidate()
        self.nagramiXPiPPresentationTimer = nil
        self.nagramiXPiPPresentationAcknowledgement?.finish(false)
        self.nagramiXPiPPresentationAcknowledgement = nil
        self.nagramiXPiPRestoreTimer?.invalidate()
        self.nagramiXPiPRestoreTimer = nil
        self.nagramiXPiPRevealScheduled = false
        self.nagramiXPiPHandoffStarted = false
        self.nagramiXPiPHandoffFadeFinished = false
        self.nagramiXPiPHandoffCompleted = false
        self.nagramiXPiPSourceClipping?.restore()
        self.nagramiXPiPSourceClipping = nil
        (self.nagramiXPiPSourceVideoNode?.decoration as? GalleryVideoDecoration)?.setNagramiXPiPTransitionActive(false)
        if let source = self.nagramiXPiPSourceVideoNode, source === self.videoNode {
            source.backgroundColor = self.nagramiXPiPOriginalVideoBackground
        }
        self.nagramiXPiPSourceVideoNode = nil
        self.nagramiXPiPSourceLayer = nil
        self.nagramiXPiPOriginalVideoBackground = nil
        self.nagramiXPiPVisualState.cancel()
        if let dimensions = self.nagramiXPiPDeferredDimensions {
            self.nagramiXPiPDeferredDimensions = nil
            self.nagramiXApplyVideoDimensions(dimensions)
        }
        self.galleryController()?.nagramiXPiPGalleryNode?.nagramiXFinishNativePiPBackdrop(owner: self, animated: animated)
        self.nagramiXRestoreNativePictureInPicturePlaceholderIfOwned()
    }

    private func nagramiXAwaitNativePiPPresentation(controller: ViewController, generation: Int,
        completion: @escaping (Bool) -> Void) -> () -> Void {
        self.nagramiXPiPPresentationTimer?.invalidate()
        self.nagramiXPiPPresentationAcknowledgement?.finish(false)
        let acknowledgement = NagramiXNativePiPPresentationAcknowledgement(completion)
        self.nagramiXPiPPresentationAcknowledgement = acknowledgement
        let deadline = CACurrentMediaTime() + 2.0
        let check = { [weak self, weak controller, weak acknowledgement] in
            guard let acknowledgement else { return }
            guard let self, let controller,
                  self.nagramiXPiPPresentationAcknowledgement === acknowledgement else {
                acknowledgement.finish(false)
                return
            }
            var current = generation == self.nagramiXPiPHandoffGeneration
                && self.nagramiXPiPVisualState.phase == .restoring
            var attached = controller.view.window != nil && !controller.view.bounds.isEmpty
            if current && attached {
                controller.view.layoutIfNeeded()
                current = generation == self.nagramiXPiPHandoffGeneration
                    && self.nagramiXPiPVisualState.phase == .restoring
                attached = controller.view.window != nil && !controller.view.bounds.isEmpty
            }
            if !current || attached || CACurrentMediaTime() >= deadline {
                self.nagramiXPiPPresentationTimer?.invalidate()
                self.nagramiXPiPPresentationTimer = nil
                self.nagramiXPiPPresentationAcknowledgement = nil
                acknowledgement.finish(current && attached)
            }
        }
        // WindowContent's root-navigation path drops present(completion:).
        // Attachment monitoring must exist before presentation, independently.
        let timer = SwiftSignalKit.Timer(timeout: 1.0 / 60.0, repeat: true, completion: check, queue: Queue.mainQueue())
        self.nagramiXPiPPresentationTimer = timer
        timer.start()
        return check
    }

    private func nagramiXCanUsePiPSourceLayer(_ layer: AVSampleBufferDisplayLayer) -> Bool {
        guard layer.status == .rendering, !layer.requiresFlushToResumeDecoding else { return false }
        if #available(iOS 17.4, *) { return layer.isReadyForDisplay }
        return true
    }

    private func nagramiXNativePiPRendererReady() -> Bool {
        if self.nagramiXWebPiPTransitionStarted { return self.nagramiXPiPVisualState.hasStopped }
        guard let layer = self.videoNode?.getVideoLayer(), layer === self.nagramiXPiPSourceLayer else { return false }
        return self.nagramiXCanUsePiPSourceLayer(layer)
    }

    private func nagramiXTryFinishNativePiPRestore() {
        guard self.nagramiXPiPVisualState.phase == .restoring else { return }
        if self.nagramiXPiPVisualState.presentationComplete && self.nagramiXPiPVisualState.hasStopped {
            // A horizontal swipe can select another item before AVKit or WebKit finishes restoring.
            // Release the old transition without dismissing the newly selected page on timeout.
            if let central = self.galleryController()?.nagramiXPiPGalleryNode?.pager.centralItemNode(), central !== self {
                if self.nagramiXWebPiPTransitionStarted { self.nagramiXFinishSystemWebPiP(stop: false) }
                else { self.nagramiXFinishNativePiPVisualTransition(animated: false) }
                return
            }
            (self.nagramiXPiPSourceVideoNode?.decoration as? GalleryVideoDecoration)?.setNagramiXPiPTransitionActive(false)
            if let dimensions = self.nagramiXPiPDeferredDimensions {
                self.nagramiXPiPDeferredDimensions = nil
                self.nagramiXApplyVideoDimensions(dimensions, afterPiPStop: true)
            }
        }
        let sourceMatches = self.videoNode != nil && self.videoNode === self.nagramiXPiPSourceVideoNode
        let hasWindow = self.videoNode?.view.window != nil && self.videoNode?.bounds.isEmpty == false
        if self.nagramiXPiPVisualState.canReveal(sourceMatches: sourceMatches,
            ownsContent: self.videoNode?.ownsContentNode == true, hasWindow: hasWindow,
            rendererReady: self.nagramiXNativePiPRendererReady()) {
            guard !self.nagramiXPiPRevealScheduled else { return }
            self.nagramiXPiPRevealScheduled = true
            let generation = self.nagramiXPiPHandoffGeneration
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.0 / 60.0) { [weak self] in
                guard let self, generation == self.nagramiXPiPHandoffGeneration else { return }
                self.nagramiXPiPRevealScheduled = false
                guard self.nagramiXPiPVisualState.canReveal(
                    sourceMatches: self.videoNode != nil && self.videoNode === self.nagramiXPiPSourceVideoNode,
                    ownsContent: self.videoNode?.ownsContentNode == true,
                    hasWindow: self.videoNode?.view.window != nil && self.videoNode?.bounds.isEmpty == false,
                    rendererReady: self.nagramiXNativePiPRendererReady()) else { return }
                if self.nagramiXWebPiPTransitionStarted { self.nagramiXFinishSystemWebPiP(stop: false) }
                else { self.nagramiXFinishNativePiPVisualTransition(animated: true) }
            }
        } else if self.nagramiXPiPVisualState.presentationComplete && self.nagramiXPiPVisualState.hasStopped
            && CACurrentMediaTime() >= self.nagramiXPiPRestoreDeadline {
            // A failed renderer must not strand a frozen, non-interactive veil.
            // Return to the actual chat instead of exposing a technical surface.
            self.galleryController()?.view.alpha = 0.0
            self.completeCustomDismiss(true)
            if self.nagramiXWebPiPTransitionStarted { self.nagramiXFinishSystemWebPiP(stop: true) }
            else { self.nagramiXFinishNativePiPVisualTransition(animated: false) }
        }
    }

    // Ownership can temporarily leave the gallery during native PiP. Keep
    // its existing frame snapshot instead of exposing the technical PiP card.
    fileprivate func nagramiXSetNativePictureInPicturePlaceholderSuppressed(_ suppressed: Bool) {
        self.disablePictureInPicturePlaceholder = suppressed
        self.updateDisplayPlaceholder()
    }

    fileprivate func nagramiXRestoreNativePictureInPicturePlaceholderIfOwned() {
        guard self.nagramiXPiPVisualState.phase == .idle,
              self.videoNode?.ownsContentNode == true else { return }
        if #available(iOS 15.0, *),
           let content = self.nativePictureInPictureContent as? NativePictureInPictureContentImpl,
           content.isStartingOrActive { return }
        self.nagramiXSetNativePictureInPicturePlaceholderSuppressed(false)
    }

    private func updateDisplayPlaceholder() {
        self.updateDisplayPlaceholder(!(self.videoNode?.ownsContentNode ?? true))
    }
    
    private func updateDisplayPlaceholder(_ displayPlaceholder: Bool) {
        if displayPlaceholder && !self.disablePictureInPicturePlaceholder && self.nagramiXPiPVisualState.phase == .idle {
            if self.pictureInPictureNode == nil, let item = self.item {
                let pictureInPictureNode = UniversalVideoGalleryItemPictureInPictureNode(item: item)
                pictureInPictureNode.isUserInteractionEnabled = false
                self.pictureInPictureNode = pictureInPictureNode
                self.insertSubnode(pictureInPictureNode, aboveSubnode: self.scrollNode)
                if let validLayout = self.validLayout {
                    if let item = self.item {
                        var placeholderSize = item.content.dimensions.fitted(validLayout.0.size)
                        placeholderSize.height += 2.0
                        pictureInPictureNode.frame = CGRect(origin: CGPoint(x: floor((validLayout.0.size.width - placeholderSize.width) / 2.0), y: floorToScreenPixels((validLayout.0.size.height - placeholderSize.height) / 2.0)), size: placeholderSize)
                        pictureInPictureNode.updateLayout(placeholderSize, transition: .immediate)
                    }
                }
            }
        } else if let pictureInPictureNode = self.pictureInPictureNode {
            self.pictureInPictureNode = nil
            pictureInPictureNode.removeFromSupernode()
            if self.nagramiXPiPVisualState.phase == .idle {
                self.videoNode?.backgroundColor = .black
            }
        }

        self.pictureInPictureButton?.isEnabled = self.pictureInPictureNode == nil
    }
    
    private func shouldAutoplayOnCentrality() -> Bool {
        if let item = self.item, let content = item.content as? NativeVideoContent {
            if content.fileReference.media.isAnimated {
                return true
            }
            var isLocal = false
            if let fetchStatus = self.fetchStatus, case .Local = fetchStatus {
                isLocal = true
            }
            var isStreamable = false
            if let contentInfo = item.contentInfo, case let .message(message, _) = contentInfo {
                isStreamable = isMediaStreamable(message: EngineMessage(message), media: content.fileReference.media)
            } else {
                isStreamable = isMediaStreamable(media: content.fileReference.media)
            }
            if isLocal || isStreamable {
                return true
            }
        } else if let item = self.item, let _ = item.content as? HLSVideoContent {
            return true
        } else if let item = self.item, let _ = item.content as? PlatformVideoContent {
            return true
        }
        if let content = self.item?.content as? WebEmbedVideoContent, case .youtube = webEmbedType(content: content.webpageContent) {
            return true
        }
        return false
    }
    
    private func playLivePhotoAutoplayIfNeeded(videoNode: UniversalVideoNode) -> Bool {
        guard self.isLivePhoto, !self.didAutoplayLivePhotoOnce else {
            return false
        }
        self.didAutoplayLivePhotoOnce = true
        self.setLivePhotoVideoVisible(true, animated: true)
        videoNode.continuePlayingWithoutSound(actionAtEnd: .stop)
        return true
    }
    
    private func setLivePhotoVideoVisible(_ isVisible: Bool, animated: Bool) {
        guard let imageNode = self.imageNode else {
            return
        }
        let targetAlpha: CGFloat = isVisible ? 0.0 : 1.0
        guard imageNode.alpha != targetAlpha else {
            return
        }
        
        let previousAlpha = imageNode.alpha
        imageNode.layer.removeAnimation(forKey: "opacity")
        imageNode.alpha = targetAlpha
        if animated {
            imageNode.layer.animateAlpha(from: previousAlpha, to: targetAlpha, duration: 0.2)
        }
    }
    
    private func updateLivePhotoPlayback(isActive: Bool, animated: Bool) {
        guard self.isLivePhoto, self.isLivePhotoPlaybackActive != isActive, let videoNode = self.videoNode else {
            return
        }
    
        self.isLivePhotoPlaybackActive = isActive
        self.updateLivePhotoButton()
        if isActive {
            self.setLivePhotoVideoVisible(true, animated: animated)
            videoNode.seek(0.0)
            videoNode.playOnceWithSound(playAndRecord: false, actionAtEnd: .loop)
        } else {
            videoNode.pause()
            videoNode.seek(0.0)
            self.setLivePhotoVideoVisible(false, animated: animated)
        }
        
        if let validLayout = self.validLayout {
            self.containerLayoutUpdated(validLayout.layout, navigationBarHeight: validLayout.navigationBarHeight, transition: animated ? .animated(duration: 0.2, curve: .easeInOut) : .immediate)
        }
    }

    private func resetLivePhotoPlayback() {
        self.updateLivePhotoPlayback(isActive: false, animated: false)
    }
    
    private func updateLivePhotoButton() {
        self.overlayContentNode.setLivePhotoButton(context: self.context, isVisible: self.isLivePhoto, isPlaying: self.isLivePhotoPlaybackActive, pressed: { [weak self] in
            guard let self else {
                return
            }
            self.updateLivePhotoPlayback(isActive: !self.isLivePhotoPlaybackActive, animated: true)
        })
    }

    override func centralityUpdated(isCentral: Bool) {
        if !isCentral, self.nagramiXPiPVisualState.phase == .waiting || self.nagramiXPiPVisualState.phase == .starting {
            self.nagramiXAbortPiPEntry()
        }
        if !isCentral, self.nagramiXSystemWebPiPWasRestored,
           let central = self.galleryController()?.nagramiXPiPGalleryNode?.pager.centralItemNode(), central !== self {
            self.nagramiXFinishSystemWebPiP(stop: true)
        }
        if self.nagramiXWebPiPTransitionStarted {
            if self.nagramiXWebPiPHasStarted { return }
            if !isCentral { self.nagramiXFinishSystemWebPiP(stop: true) }
        }
        if !isCentral { self.nagramiXSilentStart = nil }
        super.centralityUpdated(isCentral: isCentral)
        
        if self.isCentral != isCentral {
            self.isCentral = isCentral
            self.nagramiXUpdateBackgroundVideoPlayback()
            
            if let videoNode = self.videoNode {
                if isCentral {
                    self.hideStatusNodeUntilCentrality = false
                    self.statusButtonNode.isHidden = self.hideStatusNodeUntilCentrality || self.statusNodeShouldBeHidden
                    if self.shouldAutoplayOnCentrality() || self.playbackBeforePaging != nil {
                        self.activateAsInitial()
                    }
                } else {
                    self.playOnContentOwnership = false
                    if self.initiallyActivated, videoNode.ownsContentNode, self.nagramiXPiPVisualState.phase == .idle,
                       let status = self.playerStatusValue, status.timestamp.isFinite {
                        let playing: Bool
                        switch status.status {
                        case .playing: playing = true
                        case let .buffering(_, whilePlaying, _, _): playing = whilePlaying
                        case .paused: playing = false
                        }
                        self.playbackBeforePaging = (max(0, status.timestamp), playing)
                    }
                    self.resetLivePhotoPlayback()
                    self.isPlayingPromise.set(false)
                    self.isPlaying = false
                    
                    self.dismissOnOrientationChange = false
                    if videoNode.ownsContentNode && self.nagramiXPiPVisualState.phase == .idle {
                        videoNode.pause()
                    }
                }
            }
            
            if #available(iOS 15.0, *) {
                if let nativePictureInPictureContent = self.nativePictureInPictureContent as? NativePictureInPictureContentImpl {
                    nativePictureInPictureContent.updateIsCentral(isCentral: isCentral)
                }
            }
        }
    }
    
    override func visibilityUpdated(isVisible: Bool) {
        if self.nagramiXWebPiPTransitionStarted {
            if self.nagramiXWebPiPHasStarted { return }
            if !isVisible && self.isCentral != true { self.nagramiXFinishSystemWebPiP(stop: true) }
        }
        super.visibilityUpdated(isVisible: isVisible)
        
        if self._isVisible != isVisible {
            let hadPreviousValue = self._isVisible != nil
            self._isVisible = isVisible
            
            if let item = self.item, let videoNode = self.videoNode {
                // UIKit may briefly report the central page offscreen during rotation or PiP.
                // Only paging away releases the renderer. Visibility never seeks or starts playback.
                if !isVisible, let status = self.playerStatusValue {
                    self.maybeStorePlaybackStatus(status: status)
                }
                if hadPreviousValue || !item.fromPlayingVideo {
                    videoNode.canAttachContent = isVisible || self.isCentral == true || self.nagramiXPiPVisualState.phase != .idle
                    self.updateDisplayPlaceholder()
                }
                if self.isCentral != true && self.shouldAutoplayOnCentrality() {
                    self.hideStatusNodeUntilCentrality = true
                    self.statusButtonNode.isHidden = true
                }
            }
        }
    }
    
    override func processAction(_ action: GalleryControllerItemNodeAction) {
        guard let videoNode = self.videoNode else {
            return
        }
        
        switch action {
            case let .timecode(timecode):
                self.scrubberView?.animateTo(timecode)
                _ = self.nagramiXPlaybackCommandId.modify { $0 &+ 1 }
                videoNode.seek(timecode)
        }
    }
    
    override func activateAsInitial() {
        guard self.isCentral == true, let videoNode = self.videoNode, self.item != nil,
              !self.isAnimatingOut, self.nagramiXPiPVisualState.phase == .idle else { return }
        guard videoNode.ownsContentNode else {
            self.playOnContentOwnership = true
            return
        }
        self.playOnContentOwnership = false
        if let saved = self.playbackBeforePaging {
            self.playbackBeforePaging = nil
            _ = self.nagramiXPlaybackCommandId.modify { $0 &+ 1 }
            if saved.playing {
                if !self.nagramiXStartAlongsidePiP(videoNode, seek: .timecode(saved.timestamp)) {
                    videoNode.playOnceWithSound(playAndRecord: false, seek: .timecode(saved.timestamp), actionAtEnd: self.actionAtEnd)
                }
            } else {
                videoNode.pause()
                videoNode.seek(saved.timestamp)
            }
            return
        }
        guard !self.initiallyActivated else { return }
        self.initiallyActivated = true
        _ = self.nagramiXPlaybackCommandId.modify { $0 &+ 1 }
        if self.item?.fromPlayingVideo == true, nagramiXUsesEmbeddedPictureInPicture(self.item) {
            return
        }

        var isAnimated = false
        var seek = MediaPlayerSeek.none
        if let item = self.item {
            if let contentInfo = item.contentInfo, case let .message(message, _) = contentInfo {
                for attribute in message.attributes {
                    if let attribute = attribute as? ForwardVideoTimestampAttribute {
                        seek = .timecode(Double(attribute.timestamp))
                    }
                }
            }
            
            if let content = item.content as? NativeVideoContent {
                isAnimated = content.fileReference.media.isAnimated
                if let time = item.timecode {
                    seek = .timecode(time)
                }
            } else if let content = item.content as? HLSVideoContent {
                isAnimated = content.fileReference.media.isAnimated
                if let time = item.timecode {
                    seek = .timecode(time)
                }
            } else if let _ = item.content as? WebEmbedVideoContent {
                if let time = item.timecode {
                    seek = .timecode(time)
                }
            }
        }

        videoNode.setBaseRate(self.playbackRate ?? 1.0)

        if isAnimated {
            videoNode.seek(0.0)
            videoNode.play()
        } else {
            self.hideStatusNodeUntilCentrality = false
            self.statusButtonNode.isHidden = self.hideStatusNodeUntilCentrality || self.statusNodeShouldBeHidden
            if self.nagramiXStartAlongsidePiP(videoNode, seek: seek) {
                return
            } else if self.item?.content is PlatformVideoContent {
                videoNode.play()
            } else if !self.playLivePhotoAutoplayIfNeeded(videoNode: videoNode) {
                videoNode.playOnceWithSound(playAndRecord: false, seek: seek, actionAtEnd: self.actionAtEnd)
            }
        }
    }

    private func maybeStorePlaybackStatus(status: MediaPlayerStatus) {
        guard let item = self.item else {
            return
        }
        guard let contentInfo = item.contentInfo, case let .message(message, _) = contentInfo else {
            return
        }
        
        let shouldStorePlaybacksState: Bool
        shouldStorePlaybacksState = !self.isLivePhoto && status.duration.isFinite && status.duration > 0.0
        
        if shouldStorePlaybacksState {
            var timestamp: Double?
            if !self.nagramiXPlaybackFinished && status.timestamp.isFinite && status.timestamp > 0.0 && status.timestamp < status.duration {
                timestamp = status.timestamp
            } else {
                timestamp = 0.0
            }
            item.storeMediaPlaybackState(message.id, timestamp, status.baseRate)
        } else {
            item.storeMediaPlaybackState(message.id, nil, status.baseRate)
        }
    }
    
    private var actionAtEnd: MediaPlayerPlayOnceWithSoundActionAtEnd {
        if self.isLivePhoto {
            return self.isLivePhotoPlaybackActive ? .loop : .stop
        }
        return .stop
    }
    
    override func animateIn(from node: (ASDisplayNode, CGRect, () -> (UIView?, UIView?)), addToTransitionSurface: (UIView) -> Void, completion: @escaping () -> Void) {
        guard let videoNode = self.videoNode, let validLayout = self.validLayout else {
            return
        }
        
        if let node = node.0 as? OverlayMediaItemNode, self.context.sharedContext.mediaManager.hasOverlayVideoNode(node) {
            if nagramiXUsesEmbeddedPictureInPicture(self.item) {
                self.playOnContentOwnership = false
                self.initiallyActivated = true
            }
            if let scrubberView = self.scrubberView {
                scrubberView.animateIn(from: nil, transition: .animated(duration: 0.25, curve: .spring))
            }
            
            var transformedFrame = node.view.convert(node.view.bounds, to: videoNode.view)
            let transformedSuperFrame = node.view.convert(node.view.bounds, to: videoNode.view.superview)
            
            videoNode.layer.animatePosition(from: CGPoint(x: transformedSuperFrame.midX, y: transformedSuperFrame.midY), to: videoNode.layer.position, duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring)
            
            transformedFrame.origin = CGPoint()
            
            let transform = CATransform3DScale(videoNode.layer.transform, transformedFrame.size.width / videoNode.layer.bounds.size.width, transformedFrame.size.height / videoNode.layer.bounds.size.height, 1.0)
            videoNode.layer.animate(from: NSValue(caTransform3D: transform), to: NSValue(caTransform3D: videoNode.layer.transform), keyPath: "transform", timingFunction: kCAMediaTimingFunctionSpring, duration: 0.25)
            
            videoNode.canAttachContent = true
            self.updateDisplayPlaceholder()
            
            self.context.sharedContext.mediaManager.setOverlayVideoNode(nil)
        } else {
            var scrubberTransition = (node.0 as? GalleryItemTransitionNode)?.scrubberTransition()
            
            if let data = self.context.currentAppConfiguration.with({ $0 }).data {
                if let value = data["ios_gallery_scrubber_transition"] as? Double {
                    if value == 0.0 {
                        scrubberTransition = nil
                    }
                }
            }
            
            if let scrubberView = self.scrubberView {
                scrubberView.animateIn(from: scrubberTransition, transition: .animated(duration: 0.25, curve: .spring))
            }
            
            var transformedFrame = node.0.view.convert(node.0.view.bounds, to: videoNode.view)
            var transformedSuperFrame = node.0.view.convert(node.0.view.bounds, to: videoNode.view.superview)
            var transformedSelfFrame = node.0.view.convert(node.0.view.bounds, to: self.view)
            let transformedCopyViewFinalFrame = videoNode.view.convert(videoNode.view.bounds, to: self.view)
            
            let (maybeSurfaceCopyView, _) = node.2()
            let (maybeCopyView, copyViewBackground) = node.2()
            copyViewBackground?.alpha = 0.0
            let surfaceCopyView = maybeSurfaceCopyView!
            let copyView = maybeCopyView!
            
            addToTransitionSurface(surfaceCopyView)
            
            var transformedSurfaceFrame: CGRect?
            var transformedSurfaceFinalFrame: CGRect?
            if let contentSurface = surfaceCopyView.superview {
                transformedSurfaceFrame = node.0.view.convert(node.0.view.bounds, to: contentSurface)
                transformedSurfaceFinalFrame = videoNode.view.convert(videoNode.view.bounds, to: contentSurface)
                
                if let frame = transformedSurfaceFrame, frame.minY < 0.0 {
                    transformedSurfaceFrame = CGRect(x: frame.minX, y: 0.0, width: frame.width, height: frame.height)
                }
            }
            
            if transformedSelfFrame.maxY < 0.0 {
                transformedSelfFrame = CGRect(x: transformedSelfFrame.minX, y: 0.0, width: transformedSelfFrame.width, height: transformedSelfFrame.height)
            }
            
            if transformedSuperFrame.maxY < 0.0 {
                transformedSuperFrame = CGRect(x: transformedSuperFrame.minX, y: 0.0, width: transformedSuperFrame.width, height: transformedSuperFrame.height)
            }
            
            if let transformedSurfaceFrame = transformedSurfaceFrame {
                surfaceCopyView.frame = transformedSurfaceFrame
            }
            
            self.view.insertSubview(copyView, belowSubview: self.scrollNode.view)
            copyView.frame = transformedSelfFrame
            
            copyView.layer.animateAlpha(from: 0.0, to: 1.0, duration: 0.2, removeOnCompletion: false)
            
            surfaceCopyView.layer.animateAlpha(from: 1.0, to: 0.0, duration: 0.25, removeOnCompletion: false)
            
            copyView.layer.animatePosition(from: CGPoint(x: transformedSelfFrame.midX, y: transformedSelfFrame.midY), to: CGPoint(x: transformedCopyViewFinalFrame.midX, y: transformedCopyViewFinalFrame.midY), duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring, removeOnCompletion: false, completion: { [weak copyView] _ in
                copyView?.removeFromSuperview()
            })
            let scale = CGSize(width: transformedCopyViewFinalFrame.size.width / transformedSelfFrame.size.width, height: transformedCopyViewFinalFrame.size.height / transformedSelfFrame.size.height)
            copyView.layer.animate(from: NSValue(caTransform3D: CATransform3DIdentity), to: NSValue(caTransform3D: CATransform3DMakeScale(scale.width, scale.height, 1.0)), keyPath: "transform", timingFunction: kCAMediaTimingFunctionSpring, duration: 0.25, removeOnCompletion: false)
            
            if let transformedSurfaceFrame = transformedSurfaceFrame, let transformedSurfaceFinalFrame = transformedSurfaceFinalFrame {
                surfaceCopyView.layer.animatePosition(from: CGPoint(x: transformedSurfaceFrame.midX, y: transformedSurfaceFrame.midY), to: CGPoint(x: transformedSurfaceFinalFrame.midX, y: transformedSurfaceFinalFrame.midY), duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring, removeOnCompletion: false, completion: { [weak surfaceCopyView] _ in
                    surfaceCopyView?.removeFromSuperview()
                })
                let scale = CGSize(width: transformedSurfaceFinalFrame.size.width / transformedSurfaceFrame.size.width, height: transformedSurfaceFinalFrame.size.height / transformedSurfaceFrame.size.height)
                surfaceCopyView.layer.animate(from: NSValue(caTransform3D: CATransform3DIdentity), to: NSValue(caTransform3D: CATransform3DMakeScale(scale.width, scale.height, 1.0)), keyPath: "transform", timingFunction: kCAMediaTimingFunctionSpring, duration: 0.25, removeOnCompletion: false)
            }
            
            if surfaceCopyView.superview != nil {
                videoNode.allowsGroupOpacity = true
                videoNode.layer.animateAlpha(from: 0.0, to: 1.0, duration: 0.1, completion: { [weak videoNode] _ in
                    videoNode?.allowsGroupOpacity = false
                })
            }
            videoNode.layer.animatePosition(from: CGPoint(x: transformedSuperFrame.midX, y: transformedSuperFrame.midY), to: videoNode.layer.position, duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring)
            
            transformedFrame.origin = CGPoint()
            
            let transform = CATransform3DScale(videoNode.layer.transform, transformedFrame.size.width / videoNode.layer.bounds.size.width, transformedFrame.size.height / videoNode.layer.bounds.size.height, 1.0)
            
            videoNode.layer.animate(from: NSValue(caTransform3D: transform), to: NSValue(caTransform3D: videoNode.layer.transform), keyPath: "transform", timingFunction: kCAMediaTimingFunctionSpring, duration: 0.25)
            
            if let scrubberTransition, let contentTransition = scrubberTransition.content {
                let transitionContentView = contentTransition.makeView()
                let transitionSelfContentView = contentTransition.makeView()
                
                addToTransitionSurface(transitionContentView)
                self.view.insertSubview(transitionSelfContentView, at: 0)
                transitionSelfContentView.layer.animateAlpha(from: 0.0, to: 1.0, duration: 0.2, removeOnCompletion: false)
                
                if let transitionContentSuperview = transitionContentView.superview {
                    let transitionContentSourceFrame = contentTransition.sourceView.convert(contentTransition.sourceRect, to: transitionContentSuperview)
                    let transitionContentDestinationFrame = self.view.convert(self.view.bounds, to: transitionContentSuperview)
                    
                    let transitionContentSelfSourceFrame = contentTransition.sourceView.convert(contentTransition.sourceRect, to: self.view)
                    let transitionContentSelfDestinationFrame = self.view.convert(self.view.bounds, to: self.view)
                    
                    let screenCornerRadius: CGFloat = validLayout.layout.deviceMetrics.screenCornerRadius
                    
                    transitionContentView.frame = transitionContentSourceFrame
                    contentTransition.updateView(transitionContentView, GalleryItemScrubberTransition.Content.TransitionState(sourceSize: transitionContentSourceFrame.size, destinationSize: transitionContentDestinationFrame.size, destinationCornerRadius: screenCornerRadius, progress: 0.0), .immediate)
                    
                    transitionSelfContentView.frame = transitionContentSelfSourceFrame
                    contentTransition.updateView(transitionSelfContentView, GalleryItemScrubberTransition.Content.TransitionState(sourceSize: transitionContentSelfSourceFrame.size, destinationSize: transitionContentSelfDestinationFrame.size, destinationCornerRadius: screenCornerRadius, progress: 0.0), .immediate)
                    
                    let transition: ContainedViewLayoutTransition = .animated(duration: 0.25, curve: .spring)
                    
                    transition.updateFrame(view: transitionContentView, frame: transitionContentDestinationFrame, completion: { [weak transitionContentView] _ in
                        transitionContentView?.removeFromSuperview()
                    })
                    contentTransition.updateView(transitionContentView, GalleryItemScrubberTransition.Content.TransitionState(sourceSize: transitionContentSourceFrame.size, destinationSize: transitionContentDestinationFrame.size, destinationCornerRadius: screenCornerRadius, progress: 1.0), transition)
                    
                    transition.updateFrame(view: transitionSelfContentView, frame: transitionContentSelfDestinationFrame, completion: { [weak transitionSelfContentView] _ in
                        transitionSelfContentView?.removeFromSuperview()
                    })
                    contentTransition.updateView(transitionSelfContentView, GalleryItemScrubberTransition.Content.TransitionState(sourceSize: transitionContentSelfSourceFrame.size, destinationSize: transitionContentSelfDestinationFrame.size, destinationCornerRadius: screenCornerRadius, progress: 1.0), transition)
                }
            }
            
            if self.item?.fromPlayingVideo ?? false {
                Queue.mainQueue().after(0.001) {
                    videoNode.canAttachContent = true
                    self.updateDisplayPlaceholder()
                }
            }
            
            if let pictureInPictureNode = self.pictureInPictureNode {
                let transformedPlaceholderFrame = node.0.view.convert(node.0.view.bounds, to: pictureInPictureNode.view)
                let transform = CATransform3DScale(pictureInPictureNode.layer.transform, transformedPlaceholderFrame.size.width / pictureInPictureNode.layer.bounds.size.width, transformedPlaceholderFrame.size.height / pictureInPictureNode.layer.bounds.size.height, 1.0)
                pictureInPictureNode.layer.animate(from: NSValue(caTransform3D: transform), to: NSValue(caTransform3D: pictureInPictureNode.layer.transform), keyPath: "transform", timingFunction: kCAMediaTimingFunctionSpring, duration: 0.25)
                
                pictureInPictureNode.layer.animateAlpha(from: 0.0, to: 1.0, duration: 0.1)
                pictureInPictureNode.layer.animatePosition(from: CGPoint(x: transformedSuperFrame.midX, y: transformedSuperFrame.midY), to: pictureInPictureNode.layer.position, duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring)
            }
            
            self.statusButtonNode.layer.animatePosition(from: CGPoint(x: transformedSuperFrame.midX, y: transformedSuperFrame.midY), to: self.statusButtonNode.position, duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring)
            self.statusButtonNode.layer.animateAlpha(from: 0.0, to: 1.0, duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring)
            self.statusButtonNode.layer.animateScale(from: 0.5, to: 1.0, duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring)
            
            if let playbackControlsView = self.playbackControls.view {
                playbackControlsView.layer.animatePosition(from: CGPoint(x: transformedSuperFrame.midX, y: transformedSuperFrame.midY), to: playbackControlsView.layer.position, duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring)
                playbackControlsView.layer.animateAlpha(from: 0.0, to: 1.0, duration: 0.2, timingFunction: kCAMediaTimingFunctionSpring)
                playbackControlsView.layer.animateScale(from: 0.2, to: 1.0, duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring)
            }
        }
    }
    
    var nagramiXCanAnimateVideoDismissal: Bool {
        if #available(iOS 15.0, *), let content = self.nativePictureInPictureContent as? NativePictureInPictureContentImpl, content.isStartingOrActive { return false }
        return self.videoNode?.ownsContentNode == true && self.nagramiXPiPVisualState.phase == .idle && !self.nagramiXWebPiPTransitionStarted
    }

    override func animateOut(to node: (ASDisplayNode, CGRect, () -> (UIView?, UIView?)), addToTransitionSurface: (UIView) -> Void, completion: @escaping () -> Void) {
        guard self.nagramiXCanAnimateVideoDismissal else {
            completion()
            return
        }
        if let status = self.playerStatusValue {
            self.maybeStorePlaybackStatus(status: status)
        }
        
        self.isAnimatingOut = true
        
        guard let videoNode = self.videoNode else {
            completion()
            return
        }
        
        var scrubberTransition = (node.0 as? GalleryItemTransitionNode)?.scrubberTransition()
        if let data = self.context.currentAppConfiguration.with({ $0 }).data {
            if let value = data["ios_gallery_scrubber_transition"] as? Double {
                if value == 0.0 {
                    scrubberTransition = nil
                }
            }
        }
        
        if let scrubberView = self.scrubberView {
            var scrubberEffectiveTransition = scrubberTransition
            if !self.controlsVisibility() {
                scrubberEffectiveTransition = nil
            }
            scrubberView.animateOut(to: scrubberEffectiveTransition, transition: .animated(duration: 0.25, curve: .spring))
        }
        
        let transformedFrame = node.0.view.convert(node.0.view.bounds, to: videoNode.view)
        var transformedSuperFrame = node.0.view.convert(node.0.view.bounds, to: videoNode.view.superview)
        let transformedSelfFrame = node.0.view.convert(node.0.view.bounds, to: self.view)
        let transformedCopyViewInitialFrame = videoNode.view.convert(videoNode.view.bounds, to: self.view)
        
        var positionCompleted = false
        var transformCompleted = false
        var boundsCompleted = true
        var copyCompleted = false
        
        let (maybeSurfaceCopyView, _) = node.2()
        let (maybeCopyView, copyViewBackground) = node.2()
        copyViewBackground?.alpha = 0.0
        let surfaceCopyView = maybeSurfaceCopyView!
        let copyView = maybeCopyView!
        
        addToTransitionSurface(surfaceCopyView)
        
        var transformedSurfaceFrame: CGRect?
        var transformedSurfaceCopyViewInitialFrame: CGRect?
        if let contentSurface = surfaceCopyView.superview {
            transformedSurfaceFrame = node.0.view.convert(node.0.view.bounds, to: contentSurface)
            transformedSurfaceCopyViewInitialFrame = videoNode.view.convert(videoNode.view.bounds, to: contentSurface)
        }
        
        self.view.insertSubview(copyView, belowSubview: self.scrollNode.view)
        copyView.frame = transformedSelfFrame
        
        let intermediateCompletion = { [weak copyView, weak surfaceCopyView] in
            if positionCompleted && transformCompleted && boundsCompleted && copyCompleted {
                copyView?.removeFromSuperview()
                surfaceCopyView?.removeFromSuperview()
                videoNode.canAttachContent = false
                videoNode.removeFromSupernode()
                completion()
            }
        }
        
        copyView.layer.animateAlpha(from: 1.0, to: 0.0, duration: 0.18, removeOnCompletion: false)
        surfaceCopyView.layer.animateAlpha(from: 0.0, to: 1.0, duration: 0.1, removeOnCompletion: false)
        
        copyView.layer.animatePosition(from: CGPoint(x: transformedCopyViewInitialFrame.midX, y: transformedCopyViewInitialFrame.midY), to: CGPoint(x: transformedSelfFrame.midX, y: transformedSelfFrame.midY), duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring, removeOnCompletion: false)
        let scale = CGSize(width: transformedCopyViewInitialFrame.size.width / transformedSelfFrame.size.width, height: transformedCopyViewInitialFrame.size.height / transformedSelfFrame.size.height)
        copyView.layer.animate(from: NSValue(caTransform3D: CATransform3DMakeScale(scale.width, scale.height, 1.0)), to: NSValue(caTransform3D: CATransform3DIdentity), keyPath: "transform", timingFunction: kCAMediaTimingFunctionSpring, duration: 0.25, removeOnCompletion: false, completion: { _ in
            copyCompleted = true
            intermediateCompletion()
        })
        
        if let transformedSurfaceFrame = transformedSurfaceFrame, let transformedCopyViewInitialFrame = transformedSurfaceCopyViewInitialFrame {
            surfaceCopyView.layer.animatePosition(from: CGPoint(x: transformedCopyViewInitialFrame.midX, y: transformedCopyViewInitialFrame.midY), to: CGPoint(x: transformedSurfaceFrame.midX, y: transformedSurfaceFrame.midY), duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring, removeOnCompletion: false)
            let scale = CGSize(width: transformedCopyViewInitialFrame.size.width / transformedSurfaceFrame.size.width, height: transformedCopyViewInitialFrame.size.height / transformedSurfaceFrame.size.height)
            surfaceCopyView.layer.animate(from: NSValue(caTransform3D: CATransform3DMakeScale(scale.width, scale.height, 1.0)), to: NSValue(caTransform3D: CATransform3DIdentity), keyPath: "transform", timingFunction: kCAMediaTimingFunctionSpring, duration: 0.25, removeOnCompletion: false)
        }
        
        self.statusButtonNode.layer.animatePosition(from: self.statusButtonNode.layer.position, to: CGPoint(x: transformedSelfFrame.midX, y: transformedSelfFrame.midY), duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring, removeOnCompletion: false, completion: { _ in
        })
        self.statusButtonNode.layer.animateAlpha(from: 1.0, to: 0.0, duration: 0.25, removeOnCompletion: false)
        self.statusButtonNode.layer.animateScale(from: 1.0, to: 0.2, duration: 0.25, removeOnCompletion: false)
        
        if let playbackControlsView = self.playbackControls.view {
            playbackControlsView.layer.animatePosition(from: playbackControlsView.layer.position, to: CGPoint(x: transformedSelfFrame.midX, y: transformedSelfFrame.midY), duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring, removeOnCompletion: false, completion: { _ in
            })
            playbackControlsView.layer.animateAlpha(from: 1.0, to: 0.0, duration: 0.25, removeOnCompletion: false)
            playbackControlsView.layer.animateScale(from: 1.0, to: 0.2, duration: 0.25, removeOnCompletion: false)
        }
        
        let fromTransform: CATransform3D
        let toTransform: CATransform3D
        
        if let instantNode = node.0 as? GalleryItemTransitionNode, instantNode.isAvailableForInstantPageTransition(), videoNode.hasAttachedContext {
            copyView.removeFromSuperview()
            
            let previousFrame = videoNode.frame
            let previousSuperview = videoNode.view.superview
            addToTransitionSurface(videoNode.view)
            videoNode.view.superview?.bringSubviewToFront(videoNode.view)
            
            if let previousSuperview = previousSuperview {
                videoNode.frame = previousSuperview.convert(previousFrame, to: videoNode.view.superview)
                transformedSuperFrame = transformedSuperFrame.offsetBy(dx: videoNode.position.x - previousFrame.center.x, dy: videoNode.position.y - previousFrame.center.y)
            }
            
            let initialScale: CGFloat = 1.0
            let targetScale = max(transformedFrame.size.width / videoNode.layer.bounds.size.width, transformedFrame.size.height / videoNode.layer.bounds.size.height)
            
            videoNode.backgroundColor = .clear
        
            let transformScale: CGFloat = initialScale * targetScale
            fromTransform = CATransform3DScale(videoNode.layer.transform, initialScale, initialScale, 1.0)
            toTransform = CATransform3DScale(videoNode.layer.transform, transformScale, transformScale, 1.0)
            
            if videoNode.hasAttachedContext {
                if self.isPaused || !self.keepSoundOnDismiss {
                    videoNode.continuePlayingWithoutSound()
                }
            }
        } else if let interactiveMediaNode = node.0 as? GalleryItemTransitionNode, interactiveMediaNode.isAvailableForGalleryTransition(), videoNode.hasAttachedContext {
            self.imageNode?.alpha = 0.0
            
            copyView.removeFromSuperview()
            
            let previousFrame = videoNode.frame
            let previousSuperview = videoNode.view.superview
            addToTransitionSurface(videoNode.view)
            videoNode.view.superview?.bringSubviewToFront(videoNode.view)

            if let previousSuperview = previousSuperview {
                videoNode.frame = previousSuperview.convert(previousFrame, to: videoNode.view.superview)
                transformedSuperFrame = transformedSuperFrame.offsetBy(dx: videoNode.position.x - previousFrame.center.x, dy: videoNode.position.y - previousFrame.center.y)
            }
            
            let initialScale = min(videoNode.layer.bounds.width / node.0.view.bounds.width, videoNode.layer.bounds.height / node.0.view.bounds.height)
            let targetScale = max(transformedFrame.size.width / videoNode.layer.bounds.size.width, transformedFrame.size.height / videoNode.layer.bounds.size.height)
            
            videoNode.backgroundColor = .clear
            if let bubbleDecoration = interactiveMediaNode.decoration as? ChatBubbleVideoDecoration, let decoration = videoNode.decoration as? GalleryVideoDecoration  {
                transformedSuperFrame = transformedSuperFrame.offsetBy(dx: bubbleDecoration.corners.extendedEdges.right / 2.0 - bubbleDecoration.corners.extendedEdges.left / 2.0, dy: 0.0)
                if let item = self.item {
                    let size = item.content.dimensions.aspectFilled(bubbleDecoration.contentContainerNode.frame.size)
                    videoNode.updateLayout(size: size, transition: .immediate)
                    videoNode.bounds = CGRect(origin: CGPoint(), size: size)
                
                    boundsCompleted = false
                    decoration.updateCorners(bubbleDecoration.corners)
                    decoration.updateClippingFrame(bubbleDecoration.contentContainerNode.bounds, completion: {
                        boundsCompleted = true
                        intermediateCompletion()
                    })
                }
            }
        
            let transformScale: CGFloat = initialScale * targetScale
            fromTransform = CATransform3DScale(videoNode.layer.transform, initialScale, initialScale, 1.0)
            toTransform = CATransform3DScale(videoNode.layer.transform, transformScale, transformScale, 1.0)
            
            if videoNode.hasAttachedContext {
                if let status = self.playerStatusValue {
                    self.maybeStorePlaybackStatus(status: status)
                }
                
                if self.isPaused || !self.keepSoundOnDismiss {
                    if let item = self.item, item.content is HLSVideoContent {
                    } else {
                        videoNode.continuePlayingWithoutSound()
                    }
                }
            }
        } else {
            videoNode.allowsGroupOpacity = true
            videoNode.layer.animateAlpha(from: 1.0, to: 0.0, duration: 0.2, removeOnCompletion: false, completion: { [weak videoNode] _ in
                videoNode?.allowsGroupOpacity = false
            })
            
            fromTransform = videoNode.layer.transform
            toTransform = CATransform3DScale(videoNode.layer.transform, transformedFrame.size.width / videoNode.layer.bounds.size.width, transformedFrame.size.height / videoNode.layer.bounds.size.height, 1.0)
        }
        
        videoNode.layer.animatePosition(from: videoNode.layer.position, to: CGPoint(x: transformedSuperFrame.midX, y: transformedSuperFrame.midY), duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring, removeOnCompletion: false, completion: { _ in
            positionCompleted = true
            intermediateCompletion()
        })
        
        videoNode.layer.animate(from: NSValue(caTransform3D: fromTransform), to: NSValue(caTransform3D: toTransform), keyPath: "transform", timingFunction: kCAMediaTimingFunctionSpring, duration: 0.25, removeOnCompletion: false, completion: { _ in
            transformCompleted = true
            intermediateCompletion()
        })
        
        var scrubberContentTransition = scrubberTransition
        if !self.controlsVisibility() {
            scrubberContentTransition = nil
        }
        if let scrubberContentTransition, let contentTransition = scrubberContentTransition.content {
            let transitionContentView = contentTransition.makeView()
            let transitionSelfContentView = contentTransition.makeView()
            
            addToTransitionSurface(transitionContentView)
            //self.view.insertSubview(transitionSelfContentView, at: 0)
            transitionSelfContentView.layer.animateAlpha(from: 1.0, to: 0.0, duration: 0.18, removeOnCompletion: false)
            
            if let validLayout = self.validLayout, let transitionContentSuperview = transitionContentView.superview {
                let transitionContentSourceFrame = contentTransition.sourceView.convert(contentTransition.sourceRect, to: transitionContentSuperview)
                let transitionContentDestinationFrame = self.view.convert(self.view.bounds, to: transitionContentSuperview)
                
                let transitionContentSelfSourceFrame = contentTransition.sourceView.convert(contentTransition.sourceRect, to: self.view)
                let transitionContentSelfDestinationFrame = self.view.convert(self.view.bounds, to: self.view)
                
                let screenCornerRadius: CGFloat = validLayout.layout.deviceMetrics.screenCornerRadius
                
                transitionContentView.frame = transitionContentDestinationFrame
                contentTransition.updateView(transitionContentView, GalleryItemScrubberTransition.Content.TransitionState(sourceSize: transitionContentSourceFrame.size, destinationSize: transitionContentDestinationFrame.size, destinationCornerRadius: screenCornerRadius, progress: 1.0), .immediate)
                
                transitionSelfContentView.frame = transitionContentSelfDestinationFrame
                contentTransition.updateView(transitionSelfContentView, GalleryItemScrubberTransition.Content.TransitionState(sourceSize: transitionContentSelfSourceFrame.size, destinationSize: transitionContentSelfDestinationFrame.size, destinationCornerRadius: screenCornerRadius, progress: 1.0), .immediate)
                
                let transition: ContainedViewLayoutTransition = .animated(duration: 0.25, curve: .spring)
                
                transition.updateFrame(view: transitionContentView, frame: transitionContentSourceFrame, completion: { [weak transitionContentView] _ in
                    transitionContentView?.removeFromSuperview()
                })
                contentTransition.updateView(transitionContentView, GalleryItemScrubberTransition.Content.TransitionState(sourceSize: transitionContentSourceFrame.size, destinationSize: transitionContentDestinationFrame.size, destinationCornerRadius: screenCornerRadius, progress: 0.0), transition)
                
                transition.updateFrame(view: transitionSelfContentView, frame: transitionContentSelfSourceFrame, completion: { [weak transitionSelfContentView] _ in
                    transitionSelfContentView?.removeFromSuperview()
                })
                contentTransition.updateView(transitionSelfContentView, GalleryItemScrubberTransition.Content.TransitionState(sourceSize: transitionContentSelfSourceFrame.size, destinationSize: transitionContentSelfDestinationFrame.size, destinationCornerRadius: screenCornerRadius, progress: 0.0), transition)
            }
        }
        
        if let pictureInPictureNode = self.pictureInPictureNode {
            let transformedPlaceholderFrame = node.0.view.convert(node.0.view.bounds, to: pictureInPictureNode.view)
            let pictureInPictureTransform = CATransform3DScale(pictureInPictureNode.layer.transform, transformedPlaceholderFrame.size.width / pictureInPictureNode.layer.bounds.size.width, transformedPlaceholderFrame.size.height / pictureInPictureNode.layer.bounds.size.height, 1.0)
            pictureInPictureNode.layer.animate(from: NSValue(caTransform3D: pictureInPictureNode.layer.transform), to: NSValue(caTransform3D: pictureInPictureTransform), keyPath: "transform", timingFunction: kCAMediaTimingFunctionSpring, duration: 0.25, removeOnCompletion: false, completion: { _ in
            })
            
            pictureInPictureNode.layer.animatePosition(from: pictureInPictureNode.layer.position, to: CGPoint(x: transformedSuperFrame.midX, y: transformedSuperFrame.midY), duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring, removeOnCompletion: false, completion: { _ in
                positionCompleted = true
                intermediateCompletion()
            })
            pictureInPictureNode.layer.animateAlpha(from: 1.0, to: 0.0, duration: 0.2, removeOnCompletion: false)
        }
    }
    
    func animateOut(toOverlay node: ASDisplayNode, completion: @escaping () -> Void) {
        guard let videoNode = self.videoNode else {
            completion()
            return
        }
        
        var transformedFrame = node.view.convert(node.view.bounds, to: videoNode.view)
        let transformedSuperFrame = node.view.convert(node.view.bounds, to: videoNode.view.superview)
        let transformedSelfFrame = node.view.convert(node.view.bounds, to: self.view)
        let transformedCopyViewInitialFrame = videoNode.view.convert(videoNode.view.bounds, to: self.view)
        let transformedSelfTargetSuperFrame = videoNode.view.convert(videoNode.view.bounds, to: node.view.superview)
        
        var positionCompleted = false
        var boundsCompleted = false
        var copyCompleted = false
        var nodeCompleted = false
        
        guard transformedSelfFrame.width > 0.0, transformedSelfFrame.height > 0.0,
              videoNode.bounds.width > 0.0, videoNode.bounds.height > 0.0,
              let copyView = node.view.snapshotContentTree() else {
            completion()
            return
        }
        
        videoNode.isHidden = true
        copyView.frame = transformedSelfFrame
        
        let intermediateCompletion = { [weak copyView] in
            if positionCompleted && boundsCompleted && copyCompleted && nodeCompleted {
                copyView?.removeFromSuperview()
                completion()
            }
        }
        
        copyView.layer.animateAlpha(from: 0.0, to: 1.0, duration: 0.1, removeOnCompletion: false)
        
        copyView.layer.animatePosition(from: CGPoint(x: transformedCopyViewInitialFrame.midX, y: transformedCopyViewInitialFrame.midY), to: CGPoint(x: transformedSelfFrame.midX, y: transformedSelfFrame.midY), duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring, removeOnCompletion: false)
        let scale = CGSize(width: transformedCopyViewInitialFrame.size.width / transformedSelfFrame.size.width, height: transformedCopyViewInitialFrame.size.height / transformedSelfFrame.size.height)
        copyView.layer.animate(from: NSValue(caTransform3D: CATransform3DMakeScale(scale.width, scale.height, 1.0)), to: NSValue(caTransform3D: CATransform3DIdentity), keyPath: "transform", timingFunction: kCAMediaTimingFunctionSpring, duration: 0.25, removeOnCompletion: false, completion: { _ in
            copyCompleted = true
            intermediateCompletion()
        })
        
        videoNode.layer.animatePosition(from: videoNode.layer.position, to: CGPoint(x: transformedSuperFrame.midX, y: transformedSuperFrame.midY), duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring, removeOnCompletion: false, completion: { _ in
            positionCompleted = true
            intermediateCompletion()
        })
        
        videoNode.layer.animateAlpha(from: 1.0, to: 0.0, duration: 0.25, removeOnCompletion: false)
        
        self.statusButtonNode.layer.animatePosition(from: self.statusButtonNode.layer.position, to: CGPoint(x: transformedSelfFrame.midX, y: transformedSelfFrame.midY), duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring, removeOnCompletion: false, completion: { _ in
        })
        self.statusButtonNode.layer.animateAlpha(from: 1.0, to: 0.0, duration: 0.25, removeOnCompletion: false)
        self.statusButtonNode.layer.animateScale(from: 1.0, to: 0.2, duration: 0.25, removeOnCompletion: false)
        
        transformedFrame.origin = CGPoint()
        
        let videoTransform = CATransform3DScale(videoNode.layer.transform, transformedFrame.size.width / videoNode.layer.bounds.size.width, transformedFrame.size.height / videoNode.layer.bounds.size.height, 1.0)
        videoNode.layer.animate(from: NSValue(caTransform3D: videoNode.layer.transform), to: NSValue(caTransform3D: videoTransform), keyPath: "transform", timingFunction: kCAMediaTimingFunctionSpring, duration: 0.25, removeOnCompletion: false, completion: { _ in
            boundsCompleted = true
            intermediateCompletion()
        })
        
        if let pictureInPictureNode = self.pictureInPictureNode {
            pictureInPictureNode.isHidden = true
        }
        
        let nodeTransform = CATransform3DScale(node.layer.transform, videoNode.layer.bounds.size.width / transformedFrame.size.width, videoNode.layer.bounds.size.height / transformedFrame.size.height, 1.0)
        node.layer.animatePosition(from: CGPoint(x: transformedSelfTargetSuperFrame.midX, y: transformedSelfTargetSuperFrame.midY), to: node.layer.position, duration: 0.25, timingFunction: kCAMediaTimingFunctionSpring)
        node.layer.animate(from: NSValue(caTransform3D: nodeTransform), to: NSValue(caTransform3D: node.layer.transform), keyPath: "transform", timingFunction: kCAMediaTimingFunctionSpring, duration: 0.25, removeOnCompletion: false, completion: { _ in
            nodeCompleted = true
            intermediateCompletion()
        })
    }
    


    fileprivate func nagramiXHasAnotherActiveNativePictureInPictureContent(_ content: AnyObject) -> Bool {
        guard #available(iOS 15.0, *) else { return false }
        guard let currentContent = self.nativePictureInPictureContent as? NativePictureInPictureContentImpl,
              currentContent !== content else { return false }
        return currentContent.isStartingOrActive
    }

    override var usesNativePictureInPictureSwipe: Bool {
        return !self.isAnimatingOut && self.hasPictureInPicture && self.isCentral == true
    }

    @objc private func nagramiXUpwardPiPSwipe(_ recognizer: NagramiXUpwardPiPGestureRecognizer) {
        guard self.usesNativePictureInPictureSwipe,
              self.scrollNode.view.zoomScale <= self.scrollNode.view.minimumZoomScale + 0.0001 else { return }
        switch recognizer.state {
        case .began:
            recognizer.requested = false
            self.prepareForNativePictureInPictureSwipe()
        case .changed, .ended:
            guard !recognizer.requested else { return }
            let translation = recognizer.translation(in: recognizer.view)
            let velocity = recognizer.velocity(in: recognizer.view)
            if nagramiXShouldBeginFastPictureInPictureSwipe(distance: -translation.y, translation: translation,
                velocity: CGPoint(x: -velocity.x / 1000.0, y: -velocity.y / 1000.0)) {
                recognizer.requested = self.nagramiXRequestPictureInPicture()
            }
        default:
            break
        }
    }

    override func prepareForNativePictureInPictureSwipe() {
        guard self.usesNativePictureInPictureSwipe, !nagramiXUsesEmbeddedPictureInPicture(self.item),
              self.scrollNode.view.zoomScale <= self.scrollNode.view.minimumZoomScale else { return }
        if self.nativePictureInPictureContent == nil { self.setupNativePictureInPicture() }
    }

    override func maybePerformActionForSwipeDismiss() -> Bool {
        guard self.usesNativePictureInPictureSwipe else { return false }
        return self.nagramiXRequestPictureInPicture()
    }
    
    override func maybePerformActionForSwipeDownDismiss() -> Bool {
        self.context.engine.accountData.addAppLogEvent(type: "swipe_down_close")
        return false
    }

    private var nagramiXVideoNowPlayingTitle: String {
        if let content = self.item?.content as? NativeVideoContent, let name = content.fileReference.media.fileName, !name.isEmpty { return name }
        if let content = self.item?.content as? HLSVideoContent, let name = content.fileReference.media.fileName, !name.isEmpty { return name }
        return self.presentationData.strings.Message_Video
    }

    private func nagramiXBindYoutubePlayback() {
        var source: NagramiXYoutubePlaybackSource?
        if self.nagramiXYoutubeId != nil, let item = self.item, self.videoNode?.ownsContentNode == true {
            self.context.sharedContext.mediaManager.universalVideoManager.withUniversalVideoContent(id: item.content.id) {
                source = $0 as? NagramiXYoutubePlaybackSource
            }
        }
        guard self.nagramiXYoutubeSource !== source || source == nil else { return }
        self.nagramiXYoutubeSubscription.set(nil)
        self.nagramiXYoutubeSource = source
        guard let source else {
            self.nagramiXSetYoutubeAvailability(.loading)
            return
        }
        self.nagramiXYoutubeSubscription.set((source.nagramiXYoutubeAvailability |> deliverOnMainQueue).start(next: { [weak self, weak source] value in
            guard let self, let source, self.nagramiXYoutubeSource === source else { return }
            self.nagramiXSetYoutubeAvailability(value)
        }))
    }

    private func nagramiXSetYoutubeAvailability(_ value: NagramiXYoutubeAvailability) {
        guard self.nagramiXYoutubeAvailability != value else { return }
        self.nagramiXYoutubeAvailability = value
        self.nagramiXUpdatePlaybackSettings()
        self.videoNode?.isUserInteractionEnabled = self.nagramiXUsesWatchControls || (self.areControlsVisible && self.videoNodeUserInteractionEnabled)
        if let layout = self.validLayout {
            self.containerLayoutUpdated(layout.layout, navigationBarHeight: layout.navigationBarHeight, transition: .immediate)
        }
        if value == .unavailable && self.isCentral == true { self.updateControlsVisibility(true) }
    }

    private func nagramiXYoutubeControlArea(_ layout: ContainerViewLayout, navigationBarHeight: CGFloat) -> CGRect {
        let left = layout.safeInsets.left + 8
        let top = max(navigationBarHeight, layout.safeInsets.top) + 8
        var bottom = layout.size.height - max(layout.intrinsicInsets.bottom, layout.safeInsets.bottom) - 112
        if self.areControlsVisible, self.footerContentNode.isNodeLoaded,
           let window = self.view.window, self.footerContentNode.view.window === window {
            let footer = self.footerContentNode.view.convert(self.footerContentNode.bounds, to: self.view)
            if footer.height > 0 && footer.minY > 0 && footer.minY < layout.size.height {
                bottom = min(bottom, footer.minY - 8)
            }
        }
        return CGRect(x: left, y: top, width: max(0, layout.size.width - left - layout.safeInsets.right - 8),
                      height: max(0, bottom - top))
    }

    private static func nagramiXWatchViewport(screen: CGRect, safe: CGRect, mediaSize: CGSize) -> CGRect {
        let media = CGRect(x: screen.midX - mediaSize.width / 2, y: screen.midY - mediaSize.height / 2,
                           width: mediaSize.width, height: mediaSize.height)
        return safe.width > 0 && safe.height > 0 && !safe.contains(media) ? safe : screen
    }

    // Measure the label at its available width before positioning it between gallery controls.
    private static func nagramiXFeedbackFrame(bounds: CGRect, videoBottom: CGFloat, measured: CGSize) -> CGRect? {
        guard bounds.width >= 44, bounds.height >= 44 else { return nil }
        let width = min(bounds.width, max(44, ceil(measured.width)))
        let height = min(bounds.height, max(44, ceil(measured.height)))
        let below = videoBottom + 12
        let y = below >= bounds.minY && below + height <= bounds.maxY ? below : floor(bounds.midY - height / 2)
        return CGRect(x: floor(bounds.midX - width / 2), y: max(bounds.minY, y), width: width, height: height)
    }

    private func nagramiXLayoutYoutubeFeedback(_ layout: ContainerViewLayout, navigationBarHeight: CGFloat) {
        let loading = self.nagramiXYoutubeAvailability == .watchLoading
        guard self.nagramiXYoutubeId != nil, loading || self.nagramiXYoutubeAvailability == .unavailable else {
            self.nagramiXYoutubeFeedback?.removeFromSuperview()
            self.nagramiXYoutubeFeedback = nil
            return
        }
        let button: UIButton
        if let current = self.nagramiXYoutubeFeedback {
            button = current
        } else {
            button = UIButton(type: .system)
            button.addTarget(self, action: #selector(self.nagramiXOpenYoutube), for: .touchUpInside)
            self.nagramiXYoutubeFeedback = button
            self.view.addSubview(button)
        }
        let title = loading ? self.presentationData.strings.Channel_NotificationLoading : self.presentationData.strings.External_OpenIn("YouTube").string
        var config = UIButton.Configuration.filled()
        config.baseBackgroundColor = UIColor(white: 0.15, alpha: 0.96)
        config.baseForegroundColor = .white
        config.cornerStyle = .capsule
        config.contentInsets = NSDirectionalEdgeInsets(top: 8, leading: 14, bottom: 8, trailing: 14)
        config.showsActivityIndicator = loading
        config.imagePadding = 8
        config.title = title
        config.titleLineBreakMode = .byWordWrapping
        button.configuration = config
        button.titleLabel?.numberOfLines = 0
        button.titleLabel?.textAlignment = .center
        button.accessibilityLabel = title
        button.accessibilityTraits = loading ? .staticText : .button
        button.isUserInteractionEnabled = !loading
        let bounds = self.nagramiXYoutubeControlArea(layout, navigationBarHeight: navigationBarHeight).insetBy(dx: 8, dy: 0)
        // Reserve the spinner and insets when measuring wrapped Dynamic Type text.
        let padding: CGFloat = loading ? 60 : 28
        let labelSize = button.titleLabel?.sizeThatFits(CGSize(width: max(1, bounds.width - padding), height: .greatestFiniteMagnitude)) ?? .zero
        let size = CGSize(width: labelSize.width + padding, height: labelSize.height + 16)
        let viewport = self.scrollNode.frame
        let videoHeight = self.item?.content.dimensions.fitted(viewport.size).height ?? 0
        let bottom = viewport.midY + videoHeight / 2
        guard let frame = Self.nagramiXFeedbackFrame(bounds: bounds, videoBottom: bottom, measured: size) else {
            button.isHidden = true
            return
        }
        if size.height > frame.height {
            config.title = nil
            if !loading { config.image = UIImage(systemName: "arrow.up.right.square") }
            button.configuration = config
        }
        button.frame = frame
        button.isHidden = false
        self.view.bringSubviewToFront(button)
    }

    @objc private func nagramiXOpenYoutube() {
        guard self.nagramiXYoutubeAvailability == .unavailable, let id = self.nagramiXYoutubeId, self.isCentral == true else { return }
        var page = URLComponents(string: "https://www.youtube.com/watch")
        page?.queryItems = [URLQueryItem(name: "v", value: id)]
        guard let url = page?.url else { return }
        let bindings = self.context.sharedContext.applicationBindings
        bindings.openUniversalUrl(url.absoluteString, TelegramApplicationOpenUrlCompletion(completion: { [weak self] opened in
            guard !opened, let self, self.isCentral == true, self.nagramiXYoutubeId == id else { return }
            bindings.openUrl(url.absoluteString)
        }))
    }

    private func nagramiXRefreshPiPControls() {
        guard let item = self.item else { return }
        var buttons = self.nagramiXOtherBarButtons
        let usesMessageFooter: Bool
        switch item.contentInfo {
        case .message: usesMessageFooter = true
        case .webPage, nil: usesMessageFooter = false
        }
        if self.hasPictureInPicture && !usesMessageFooter {
            let button = self.pictureInPictureButton ?? UIBarButtonItem(image: pictureInPictureButtonImage, style: .plain, target: self, action: #selector(self.pictureInPictureButtonPressed))
            button.accessibilityLabel = self.presentationData.strings.Gallery_VoiceOver_PictureInPicture
            self.pictureInPictureButton = button
            buttons.insert(button, at: 0)
        } else {
            self.pictureInPictureButton = nil
        }
        self._rightBarButtonItems.set(.single(buttons))
    }

    private func nagramiXUpdatePlaybackSettings() {
        self.nagramiXRefreshPiPControls()
        if let item = self.item, case let .message(message, subject) = item.contentInfo {
            self.footerContentNode.setMessage(message, mediaSubject: subject, displayInfo: !item.displayInfoOnTop, peerIsCopyProtected: item.peerIsCopyProtected, displayPictureInPictureButton: self.hasPictureInPicture, settingsButtonState: self.settingsButtonState, displayStickersButton: self.displayStickersButton)
        }
        if !self.hasPictureInPicture && self.nagramiXPiPVisualState.phase != .idle {
            self.nagramiXAbortPiPEntry()
        }
        self.nagramiXUpdateBackgroundVideoPlayback()
    }

    private func nagramiXUpdateBackgroundVideoPlayback() {

        if self.nagramiXBackgroundPlaybackVideoNode !== self.videoNode {
            self.nagramiXBackgroundPlaybackVideoNode?.setNagramiXBackgroundPlayback(id: self.nagramiXBackgroundVideoId, active: false)
            self.nagramiXBackgroundPlaybackVideoNode = self.videoNode
        }
        let ownsGalleryPlayback = self.videoNode?.ownsContentNode == true
            && (self.isCentral == true || self.context.sharedContext.mediaManager.currentPictureInPictureNode === self)
        var ownsYouTubePlayer = false
        if ownsGalleryPlayback, let item = self.item, !item.isSecret, !self.isLivePhoto,
           let content = item.content as? WebEmbedVideoContent, case .youtube = webEmbedType(content: content.webpageContent) {
            ownsYouTubePlayer = true
        }
        var active = false
        var nowPlaying: NagramiXVideoNowPlayingState?
        if let item = self.item, !item.isSecret, !self.isLivePhoto, let status = self.playerStatusValue, status.soundEnabled,
            ownsGalleryPlayback {
            let supportedContent = item.content is NativeVideoContent || item.content is HLSVideoContent || nagramiXUsesEmbeddedPictureInPicture(item)
            if supportedContent {
                if let node = self.videoNode {
                    nowPlaying = NagramiXVideoNowPlayingState(title: self.nagramiXVideoNowPlayingTitle, status: status, isPictureInPicture: self.nagramiXWebPiPTransitionStarted, control: { [weak self, weak node] action in
                        guard let self, let node, self.videoNode === node, node.ownsContentNode,
                              !self.nagramiXRetiringPiP else { return }
                        switch action {
                        case .playback(.play):
                            self.nagramiXResumePlayback(node)
                        case .playback(.pause):
                            self.nagramiXSilentStart = nil
                            node.pause()
                        case let .seek(position):
                            _ = self.nagramiXPlaybackCommandId.modify { $0 &+ 1 }
                            node.seek(position)
                        default: break
                        }
                    })
                }
                switch status.status {
                case .playing:
                    active = true
                case let .buffering(_, whilePlaying, _, _):
                    active = whilePlaying
                default:
                    break
                }
            }
        }
        // Keeping the audio session alone does not keep the native video renderer
        // requesting frames outside UIKit hierarchy.
        self.videoNode?.setNagramiXBackgroundPlayback(id: self.nagramiXBackgroundVideoId, active: (active || ownsYouTubePlayer) && NagramiXTabSettings.backgroundVideoPlaybackEnabled)
        self.context.sharedContext.mediaManager.setNagramiXBackgroundVideoPlayback(id: self.nagramiXBackgroundVideoId, active: active)
        self.context.sharedContext.mediaManager.setNagramiXVideoNowPlaying(id: self.nagramiXBackgroundVideoId,
            state: (NagramiXTabSettings.backgroundVideoPlaybackEnabled || self.nagramiXWebPiPTransitionStarted) ? nowPlaying : nil)
    }
    
    override func title() -> Signal<String, NoError> {
        return self._title.get()
    }
    
    override func titleContent() -> Signal<GalleryTitleView.Content?, NoError> {
        return self._titleContent.get()
    }
    
    override func rightBarButtonItems() -> Signal<[UIBarButtonItem]?, NoError> {
        return self._rightBarButtonItems.get()
    }
    
    @objc func statusButtonPressed() {
        if let videoNode = self.videoNode {
            func play() {
                self.nagramiXResumePlayback(videoNode)
            }
            if let fetchStatus = self.fetchStatus, case .Local = fetchStatus {
                self.toggleControlsVisibility()
            }
            
            if let fetchStatus = self.fetchStatus {
                switch fetchStatus {
                    case .Local:
                        play()
                    case .Remote, .Paused:
                        if self.requiresDownload {
                            self.fetchControls?.fetch()
                        } else {
                            play()
                        }
                    case .Fetching:
                        self.fetchControls?.cancel()
                }
            } else {
                play()
            }
        }
    }
    

    // Synchronous ownership transfer: a second tap or a recycled gallery
    // cannot start another overlay while the first one is being dismissed.
    // Keep the original content owner until WebKit/AVKit confirms actual PiP.
    // Failure or cancellation restores this exact gallery, never an overlay.
    private func nagramiXBeginWebPictureInPicture() -> Bool {
        guard !self.nagramiXWebPiPTransitionStarted, self.hasPictureInPicture,
              self.isCentral == true,
              let videoNode = self.videoNode, videoNode.ownsContentNode, self.validLayout != nil,
              let controller = self.galleryController(), controller.nagramiXPiPGalleryNode != nil,
              let window = self.baseNavigationController()?.currentWindow ?? (controller.view.window as? WindowHost),
              self.context.sharedContext.mediaManager.currentPictureInPictureNode == nil else { return false }
        let generation = UUID()
        self.nagramiXSystemWebPiPGeneration = generation
        self.nagramiXSystemWebPiPKeeper = self
        self.nagramiXWebPiPTransitionStarted = true
        self.nagramiXWebPiPHasStarted = false
        self.activePictureInPictureController = controller
        self.nagramiXPiPPresentationWindow = window
        self.context.sharedContext.mediaManager.currentPictureInPictureNode = self
        videoNode.setNagramiXNativePiPRestore { [weak self] completion in
            guard let self, self.nagramiXSystemWebPiPGeneration == generation else { completion(false); return }
            self.nagramiXRestoreSystemWebPiP(completion)
        }
        self.nagramiXSystemWebPiPDisposable.set((videoNode.isNativePictureInPictureActive |> deliverOnMainQueue).start(next: { [weak self] active in
            guard let self, self.nagramiXSystemWebPiPGeneration == generation else { return }
            if active {
                guard !self.nagramiXWebPiPHasStarted else { return }
                if self.nagramiXRetiringPiP {
                    self.nagramiXWebPiPHasStarted = true
                    self.nagramiXCancelPiPEntryTimer()
                    videoNode.exitNativePictureInPicture()
                    return
                }
                guard self.nagramiXBeginNativePiPVisualTransition() else {
                    self.nagramiXFinishSystemWebPiP(stop: true)
                    return
                }
                self.nagramiXWebPiPHasStarted = true
                guard self.nagramiXCommitPiPHandoff(controller) else { self.nagramiXFinishSystemWebPiP(stop: true); return }
                if self.nagramiXWebExpandWhenStarted {
                    self.nagramiXWebExpandWhenStarted = false
                    DispatchQueue.main.async { [weak self] in self?.expandPIP() }
                }
                self.nagramiXUpdateBackgroundVideoPlayback()
            } else if self.nagramiXWebPiPHasStarted {
                if self.nagramiXSystemWebPiPRestoring {
                    self.nagramiXPiPVisualState.stopped()
                    self.nagramiXTryFinishNativePiPRestore()
                } else {
                    self.nagramiXFinishSystemWebPiP(stop: false)
                }
            }
        }))
        self.nagramiXTryEnterEmbeddedPiP(videoNode)
        self.nagramiXUpdateBackgroundVideoPlayback()
        return true
    }

    private func nagramiXTryEnterEmbeddedPiP(_ videoNode: UniversalVideoNode) {
        guard !self.nagramiXWebPiPEntryAccepted, let generation = self.nagramiXSystemWebPiPGeneration else { return }
        self.nagramiXWebPiPEntryAccepted = true
        let accepted = videoNode.enterNativePictureInPicture()
        guard self.nagramiXSystemWebPiPGeneration == generation else { return }
        self.nagramiXWebPiPEntryAccepted = accepted
        if accepted {
            // Allow five seconds for frame discovery and three for system presentation.
            // The single gallery timer still cancels on paging, preference changes or timeout.
            self.nagramiXPiPEntryDeadline = CACurrentMediaTime() + 8.0
        }
    }

    private func nagramiXRestoreSystemWebPiP(_ completion: @escaping (Bool) -> Void) {
        guard !self.nagramiXRetiringPiP else { completion(false); return }
        if self.nagramiXSystemWebPiPRestoring {
            self.nagramiXWebRestoreCompletions.append(completion)
            return
        }
        guard self.nagramiXWebPiPHasStarted, let controller = self.activePictureInPictureController,
              let gallery = controller.nagramiXPiPGalleryNode,
              let window = self.nagramiXPiPPresentationWindow,
              self.context.sharedContext.mediaManager.currentPictureInPictureNode === self else { completion(false); return }
        self.nagramiXSystemWebPiPRestoring = true
        self.nagramiXWebRestoreCompletions.append(completion)
        self.nagramiXPiPHandoffFadeFinished = true
        self.nagramiXCompletePiPHandoff(controller)
        controller.view.layer.removeAnimation(forKey: "opacity")
        gallery.nagramiXPrepareNativePiPRestore()
        let pauseCoveredVideo = self.nagramiXPauseAfterRestore()
        self.nagramiXPiPVisualState.restore()
        self.nagramiXSetNativePictureInPicturePlaceholderSuppressed(true)
        _ = gallery.nagramiXPrepareNativePiPBackdrop()
        gallery.nagramiXShowNativePiPBackdrop()
        let generation = self.nagramiXPiPHandoffGeneration
        let webGeneration = self.nagramiXSystemWebPiPGeneration
        let previousArguments = controller.presentationArguments
        controller.presentationArguments = nil
        let check = self.nagramiXAwaitNativePiPPresentation(controller: controller, generation: generation, completion: { [weak self, weak controller] restored in
            guard let self, self.nagramiXSystemWebPiPGeneration == webGeneration,
                  generation == self.nagramiXPiPHandoffGeneration else { return }
            let callbacks = self.nagramiXWebRestoreCompletions
            self.nagramiXWebRestoreCompletions.removeAll()
            guard restored, self.nagramiXPiPVisualState.presented(generation: generation) else {
                controller?.view.alpha = 0.0
                controller?.presentingViewController?.dismiss(animated: false, completion: nil)
                self.nagramiXSystemWebPiPRestoring = false
                self.nagramiXPiPVisualState.restoreFailed()
                callbacks.forEach { $0(false) }
                if self.nagramiXPiPVisualState.hasStopped { self.nagramiXFinishSystemWebPiP(stop: false) }
                return
            }
            self.nagramiXSystemWebPiPWasRestored = true
            pauseCoveredVideo?()
            self.nagramiXPiPRestoreDeadline = CACurrentMediaTime() + 5.0
            controller?.view.layer.removeAnimation(forKey: "opacity")
            controller?.view.alpha = 1.0
            self.nagramiXPiPRestoreTimer?.invalidate()
            let timer = SwiftSignalKit.Timer(timeout: 0.05, repeat: true, completion: { [weak self] in
                self?.nagramiXTryFinishNativePiPRestore()
            }, queue: Queue.mainQueue())
            self.nagramiXPiPRestoreTimer = timer
            timer.start()
            // Confirm UI attachment to let WebKit stop PiP. The poster remains
            // above its source until the inactive callback and a display turn.
            callbacks.forEach { $0(true) }
            self.nagramiXTryFinishNativePiPRestore()
        })
        window.present(controller, on: .root, blockInteraction: false, completion: check)
        DispatchQueue.main.async(execute: check)
        controller.presentationArguments = previousArguments
    }

    private func nagramiXFinishSystemWebPiP(stop: Bool) {
        guard self.nagramiXWebPiPTransitionStarted else { return }
        self.nagramiXCancelPiPEntryTimer()
        self.nagramiXWebExpandWhenStarted = false
        let callbacks = self.nagramiXWebRestoreCompletions
        self.nagramiXWebRestoreCompletions.removeAll()
        let restored = self.nagramiXSystemWebPiPWasRestored
        let wasStarted = self.nagramiXWebPiPHasStarted
        self.nagramiXSystemWebPiPGeneration = nil
        self.nagramiXWebPiPTransitionStarted = false
        self.nagramiXWebPiPEntryAccepted = false
        self.nagramiXWebPiPHasStarted = false
        self.nagramiXSystemWebPiPRestoring = false
        self.nagramiXSystemWebPiPWasRestored = false
        self.nagramiXSystemWebPiPDisposable.set(nil)
        self.activePictureInPictureController?.nagramiXPiPGalleryNode?.nagramiXResetNativePictureInPictureSwipe(owner: self, restoreChatTransition: false)
        self.videoNode?.setNagramiXNativePiPRestore(nil)
        if stop { self.videoNode?.exitNativePictureInPicture() }
        if wasStarted && !restored && self.videoNode?.ownsContentNode == true { self.videoNode?.pause() }
        if let controller = self.activePictureInPictureController {
            if !wasStarted || restored { controller.view.alpha = 1.0 }
            controller.nagramiXPiPGalleryNode?.nagramiXFinishNativePiPBackdrop(owner: self, animated: false)
        }
        if self.context.sharedContext.mediaManager.currentPictureInPictureNode === self {
            self.context.sharedContext.mediaManager.currentPictureInPictureNode = nil
        }
        self.activePictureInPictureController = nil
        self.nagramiXPiPPresentationWindow = nil
        self.nagramiXFinishNativePiPVisualTransition(animated: false)
        self.nagramiXUpdateBackgroundVideoPlayback()
        callbacks.forEach { $0(false) }
        self.nagramiXSystemWebPiPKeeper = nil
    }

    private func nagramiXCancelPiPEntryTimer() {
        self.nagramiXCheckingReplacement = false
        self.nagramiXReplacingPausedVideo = false
        if Self.nagramiXPendingPiPRequest === self {
            Self.nagramiXPendingPiPRequest = nil
            if let owner = self.context.sharedContext.mediaManager.currentPictureInPictureNode as? UniversalVideoGalleryItemNode,
               owner !== self, owner.nagramiXRetiringPiP, !owner.nagramiXPlaybackFinished,
               owner.nagramiXPiPVisualState.phase == .active || owner.nagramiXWebPiPHasStarted || owner.nagramiXPiPEntryTimer == nil {
                // A cancelled/timed-out replacement may be retried by another tap.
                owner.nagramiXRetiringPiP = false
                (owner.nativePictureInPictureContent as? NativePictureInPictureContentImpl)?.setRetiringForReplacement(false)
            }
        }
        self.nagramiXPiPEntryGeneration &+= 1
        self.nagramiXPiPEntryTimer?.invalidate()
        self.nagramiXPiPEntryTimer = nil
        self.nagramiXPiPEntryVideoNode = nil
    }

    func prepareForGalleryDismissal() {
        self.nagramiXSilentStart = nil
        self.isAnimatingOut = true
        self.playOnContentOwnership = false
        if self.nagramiXPiPVisualState.phase == .waiting || self.nagramiXPiPVisualState.phase == .starting {
            self.nagramiXAbortPiPEntry()
        }
        if let status = self.playerStatusValue {
            self.maybeStorePlaybackStatus(status: status)
        }
        if self.nagramiXPiPVisualState.phase == .idle, let video = self.videoNode, video.ownsContentNode {
            video.pause()
        }
    }

    private func nagramiXAbortPiPEntry() {
        self.nagramiXCancelPiPEntryTimer()
        if self.nagramiXWebPiPTransitionStarted {
            self.nagramiXFinishSystemWebPiP(stop: true)
        } else {
            let content = self.nativePictureInPictureContent as? NativePictureInPictureContentImpl
            content?.cancelPendingStart()
            if self.nativePictureInPictureContent === content { self.nativePictureInPictureContent = nil }
            if self.context.sharedContext.mediaManager.currentPictureInPictureNode === self {
                self.context.sharedContext.mediaManager.currentPictureInPictureNode = nil
            }
            self.activePictureInPictureController?.view.layer.removeAnimation(forKey: "opacity")
            self.activePictureInPictureController?.view.alpha = 1.0
            self.activePictureInPictureController = nil
            self.nagramiXPiPPresentationWindow = nil
            self.nagramiXFinishNativePiPVisualTransition(animated: false)
        }
        self.galleryController()?.nagramiXPiPGalleryNode?.nagramiXResetNativePictureInPictureSwipe(owner: self)
    }

    // The player in PiP owns the window until didStop. A different player may own the sound.
    private var nagramiXOtherPiP: UniversalVideoGalleryItemNode? {
        guard self.isCentral == true, !self.isAnimatingOut, !self.isLivePhoto,
              let item = self.item,
              let owner = self.context.sharedContext.mediaManager.currentPictureInPictureNode as? UniversalVideoGalleryItemNode,
              owner !== self, !owner.nagramiXRetiringPiP,
              owner.nagramiXPiPVisualState.phase == .active,
              owner.item?.content.id != item.content.id else { return nil }
        return owner
    }

    private func nagramiXPauseForOtherVideo() {
        self.nagramiXSilentStart = nil
        guard let node = self.videoNode, node.ownsContentNode || self.context.sharedContext.mediaManager.currentPictureInPictureNode === self else { return }
        // A status already queued before pause must not take playback back.
        self.nagramiXAwaitingPause = true
        node.pause()
    }

    private func nagramiXStartAlongsidePiP(_ node: UniversalVideoNode, seek: MediaPlayerSeek) -> Bool {
        guard let owner = self.nagramiXOtherPiP, self.videoNode === node, node.ownsContentNode else { return false }
        owner.nagramiXCompetingGallery = self
        self.nagramiXAwaitingPause = false
        self.nagramiXObservedPlaying = false
        if self.item?.content is NativeVideoContent || self.item?.content is HLSVideoContent {
            // Prepare frames without taking the active PiP audio session during buffering.
            self.nagramiXSilentStart = node
            node.setSoundEnabled(false)
            if case let .timecode(time) = seek { node.seek(time) }
            node.play()
        } else if let item = self.item, nagramiXUsesEmbeddedPictureInPicture(item) {
            var source: NagramiXGalleryPlaybackPreparation?
            self.context.sharedContext.mediaManager.universalVideoManager.withUniversalVideoContent(id: item.content.id) {
                source = $0 as? NagramiXGalleryPlaybackPreparation
            }
            guard let source else { return false }
            if case let .timecode(time) = seek { node.seek(time) }
            source.nagramiXPrepareGalleryPlayback { [weak self, weak node] in
                guard let self, let node, node === self.videoNode, node.ownsContentNode,
                      self.isCentral == true, !self.isAnimatingOut, !self.nagramiXAwaitingPause else { return false }
                if let owner = self.nagramiXOtherPiP {
                    owner.nagramiXCompetingGallery = self
                    owner.nagramiXPauseForOtherVideo()
                }
                self.nagramiXObservedPlaying = true
                return true
            }
        } else {
            return false
        }
        return true
    }

    @discardableResult
    private func nagramiXPauseCompetingGallery() -> Bool {
        if let gallery = self.nagramiXCompetingGallery, gallery.nagramiXOtherPiP === self {
            gallery.nagramiXPauseForOtherVideo()
            return true
        }
        return false
    }

    // At presentation completion the old PiP owner may already have received didStop.
    // Capture the exact gallery and video while the two are still paired.
    private func nagramiXPauseAfterRestore() -> (() -> Void)? {
        guard let gallery = self.nagramiXCompetingGallery, gallery.nagramiXOtherPiP === self,
              let video = gallery.videoNode else { return nil }
        return { [weak self, weak gallery, weak video] in
            guard let self, let gallery, let video, gallery.videoNode === video,
                  gallery === self.nagramiXCompetingGallery, gallery.isCentral == true,
                  !gallery.isAnimatingOut, video.ownsContentNode else { return }
            let owner = self.context.sharedContext.mediaManager.currentPictureInPictureNode
            guard owner == nil || owner === self else { return }
            gallery.nagramiXPauseForOtherVideo()
        }
    }

    fileprivate func nagramiXSetPiPPlaying(_ playing: Bool, node: UniversalVideoNode) {
        guard self.videoNode === node, !self.nagramiXRetiringPiP,
              self.context.sharedContext.mediaManager.currentPictureInPictureNode === self else { return }
        if playing {
            self.nagramiXResumePlayback(node)
        } else {
            node.pause()
        }
    }

    private func nagramiXResumePlayback(_ node: UniversalVideoNode) {
        guard self.videoNode === node, !self.nagramiXRetiringPiP, !self.nagramiXPlaybackFinished else { return }
        _ = self.nagramiXPlaybackCommandId.modify { $0 &+ 1 }
        let wasPausedForOtherVideo = self.nagramiXAwaitingPause
        self.nagramiXAwaitingPause = false
        self.nagramiXObservedPlaying = false
        if self.context.sharedContext.mediaManager.currentPictureInPictureNode === self {
            let pausedCompetitor = self.nagramiXPauseCompetingGallery()
            if !pausedCompetitor && !wasPausedForOtherVideo {
                node.play()
                return
            }
        } else if self.nagramiXStartAlongsidePiP(node, seek: .none) {
            return
        }
        if nagramiXUsesEmbeddedPictureInPicture(self.item) {
            node.play()
        } else {
            node.playOnceWithSound(playAndRecord: false, seek: .none, actionAtEnd: self.actionAtEnd)
        }
    }

    private func nagramiXFinishPlayback(_ node: UniversalVideoNode) {
        guard self.videoNode === node, !self.nagramiXPlaybackFinished, !self.isLivePhoto else { return }
        let ownsPiP = self.context.sharedContext.mediaManager.currentPictureInPictureNode === self
        let controller = self.galleryController()
        let visible = self.isCentral == true && controller?.view.window != nil
            && controller?.nagramiXPiPGalleryNode?.pager.centralItemNode() === self
        guard ownsPiP || (visible && node.ownsContentNode) else { return }
        self.nagramiXPlaybackFinished = true
        if let status = self.playerStatusValue { self.maybeStorePlaybackStatus(status: status) }
        self.nagramiXAwaitingPause = true
        self.nagramiXObservedPlaying = false
        self.nagramiXSilentStart = nil
        self.playOnContentOwnership = false
        self.playbackBeforePaging = nil
        node.pause()
        self.isPlaying = false
        self.isPlayingPromise.set(false)
        if self.nagramiXPiPVisualState.phase == .waiting || self.nagramiXPiPVisualState.phase == .starting {
            self.nagramiXAbortPiPEntry()
        }
        if ownsPiP {
            self.nagramiXRetiringPiP = true
            if self.nagramiXWebPiPTransitionStarted {
                node.exitNativePictureInPicture()
            } else if #available(iOS 15.0, *),
                      let content = self.nativePictureInPictureContent as? NativePictureInPictureContentImpl {
                content.setRetiringForReplacement(true)
                content.stop()
            }
        }
        self.nagramiXUpdateBackgroundVideoPlayback()
        if visible {
            controller?.nagramiXPiPGalleryNode?.dismiss?()
        }
    }

    private func nagramiXObservePlayback(_ status: MediaPlayerStatus?, node: UniversalVideoNode) {
        guard let status, self.videoNode === node, node.ownsContentNode || self.context.sharedContext.mediaManager.currentPictureInPictureNode === self else { return }
        switch status.status {
        case .paused:
            if nagramiXUsesEmbeddedPictureInPicture(self.item) { self.nagramiXAwaitingPause = false }
            self.nagramiXObservedPlaying = false
        case .buffering:
            break
        case .playing:
            if self.nagramiXAwaitingPause {
                if self.nagramiXOtherPiP != nil || self.context.sharedContext.mediaManager.currentPictureInPictureNode === self {
                    node.pause()
                    return
                }
                self.nagramiXAwaitingPause = false
            }
            let silentStart = self.nagramiXSilentStart === node
            if self.nagramiXYoutubeId != nil && !self.nagramiXYoutubeAvailability.hasPlayableVideo { return }
            guard status.soundEnabled || silentStart else { return }
            self.nagramiXHasPlayedCurrentVideo = true
            guard !self.nagramiXObservedPlaying || silentStart else { return }
            if silentStart && status.soundEnabled { return }
            self.nagramiXObservedPlaying = true
            if let owner = self.nagramiXOtherPiP {
                owner.nagramiXCompetingGallery = self
                owner.nagramiXPauseForOtherVideo()
            } else if self.nagramiXWebPiPHasStarted, !self.nagramiXRetiringPiP,
                      self.context.sharedContext.mediaManager.currentPictureInPictureNode === self {
                // AVPlayer delivers system Play directly and needs its managed audio session back.
                if self.nagramiXPauseCompetingGallery(),
                   self.item?.content is SystemVideoContent || self.item?.content is PlatformVideoContent {
                    node.play()
                }
            }
            if silentStart {
                self.nagramiXSilentStart = nil
                if self.isCentral == true && !self.isAnimatingOut {
                    node.playOnceWithSound(playAndRecord: false, seek: .none, actionAtEnd: self.actionAtEnd)
                }
            }
        }
    }

    private func nagramiXCheckReplacement(_ owner: UniversalVideoGalleryItemNode, videoNode: UniversalVideoNode) {
        guard !owner.nagramiXRetiringPiP else { return }
        guard self.nagramiXUsesWatchControls else { owner.nagramiXYieldPiPForReplacement(); return }
        guard !self.nagramiXCheckingReplacement, let source = self.nagramiXYoutubeSource else { return }
        self.nagramiXCheckingReplacement = true
        let generation = self.nagramiXPiPEntryGeneration
        source.checkWatchPictureInPicture { [weak self, weak source, weak owner, weak videoNode] ready in
            guard let self, self.nagramiXPiPEntryGeneration == generation else { return }
            self.nagramiXCheckingReplacement = false
            guard let source, source === self.nagramiXYoutubeSource, let owner, let videoNode,
                  self.context.sharedContext.mediaManager.currentPictureInPictureNode === owner,
                  self.videoNode === videoNode, videoNode.ownsContentNode, videoNode.view.window != nil,
                  self.isCentral == true, !self.isAnimatingOut, self.hasPictureInPicture,
                  self.nagramiXPiPVisualState.phase == .waiting, CACurrentMediaTime() < self.nagramiXPiPEntryDeadline else { return }
            if ready {
                owner.nagramiXYieldPiPForReplacement()
            } else {
                self.nagramiXAbortPiPEntry()
            }
        }
    }

    private func nagramiXYieldPiPForReplacement() {
        guard !self.nagramiXRetiringPiP,
              self.context.sharedContext.mediaManager.currentPictureInPictureNode === self,
              self.nagramiXPiPVisualState.phase != .restoring else { return }
        self.nagramiXRetiringPiP = true
        if self.nagramiXWebPiPTransitionStarted {
            if self.nagramiXWebPiPHasStarted {
                self.videoNode?.exitNativePictureInPicture()
            } else if !self.nagramiXWebPiPEntryAccepted {
                self.nagramiXAbortPiPEntry()
            }
        } else if let content = self.nativePictureInPictureContent as? NativePictureInPictureContentImpl {
            content.setRetiringForReplacement(true)
            if !content.isStarting { content.stop() }
        }
        // An accepted start completes asynchronously. Its didStart handler stops
        // that session without dismissing the gallery or committing a handoff.
    }

    private func nagramiXReleaseStoppedNativeSession() {
        guard let owner = self.context.sharedContext.mediaManager.currentPictureInPictureNode as? UniversalVideoGalleryItemNode,
              !owner.nagramiXRetiringPiP,
              owner.nagramiXPiPVisualState.phase == .active || (owner.nagramiXPiPVisualState.phase == .starting && owner.nagramiXPiPEntryTimer == nil),
              let content = owner.nativePictureInPictureContent as? NativePictureInPictureContentImpl,
              !owner.nagramiXWebPiPTransitionStarted, !content.isStartingOrActive else { return }
        owner.nagramiXAbortPiPEntry()
    }

    @discardableResult
    private func nagramiXRequestPictureInPicture() -> Bool {
        guard !self.isAnimatingOut, self.hasPictureInPicture else { return false }
        self.nagramiXReleaseStoppedNativeSession()
        if self.nagramiXPiPVisualState.phase == .waiting || self.nagramiXPiPVisualState.phase == .starting { return true }
        if self.nagramiXPiPVisualState.phase == .active || self.nagramiXPiPVisualState.phase == .restoring { return false }
        guard self.nagramiXPiPVisualState.phase == .idle, self.hasPictureInPicture,
              self.isCentral == true, let videoNode = self.videoNode,
              let gallery = self.galleryController()?.nagramiXPiPGalleryNode else {
            self.galleryController()?.nagramiXPiPGalleryNode?.nagramiXResetNativePictureInPictureSwipe(owner: self)
            return false
        }
        let previous = Self.nagramiXPendingPiPRequest
        Self.nagramiXPendingPiPRequest = self
        if let previous, previous !== self {
            if previous.context.sharedContext.mediaManager.currentPictureInPictureNode !== previous {
                previous.nagramiXAbortPiPEntry()
            }
        }
        self.nagramiXPiPVisualState.request()
        self.nagramiXPiPEntryGeneration &+= 1
        let generation = self.nagramiXPiPEntryGeneration
        self.nagramiXPiPEntryVideoNode = videoNode
        self.nagramiXPiPEntryDeadline = CACurrentMediaTime() + 5.0
        gallery.nagramiXLockNativePictureInPictureSwipe()
        let timer = SwiftSignalKit.Timer(timeout: 1.0 / 30.0, repeat: true, completion: { [weak self] in
            guard let self, self.nagramiXPiPEntryGeneration == generation else { return }
            self.nagramiXTryStartPictureInPicture()
        }, queue: Queue.mainQueue())
        self.nagramiXPiPEntryTimer = timer
        timer.start()
        self.nagramiXTryStartPictureInPicture()
        return true
    }

    private func nagramiXTryStartPictureInPicture() {
        guard self.nagramiXPiPVisualState.phase == .waiting || self.nagramiXPiPVisualState.phase == .starting else { return }
        guard self.hasPictureInPicture, self.isCentral == true, let videoNode = self.videoNode,
              videoNode === self.nagramiXPiPEntryVideoNode, CACurrentMediaTime() < self.nagramiXPiPEntryDeadline else {
            self.nagramiXAbortPiPEntry()
            return
        }
        if let owner = self.context.sharedContext.mediaManager.currentPictureInPictureNode, owner !== self {
            guard let owner = owner as? UniversalVideoGalleryItemNode else {
                self.nagramiXAbortPiPEntry()
                return
            }
            self.nagramiXReleaseStoppedNativeSession()
            let sourceReady = nagramiXUsesEmbeddedPictureInPicture(self.item)
                ? self.nagramiXYoutubeId == nil || self.nagramiXYoutubeAvailability.canPlayInPiP
                : videoNode.getVideoLayer() != nil
            if self.validLayout != nil, videoNode.ownsContentNode, videoNode.view.window != nil,
               self.nagramiXSilentStart == nil, let status = self.playerStatusValue {
                if status.status == .paused && !self.nagramiXHasPlayedCurrentVideo {
                    // An explicit PiP request can be the first Play on this source.
                    if !self.nagramiXReplacingPausedVideo {
                        self.nagramiXReplacingPausedVideo = self.nagramiXStartAlongsidePiP(videoNode, seek: .none)
                    }
                } else if sourceReady && (status.status == .playing || status.status == .paused) {
                    self.nagramiXReplacingPausedVideo = true
                    self.nagramiXCheckReplacement(owner, videoNode: videoNode)
                }
            }
        }
        // Ownership and attachment can arrive after a tap or swipe. Keep the same
        // request until its source is ready, including while the prior PiP closes.
        guard self.validLayout != nil, videoNode.ownsContentNode, videoNode.view.window != nil,
              self.context.sharedContext.mediaManager.currentPictureInPictureNode == nil || self.context.sharedContext.mediaManager.currentPictureInPictureNode === self else { return }
        if self.nagramiXWebPiPTransitionStarted {
            self.nagramiXTryEnterEmbeddedPiP(videoNode)
            return
        }
        guard self.nagramiXPiPVisualState.phase == .waiting else { return }
        if nagramiXUsesEmbeddedPictureInPicture(self.item) {
            if !self.nagramiXBeginWebPictureInPicture(), self.nagramiXPiPVisualState.phase != .waiting { self.nagramiXAbortPiPEntry() }
            return
        }
        if #available(iOS 15.0, *) {
            if let content = self.nativePictureInPictureContent as? NativePictureInPictureContentImpl, !content.matchesSourceLayer {
                content.cancelPendingStart()
                self.nativePictureInPictureContent = nil
            }
            if self.nativePictureInPictureContent == nil { self.setupNativePictureInPicture() }
            guard let content = self.nativePictureInPictureContent as? NativePictureInPictureContentImpl,
                  content.canBeginPictureInPicture,
                  self.videoNode?.getVideoLayer() != nil else { return }
            // Telegram lets AVKit decide admission. Renderer snapshot readiness
            // is a restore-cover condition, not an extra entry/aspect-ratio gate.
            guard self.nagramiXBeginNativePiPVisualTransition() else { return }
            self.context.sharedContext.mediaManager.currentPictureInPictureNode = self
            self.context.engine.accountData.addAppLogEvent(type: "pip_btn")
            if !content.beginPictureInPicture() { self.nagramiXAbortPiPEntry() }
        } else {
            self.nagramiXAbortPiPEntry()
        }
    }

    private func nagramiXBeginPiPHandoff(_ controller: ViewController) {
        guard !self.nagramiXPiPHandoffStarted else { return }
        self.nagramiXPiPHandoffStarted = true
        self.nagramiXPiPHandoffFadeFinished = false
        let generation = self.nagramiXPiPHandoffGeneration
        // Native Telegram starts this fade in WillStart, while AVKit animates
        // the original layer. No client poster is put over the departing video.
        self.beginCustomDismiss(.pip)
        controller.view.alpha = 0.0
        controller.view.layer.animateAlpha(from: 1.0, to: 0.0, duration: 0.2, completion: { [weak self, weak controller] _ in
            guard let self, let controller, generation == self.nagramiXPiPHandoffGeneration,
                  self.nagramiXPiPHandoffStarted else { return }
            self.nagramiXPiPHandoffFadeFinished = true
            self.nagramiXCompletePiPHandoff(controller)
        })
    }

    private func nagramiXCompletePiPHandoff(_ controller: ViewController) {
        guard self.nagramiXPiPVisualState.phase == .active,
              self.nagramiXPiPHandoffFadeFinished, !self.nagramiXPiPHandoffCompleted,
              self.activePictureInPictureController === controller,
              self.context.sharedContext.mediaManager.currentPictureInPictureNode === self else { return }
        self.nagramiXPiPHandoffCompleted = true
        self.completeCustomDismiss(true)
    }

    private func nagramiXCommitPiPHandoff(_ controller: ViewController) -> Bool {
        guard self.hasPictureInPicture, self.isCentral == true,
              self.videoNode === self.nagramiXPiPSourceVideoNode,
              self.context.sharedContext.mediaManager.currentPictureInPictureNode === self,
              self.nagramiXPiPVisualState.didStart() else { return false }
        if self.nagramiXReplacingPausedVideo, let node = self.videoNode, node.ownsContentNode,
           self.playerStatusValue?.status == .paused {
            self.nagramiXAwaitingPause = false
            if nagramiXUsesEmbeddedPictureInPicture(self.item) {
                node.play()
            } else {
                node.playOnceWithSound(playAndRecord: false, seek: .none, actionAtEnd: self.actionAtEnd)
            }
        }
        self.nagramiXCancelPiPEntryTimer()
        // DidStart is the boundary for exposing the real chat. AVKit animates
        // its window independently. A remaining gallery fade displays the empty
        // source rectangle after the video has already moved.
        if !self.nagramiXPiPHandoffStarted {
            self.nagramiXPiPHandoffStarted = true
            self.beginCustomDismiss(.pip)
        }
        self.nagramiXPiPHandoffFadeFinished = true
        controller.view.layer.removeAnimation(forKey: "opacity")
        controller.view.alpha = 0.0
        self.nagramiXCompletePiPHandoff(controller)
        return true
    }

    private func nagramiXApplyVideoDimensions(_ dimensions: CGSize, afterPiPStop: Bool = false) {
        guard NagramiXPiPVideoGeometry.isValid(dimensions) else { return }
        if self.nagramiXPiPVisualState.phase != .idle && self.nagramiXPiPVisualState.phase != .waiting && !(afterPiPStop && self.nagramiXPiPVisualState.phase == .restoring && self.nagramiXPiPVisualState.presentationComplete && self.nagramiXPiPVisualState.hasStopped) {
            self.nagramiXPiPDeferredDimensions = dimensions
            return
        }
        guard let zoomable = self.zoomableContent else { return }
        let scale: CGFloat = self.item?.content is WebEmbedVideoContent ? 1.0 : 2.0
        let size = CGSize(width: dimensions.width * scale, height: dimensions.height * scale)
        guard NagramiXPiPVideoGeometry.isValid(size) else { return }
        if !zoomable.0.equalTo(size) {
            self.zoomableContent = (size, zoomable.1)
            self.videoNode?.updateLayout(size: size, actualSize: dimensions, transition: .immediate)
        }
    }

    private func setupNativePictureInPicture() {
        guard self.hasPictureInPicture, let item = self.item, let videoNode = self.videoNode else {
            return
        }
        
        if videoNode.getVideoLayer() == nil {
            return
        }
        
        if let contentInfo = item.contentInfo {
            switch contentInfo {
            case let .message(message, mediaSubject):
                self.footerContentNode.setMessage(message, mediaSubject: mediaSubject, displayInfo: !item.displayInfoOnTop, peerIsCopyProtected: item.peerIsCopyProtected, displayPictureInPictureButton: self.hasPictureInPicture, settingsButtonState: self.settingsButtonState, displayStickersButton: self.displayStickersButton)
            case let .webPage(webPage, media, _):
                self.footerContentNode.setWebPage(webPage, media: media)
            }
        }
        var hiddenMedia: (MessageId, Media)? = nil
        switch item.contentInfo {
        case let .message(message, _):
            for media in message.effectiveMedia {
                if let media = media as? TelegramMediaImage {
                    hiddenMedia = (message.id, media)
                } else if let media = media as? TelegramMediaFile, media.isVideo {
                    hiddenMedia = (message.id, media)
                }
            }
        default:
            break
        }
        
        if #available(iOS 15.0, *) {
            var didExpand = false
            let content = NativePictureInPictureContentImpl(context: self.context, mediaManager: self.context.sharedContext.mediaManager, accountId: self.context.account.id, hiddenMedia: hiddenMedia, videoNode: videoNode, canSkip: true, willBegin: { [weak self] content in
                guard let self, self.nativePictureInPictureContent === content,
                      let controller = self.galleryController(),
                      let window = self.baseNavigationController()?.currentWindow ?? (controller.view.window as? WindowHost),
                      self.context.sharedContext.mediaManager.currentPictureInPictureNode == nil || self.context.sharedContext.mediaManager.currentPictureInPictureNode === self else {
                    content.cancelPendingStart()
                    return
                }
                
                guard !self.nagramiXRetiringPiP else { return }
                guard self.nagramiXBeginNativePiPVisualTransition() else { content.cancelPendingStart(); return }
                self.nagramiXPiPPresentationWindow = window
                self.activePictureInPictureController = controller
                self.context.sharedContext.mediaManager.currentPictureInPictureNode = self
                didExpand = false
                self.nagramiXBeginPiPHandoff(controller)
            }, didBegin: { [weak self] content in
                guard let self, self.nativePictureInPictureContent === content else { return }
                if self.nagramiXRetiringPiP {
                    self.nagramiXCancelPiPEntryTimer()
                    content.stop()
                    return
                }
                guard let controller = self.activePictureInPictureController else { return }
                // AVKit owns the moving video window. The chat is already
                // beneath it, with no second rounded mask or fading black host.
                guard self.nagramiXCommitPiPHandoff(controller) else { self.nagramiXAbortPiPEntry(); return }
                if let videoNode = self.videoNode {
                    videoNode.setNativePictureInPictureIsActive(false)
                }
            }, didEnd: { [weak self] content in
                guard let self, self.nativePictureInPictureContent === content,
                      !self.nagramiXHasAnotherActiveNativePictureInPictureContent(content) else {
                    return
                }
                
                let ownsContent = self.context.sharedContext.mediaManager.currentPictureInPictureNode == nil
                    || self.context.sharedContext.mediaManager.currentPictureInPictureNode === self
                self.galleryController()?.nagramiXPiPGalleryNode?.nagramiXResetNativePictureInPictureSwipe(owner: self, restoreChatTransition: false)
                if self.context.sharedContext.mediaManager.currentPictureInPictureNode === self {
                    self.context.sharedContext.mediaManager.currentPictureInPictureNode = nil
                }
                
                if self.nagramiXRetiringPiP {
                    self.nativePictureInPictureContent = nil
                    if ownsContent, self.videoNode?.ownsContentNode == true { self.videoNode?.pause() }
                }
                if ownsContent, let videoNode = self.videoNode {
                    videoNode.setNativePictureInPictureIsActive(false)
                }
                
                if !didExpand {
                    self.activePictureInPictureController = nil
                    self.nagramiXPiPPresentationWindow = nil
                    
                    self.context.engine.accountData.addAppLogEvent(type: "pip_close_btn")
                }
                self.nagramiXPiPVisualState.stopped()
                if self.nagramiXPiPVisualState.phase == .restoring {
                    self.nagramiXTryFinishNativePiPRestore()
                } else {
                    self.nagramiXFinishNativePiPVisualTransition(animated: false)
                }
            }, expand: { [weak self] completion in
                guard let self, !self.nagramiXRetiringPiP, self.context.sharedContext.mediaManager.currentPictureInPictureNode === self,
                      let controller = self.activePictureInPictureController,
                      let window = self.nagramiXPiPPresentationWindow else {
                    completion(false)
                    return
                }
                guard let gallery = controller.nagramiXPiPGalleryNode else {
                    completion(false)
                    return
                }
                self.nagramiXPiPHandoffFadeFinished = true
                self.nagramiXCompletePiPHandoff(controller)
                controller.view.layer.removeAnimation(forKey: "opacity")
                gallery.nagramiXPrepareNativePiPRestore()
                let pauseCoveredVideo = self.nagramiXPauseAfterRestore()
                self.nagramiXPiPVisualState.restore()
                let generation = self.nagramiXPiPHandoffGeneration
                self.nagramiXSetNativePictureInPicturePlaceholderSuppressed(true)
                _ = gallery.nagramiXPrepareNativePiPBackdrop()
                gallery.nagramiXShowNativePiPBackdrop()
                gallery.nagramiXResetNativePictureInPictureSwipe(owner: self, restoreChatTransition: false)
                let previousPresentationArguments = controller.presentationArguments
                controller.presentationArguments = nil
                let presentationCheck = self.nagramiXAwaitNativePiPPresentation(controller: controller, generation: generation, completion: { [weak self, weak controller] restored in
                    guard let self, let controller,
                          generation == self.nagramiXPiPHandoffGeneration else {
                        completion(false)
                        return
                    }
                    guard restored else {
                        // presentOverlay registers its dismiss proxy before
                        // attachment. Remove this exact failed presentation,
                        // including a container still waiting for readiness.
                        controller.presentingViewController?.dismiss(animated: false, completion: nil)
                        self.nagramiXPiPVisualState.restoreFailed()
                        if self.nagramiXPiPVisualState.hasStopped {
                            self.nagramiXFinishNativePiPVisualTransition(animated: false)
                        }
                        completion(false)
                        return
                    }
                    self.nagramiXPiPRestoreDeadline = CACurrentMediaTime() + 5.0
                    guard self.nagramiXPiPVisualState.presented(generation: generation) else {
                        completion(false)
                        return
                    }
                    controller.view.layoutIfNeeded()
                    controller.view.layer.removeAnimation(forKey: "opacity")
                    controller.view.alpha = 1.0
                    didExpand = true
                    pauseCoveredVideo?()
                    self.activePictureInPictureController = nil
                    self.nagramiXPiPPresentationWindow = nil
                    self.nagramiXPiPRestoreTimer?.invalidate()
                    let timer = SwiftSignalKit.Timer(timeout: 0.05, repeat: true, completion: { [weak self] in
                        self?.nagramiXTryFinishNativePiPRestore()
                    }, queue: Queue.mainQueue())
                    self.nagramiXPiPRestoreTimer = timer
                    timer.start()
                    // Let AVKit finish returning its layer. Waiting for didStop
                    // before this completion would deadlock the native restore.
                    completion(true)
                    self.nagramiXTryFinishNativePiPRestore()
                })
                window.present(controller, on: .root, blockInteraction: false, completion: presentationCheck)
                DispatchQueue.main.async(execute: presentationCheck)
                controller.presentationArguments = previousPresentationArguments
                self.updateControlsVisibility(false)
            }, failedToBegin: { [weak self] content in
                guard let self, self.nativePictureInPictureContent === content,
                      !self.nagramiXHasAnotherActiveNativePictureInPictureContent(content) else { return }
                let controller = self.activePictureInPictureController ?? self.galleryController()
                controller?.nagramiXPiPGalleryNode?.nagramiXResetNativePictureInPictureSwipe(owner: self)
                if self.context.sharedContext.mediaManager.currentPictureInPictureNode == nil
                    || self.context.sharedContext.mediaManager.currentPictureInPictureNode === self {
                    controller?.view.layer.removeAnimation(forKey: "opacity")
                    controller?.view.alpha = 1.0
                    controller?.nagramiXPiPGalleryNode?.nagramiXFinishNativePiPBackdrop(owner: self, animated: false)
                    if let videoNode = self.videoNode {
                        videoNode.setNativePictureInPictureIsActive(false)
                    }
                }
                if self.context.sharedContext.mediaManager.currentPictureInPictureNode === self {
                    self.context.sharedContext.mediaManager.currentPictureInPictureNode = nil
                }
                self.activePictureInPictureController = nil
                self.nagramiXPiPPresentationWindow = nil
                self.nativePictureInPictureContent = nil
                self.nagramiXFinishNativePiPVisualTransition(animated: false)
            }, contentId: item.content.id)
            
            content.bindPlaybackControls { [weak self, weak content, weak videoNode] playing in
                guard let self, let content, let videoNode, self.nativePictureInPictureContent === content else { return }
                self.nagramiXSetPiPPlaying(playing, node: videoNode)
            }
            self.nativePictureInPictureContent = content
        }
    }

    @objc func pictureInPictureButtonPressed() {
        guard self.hasPictureInPicture else { return }
        if self.nagramiXPiPVisualState.phase == .active {
            self.nagramiXReleaseStoppedNativeSession()
        }
        if self.nagramiXPiPVisualState.phase == .active,
           self.context.sharedContext.mediaManager.currentPictureInPictureNode === self {
            self.galleryController()?.nagramiXPiPGalleryNode?.dismiss?()
            return
        }
        self.nagramiXRequestPictureInPicture()
    }

    func expandPIP() {
        guard !self.nagramiXRetiringPiP else { return }
        if self.nagramiXWebPiPTransitionStarted {
            if !self.nagramiXWebPiPHasStarted { self.nagramiXWebExpandWhenStarted = true; return }
            self.nagramiXRestoreSystemWebPiP { [weak self] restored in
                if restored { self?.videoNode?.exitNativePictureInPicture() }
            }
            return
        }
        if #available(iOS 15.0, *) {
            if let nativePictureInPictureContent = self.nativePictureInPictureContent as? NativePictureInPictureContentImpl {
                nativePictureInPictureContent.requestExpand()
            }
        }
    }

    private func contentInfo() -> (message: Message, file: TelegramMediaFile?, isWebpage: Bool)? {
        guard let item = self.item else {
            return nil
        }
        if let contentInfo = item.contentInfo, case let .message(message, mediaSubject) = contentInfo {
            var file: TelegramMediaFile?
            var isWebpage = false
            for m in message.media {
                if let paidContent = m as? TelegramMediaPaidContent {
                    var mediaIndex: Int = 0
                    if case let .paidMediaIndex(index) = mediaSubject {
                        mediaIndex = index
                    }
                    let media = paidContent.extendedMedia[mediaIndex]
                    if case let .full(fullMedia) = media, let fullMedia = fullMedia as? TelegramMediaFile, fullMedia.isVideo {
                        file = fullMedia
                    }
                    break
                } else if let m = m as? TelegramMediaFile, m.isVideo {
                    file = m
                    break
                } else if let m = m as? TelegramMediaWebpage, case let .Loaded(content) = m.content {
                    if let f = content.file, f.isVideo {
                        file = f
                    }
                    isWebpage = true
                    break
                }
            }
            return (message, file, isWebpage)
        }
        return nil
    }

    private func canDelete() -> Bool {
        guard let (message, _, _) = self.contentInfo() else {
            return false
        }
        var canDelete = false
        if let peer = message.peers[message.id.peerId] {
            if peer is TelegramUser || peer is TelegramSecretChat {
                canDelete = true
            } else if let _ = peer as? TelegramGroup {
                canDelete = true
            } else if let channel = peer as? TelegramChannel {
                if message.flags.contains(.Incoming) {
                    canDelete = channel.hasPermission(.deleteAllMessages)
                } else {
                    canDelete = true
                }
            } else {
                canDelete = false
            }
        } else {
            canDelete = false
        }
        if let _ = message.media.first(where: { $0 is TelegramMediaPoll }) {
            canDelete = false
        }
        return canDelete
    }

    @objc private func moreButtonPressed() {
        self.moreBarButton.play()
        self.moreBarButton.contextAction?(self.moreBarButton.containerNode, nil)
    }

    private var playOnDismiss = false
    private func openMoreMenu(sourceView: UIView, gesture: ContextGesture?, adMessage: Message?, isSettings: Bool, actionsOnTop: Bool = false) {
        guard let controller = self.baseNavigationController()?.topViewController as? ViewController else {
            return
        }
                
        var dismissImpl: (() -> Void)?
        let items: Signal<(items: [ContextMenuItem], topItems: [ContextMenuItem]), NoError>
        if let adMessage {
            items = self.adMenuMainItems(message: adMessage) |> map { items in
                return (items, [])
            }
        } else {
            items = self.contextMenuMainItems(isSettings: isSettings, dismiss: {
                dismissImpl?()
            })
        }
        
        var sourceView = sourceView
        if !isSettings {
            if let value = self.galleryController()?.navigationBar?.navigationButtonContextContainer(sourceView: sourceView) {
                sourceView = value
            }
        }
        
        let contextController = makeContextController(presentationData: self.presentationData.withUpdated(theme: defaultDarkColorPresentationTheme), source: .reference(HeaderContextReferenceContentSource(controller: controller, sourceView: sourceView, actionsOnTop: actionsOnTop)), items: items |> map { items in
            if !items.topItems.isEmpty {
                return ContextController.Items(id: AnyHashable(0), content: .twoLists(items.items, items.topItems))
            } else {
                return ContextController.Items(id: AnyHashable(0), content: .list(items.items))
            }
        }, gesture: gesture)
        
        if let _ = adMessage {
            if self.isPlaying {
                self.playOnDismiss = true
                self.videoNode?.pause()
            }
            self.isShowingAdMenuPromise.set(true)
        } else if isSettings {
            self.isShowingSettingsMenuPromise.set(true)
        } else {
            self.isShowingContextMenuPromise.set(true)
        }
        controller.presentInGlobalOverlay(contextController)
        dismissImpl = { [weak contextController] in
            contextController?.dismiss()
        }
        contextController.dismissed = { [weak self] in
            Queue.mainQueue().after(isSettings ? 0.0 : 0.1, {
                guard let self else {
                    return
                }
                if let _ = adMessage {
                    if self.playOnDismiss {
                        self.playOnDismiss = false
                        self.videoNode?.play()
                    }
                    self.isShowingAdMenuPromise.set(false)
                } else if isSettings {
                    self.isShowingSettingsMenuPromise.set(false)
                } else {
                    self.isShowingContextMenuPromise.set(false)
                }
            })
        }
    }

    private func speedList(strings: PresentationStrings) -> [(String, String, Double)] {
        let speedList: [(String, String, Double)] = [
            ("0.5x", "0.5x", 0.5),
            (strings.PlaybackSpeed_Normal, "1x", 1.0),
            ("1.5x", "1.5x", 1.5),
            ("2x", "2x", 2.0)
        ]

        return speedList
    }
    
    private func presentPremiumDemo() {
        var replaceImpl: ((ViewController) -> Void)?
        let controller = self.context.sharedContext.makePremiumDemoController(context: self.context, subject: .noAds, forceDark: true, action: {
            let controller = self.context.sharedContext.makePremiumIntroController(context: self.context, source: .ads, forceDark: true, dismissed: nil)
            replaceImpl?(controller)
        }, dismissed: nil)
        replaceImpl = { [weak controller] c in
            controller?.replace(with: c)
        }
        if let navigationController = self.baseNavigationController() {
            navigationController.pushViewController(controller)
        }
    }
    
    private func adMenuMainItems(message: Message) -> Signal<[ContextMenuItem], NoError> {
        guard let adAttribute = message.adAttribute else {
            return .single([])
        }
        
        let context = self.context
        let presentationData = self.presentationData
        var actions: [ContextMenuItem] = []
        if adAttribute.canReport {
            actions.append(.action(ContextMenuActionItem(text: presentationData.strings.Chat_ContextMenu_AboutAd, textColor: .primary, textLayout: .twoLinesMax, textFont: .custom(font: Font.regular(presentationData.listsFontSize.baseDisplaySize - 1.0), height: nil, verticalOffset: nil), badge: nil, icon: { theme in
                return generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Info"), color: theme.actionSheet.primaryTextColor)
            }, iconSource: nil, action: { [weak self] _, f in
                f(.dismissWithoutContent)
                if let navigationController = self?.baseNavigationController() as? NavigationController {
                    navigationController.pushViewController(AdsInfoScreen(context: context, mode: .channel, forceDark: true))
                }
            })))
            
            actions.append(.action(ContextMenuActionItem(text: presentationData.strings.Chat_ContextMenu_ReportAd, textColor: .primary, textLayout: .twoLinesMax, textFont: .custom(font: Font.regular(presentationData.listsFontSize.baseDisplaySize - 1.0), height: nil, verticalOffset: nil), badge: nil, icon: { theme in
                return generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Restrict"), color: theme.actionSheet.primaryTextColor)
            }, iconSource: nil, action: { [weak self] _, f in
                f(.default)
                
                let _ = (context.engine.messages.reportAdMessage(opaqueId: adAttribute.opaqueId, option: nil)
                |> deliverOnMainQueue).start(next: { [weak self] result in
                    if case let .options(title, options) = result {
                        if let navigationController = self?.baseNavigationController() as? NavigationController {
                            navigationController.pushViewController(
                                AdsReportScreen(
                                    context: context,
                                    opaqueId: adAttribute.opaqueId,
                                    title: title,
                                    options: options,
                                    forceDark: true,
                                    completed: {
                                        if let navigationController = self?.baseNavigationController() as? NavigationController, let chatController = navigationController.viewControllers.last as? ChatController {
                                            chatController.removeAd(opaqueId: adAttribute.opaqueId)
                                        }
                                    }
                                )
                            )
                        }
                    }
                })
            })))
            
            actions.append(.separator)
                           
            actions.append(.action(ContextMenuActionItem(text: presentationData.strings.Chat_ContextMenu_RemoveAd, textColor: .primary, textLayout: .twoLinesMax, textFont: .custom(font: Font.regular(presentationData.listsFontSize.baseDisplaySize - 1.0), height: nil, verticalOffset: nil), badge: nil, icon: { theme in
                return generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Clear"), color: theme.actionSheet.primaryTextColor)
            }, iconSource: nil, action: { [weak self] c, _ in
                c?.dismiss(completion: {
                    var replaceImpl: ((ViewController) -> Void)?
                    let controller = context.sharedContext.makePremiumDemoController(context: context, subject: .noAds, forceDark: true, action: {
                        let controller = context.sharedContext.makePremiumIntroController(context: context, source: .ads, forceDark: true, dismissed: nil)
                        replaceImpl?(controller)
                    }, dismissed: nil)
                    replaceImpl = { [weak controller] c in
                        controller?.replace(with: c)
                    }
                    if let navigationController = self?.baseNavigationController() as? NavigationController {
                        navigationController.pushViewController(controller)
                    }
                })
            })))
        } else {
            actions.append(.action(ContextMenuActionItem(text: presentationData.strings.SponsoredMessageMenu_Info, textColor: .primary, textLayout: .twoLinesMax, textFont: .custom(font: Font.regular(presentationData.listsFontSize.baseDisplaySize - 1.0), height: nil, verticalOffset: nil), badge: nil, icon: { theme in
                return generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Info"), color: theme.actionSheet.primaryTextColor)
            }, iconSource: nil, action: { [weak self] _, f in
                f(.dismissWithoutContent)
                if let navigationController = self?.baseNavigationController() as? NavigationController {
                    navigationController.pushViewController(AdInfoScreen(context: context, forceDark: true))
                }
            })))
            
            let premiumConfiguration = PremiumConfiguration.with(appConfiguration: context.currentAppConfiguration.with { $0 })
            if !context.isPremium && !premiumConfiguration.isPremiumDisabled {
                actions.append(.action(ContextMenuActionItem(text: presentationData.strings.SponsoredMessageMenu_Hide, textColor: .primary, textLayout: .twoLinesMax, textFont: .custom(font: Font.regular(presentationData.listsFontSize.baseDisplaySize - 1.0), height: nil, verticalOffset: nil), badge: nil, icon: { theme in
                    return generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Clear"), color: theme.actionSheet.primaryTextColor)
                }, iconSource: nil, action: { [weak self] c, _ in
                    c?.dismiss(completion: { [weak self] in
                        self?.presentPremiumDemo()
                    })
                })))
            }
            
            if !message.text.isEmpty {
                actions.append(.separator)
                actions.append(.action(ContextMenuActionItem(text: presentationData.strings.Conversation_ContextMenuCopy, icon: { theme in
                    return generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Copy"), color: theme.actionSheet.primaryTextColor)
                }, action: { [weak self] _, f in
                    var messageEntities: [MessageTextEntity]?
                    for attribute in message.attributes {
                        if let attribute = attribute as? TextEntitiesMessageAttribute {
                            messageEntities = attribute.entities
                        }
                    }
                    
                    storeMessageTextInPasteboard(message.text, entities: messageEntities)
                    
                    Queue.mainQueue().after(0.2, {
                        guard let self, let controller = self.galleryController() else {
                            return
                        }
                        controller.present(UndoOverlayController(presentationData: self.presentationData, content: .copy(text: presentationData.strings.Conversation_MessageCopied), elevatedLayout: false, animateInAsReplacement: false, action: { _ in return false }), in: .window(.root))
                    })
                    
                    f(.default)
                })))
            }
        }

        return .single(actions)
    }


    private func contextMenuMainItems(isSettings: Bool, dismiss: @escaping () -> Void) -> Signal<(items: [ContextMenuItem], topItems: [ContextMenuItem]), NoError> {
        guard let videoNode = self.videoNode, let item = self.item else {
            return .single(([], []))
        }
        
        let peer: Signal<EnginePeer?, NoError>
        if let (message, _, _) = self.contentInfo() {
            peer = self.context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: message.id.peerId))
        } else {
            peer = .single(nil)
        }

        return combineLatest(queue: Queue.mainQueue(),
            videoNode.status |> take(1),
            peer,
            videoNode.videoQualityStateSignal()
        )
        |> map { [weak self] status, peer, videoQualityState -> (items: [ContextMenuItem], topItems: [ContextMenuItem]) in
            guard let status = status, let strongSelf = self else {
                return ([], [])
            }

            var topItems: [ContextMenuItem] = []
            var items: [ContextMenuItem] = []
            
            if isSettings {
                let sliderValuePromise = ValuePromise<Double?>(nil)
                topItems.append(.custom(SliderContextItem(title: strongSelf.presentationData.strings.Gallery_VideoSettings_SpeedControlTitle, minValue: 0.2, maxValue: 2.5, value: status.baseRate, valueChanged: { [weak self] newValue, _ in
                    guard let strongSelf = self, let videoNode = strongSelf.videoNode else {
                        return
                    }
                    let newValue = normalizeValue(newValue)
                    videoNode.setBaseRate(newValue)
                    if let controller = strongSelf.galleryController() as? GalleryController {
                        controller.updateSharedPlaybackRate(newValue)
                    }
                    sliderValuePromise.set(newValue)
                }), true))
                
                if let videoQualityState, !videoQualityState.available.isEmpty {
                } else {
                    items.append(.custom(SectionTitleContextItem(text: strongSelf.presentationData.strings.Gallery_VideoSettings_SpeedSectionTitle), false))
                    for (text, _, rate) in strongSelf.speedList(strings: strongSelf.presentationData.strings) {
                        let isSelected = abs(status.baseRate - rate) < 0.01
                        items.append(.action(ContextMenuActionItem(text: text, icon: { _ in return nil }, iconSource: ContextMenuActionItemIconSource(size: CGSize(width: 24.0, height: 24.0), signal: sliderValuePromise.get()
                        |> map { value in
                            if isSelected && value == nil {
                                return generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Check"), color: .white)
                            } else {
                                return UIImage()
                            }
                        }), action: { _, f in
                            f(.default)
                            
                            guard let strongSelf = self, let videoNode = strongSelf.videoNode else {
                                return
                            }

                            videoNode.setBaseRate(rate)
                            if let controller = strongSelf.galleryController() as? GalleryController {
                                controller.updateSharedPlaybackRate(rate)
                            }
                        })))
                    }
                }
                
                if let videoQualityState, !videoQualityState.available.isEmpty {
                    items.append(.custom(SectionTitleContextItem(text: strongSelf.presentationData.strings.Gallery_VideoSettings_QualitySectionTitle), false))
                    
                    do {
                        let isSelected = videoQualityState.preferred == .auto
                        let qualityText: String = strongSelf.presentationData.strings.Gallery_VideoSettings_QualityAuto
                        let textLayout: ContextMenuActionItemTextLayout
                        if videoQualityState.current != 0 {
                            textLayout = .secondLineWithValue("\(videoQualityState.current)p")
                        } else {
                            textLayout = .singleLine
                        }
                        items.append(.action(ContextMenuActionItem(id: AnyHashable("q"), text: qualityText, textLayout: textLayout, icon: { _ in
                            if isSelected {
                                return generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Check"), color: .white)
                            } else {
                                return UIImage()
                            }
                        }, action: { [weak strongSelf] _, f in
                            f(.default)
                            
                            guard let strongSelf, let videoNode = strongSelf.videoNode else {
                                return
                            }
                            videoNode.setVideoQuality(.auto)
                            strongSelf.videoQualityPromise.set(.auto)
                        })))
                    }
                    
                    if videoQualityState.available.count > 1 {
                        for quality in videoQualityState.available {
                            let isSelected = videoQualityState.preferred == .quality(quality)
                            let qualityTitle: String
                            if quality <= 360 {
                                qualityTitle = strongSelf.presentationData.strings.Gallery_VideoSettings_QualityLow
                            } else if quality <= 480 {
                                qualityTitle = strongSelf.presentationData.strings.Gallery_VideoSettings_QualityMedium
                            } else if quality <= 720 {
                                qualityTitle = strongSelf.presentationData.strings.Gallery_VideoSettings_QualityHD
                            } else if quality <= 1080 {
                                qualityTitle = strongSelf.presentationData.strings.Gallery_VideoSettings_QualityFHD
                            } else {
                                qualityTitle = strongSelf.presentationData.strings.Gallery_VideoSettings_QualityQHD
                            }
                            var qualityDebugText = ""
                            var displayDebugInfo = false
                            if strongSelf.context.sharedContext.applicationBindings.appBuildType == .internal {
                                displayDebugInfo = true
                            } else {
                                #if DEBUG
                                displayDebugInfo = true
                                #endif
                            }
                            if displayDebugInfo, let content = item.content as? HLSVideoContent, let qualitySet = HLSQualitySet(baseFile: content.fileReference, codecConfiguration: HLSCodecConfiguration(context: strongSelf.context)), let qualityFile = qualitySet.qualityFiles[quality] {
                                for attribute in qualityFile.media.attributes {
                                    if case let .Video(_, _, _, _, _, videoCodec) = attribute, let videoCodec {
                                        qualityDebugText += " \(videoCodec)"
                                        if videoCodec == "av1" || videoCodec == "av01" {
                                            qualityDebugText += internal_isHardwareAv1Supported ? " (HW)" : " (SW)"
                                        }
                                    }
                                }
                                if let size = qualityFile.media.size {
                                    qualityDebugText += ", \(dataSizeString(size, formatting: DataSizeStringFormatting(presentationData: strongSelf.presentationData)))"
                                }
                            }
                            items.append(.action(ContextMenuActionItem(text: qualityTitle, textLayout: .secondLineWithValue("\(quality)p\(qualityDebugText)"), icon: { _ in
                                if isSelected {
                                    return generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Check"), color: .white)
                                } else {
                                    return UIImage()
                                }
                            }, action: { [weak self] _, f in
                                f(.default)
                                
                                guard let self, let videoNode = self.videoNode else {
                                    return
                                }
                                videoNode.setVideoQuality(.quality(quality))
                                self.videoQualityPromise.set(.quality(quality))
                                
                                /*if let controller = strongSelf.galleryController() as? GalleryController {
                                 controller.updateSharedPlaybackRate(rate)
                                 }*/
                            })))
                        }
                    }
                }
            } else {
                if let (message, maybeFile, _) = strongSelf.contentInfo(), let file = maybeFile, nagramiXCanSaveGalleryMedia(message, peerIsCopyProtected: item.peerIsCopyProtected) {
                    items.append(.action(ContextMenuActionItem(text: strongSelf.presentationData.strings.Gallery_MenuSaveToGallery, icon: { theme in generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Download"), color: theme.actionSheet.primaryTextColor) }, action: { c, _ in
                        guard let self else {
                            c?.dismiss(result: .default, completion: nil)
                            return
                        }
                        
                        guard nagramiXCanSaveGalleryMedia(message, peerIsCopyProtected: item.peerIsCopyProtected) else {
                            c?.dismiss(result: .default, completion: nil)
                            return
                        }
                        if let content = item.content as? HLSVideoContent {
                            guard let videoNode = self.videoNode, let qualityState = videoNode.videoQualityState(), !qualityState.available.isEmpty else {
                                return
                            }
                            if qualityState.available.isEmpty {
                                return
                            }
                            guard let qualitySet = HLSQualitySet(baseFile: content.fileReference, codecConfiguration: HLSCodecConfiguration(context: self.context)) else {
                                return
                            }
                            
                            let nagramiXSaveFiles = Dictionary(uniqueKeysWithValues: qualitySet.qualityFiles.keys.map { quality in
                                (quality, nagramiXVideoSaveSource(original: content.fileReference, quality: quality))
                            })
                            var allFiles: [FileMediaReference] = []
                            allFiles.append(content.fileReference)
                            allFiles.append(contentsOf: nagramiXSaveFiles.values)
                            
                            let qualitySignals = allFiles.map { file -> Signal<(fileId: MediaId, isCached: Bool), NoError> in
                                return self.context.engine.resources.status(resource: EngineMediaResource(file.media.resource))
                                |> take(1)
                                |> map { status -> (fileId: MediaId, isCached: Bool) in
                                    return (file.media.fileId, status == .Local)
                                }
                            }
                            let _ = (combineLatest(queue: .mainQueue(), qualitySignals)
                            |> deliverOnMainQueue).startStandalone(next: { [weak self, weak c] fileStatuses in
                                guard let self else {
                                    return
                                }
                                
                                var items: [ContextMenuItem] = []
                                
                                items.append(.action(ContextMenuActionItem(text: self.presentationData.strings.Common_Back, icon: { theme in
                                    return generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Back"), color: theme.actionSheet.primaryTextColor)
                                }, iconPosition: .left, action: { c, _ in
                                    c?.popItems()
                                })))
                                
                                let addItem: (Int?, FileMediaReference) -> Void = { [self] quality, qualityFile in
                                    guard let qualityFileSize = qualityFile.media.size else {
                                        return
                                    }
                                    var fileSizeString = dataSizeString(qualityFileSize, formatting: DataSizeStringFormatting(presentationData: self.presentationData))
                                    let title: String
                                    if let quality {
                                        title = self.presentationData.strings.Gallery_SaveToGallery_Quality("\(quality)").string
                                    } else {
                                        title = self.presentationData.strings.Gallery_SaveToGallery_Original
                                    }
                                    
                                    if quality != nil && qualityFile.media.fileId == content.fileReference.media.fileId {
                                        fileSizeString = self.presentationData.strings.nagramiXVideoSaveText("FromOriginal")
                                    }
                                    if let statusValue = fileStatuses.first(where: { $0.fileId == qualityFile.media.fileId }), statusValue.isCached {
                                        fileSizeString.append(" • \(self.presentationData.strings.Gallery_SaveToGallery_cached)")
                                    } else {
                                        fileSizeString.insert(contentsOf: "↓ ", at: fileSizeString.startIndex)
                                    }
                                    
                                    items.append(.action(ContextMenuActionItem(text: title, textLayout: .secondLineWithValue(fileSizeString), icon: { _ in
                                        return nil
                                    }, action: { [weak self] c, _ in
                                        c?.dismiss(result: .default, completion: nil)
                                        
                                        guard let self else {
                                            return
                                        }
                                        guard let controller = self.galleryController() else {
                                            return
                                        }
                                        
                                        guard nagramiXCanSaveGalleryMedia(message, peerIsCopyProtected: item.peerIsCopyProtected) else { return }
                                        let saveScreen = SaveProgressScreen(context: self.context, content: .progress(self.presentationData.strings.Story_TooltipSaving, 0.0))
                                        controller.present(saveScreen, in: .current)
                                        
                                        let stringSaving = self.presentationData.strings.Story_TooltipSaving
                                        let stringSaved = self.presentationData.strings.Story_TooltipSaved
                                        
                                        let saveSignal: Signal<Float, NagramiXGalleryVideoSaveError>
                                        if let quality {
                                            saveSignal = nagramiXSaveGalleryVideoQuality(context: self.context, userLocation: .peer(message.id.peerId), source: qualityFile, original: content.fileReference, quality: quality)
                                        } else {
                                            // Preserve the working original-file save path.
                                            saveSignal = SaveToCameraRoll.saveToCameraRoll(context: self.context, userLocation: .peer(message.id.peerId), mediaReference: qualityFile.abstract)
                                            |> castError(NagramiXGalleryVideoSaveError.self)
                                        }
                                        
                                        let disposable = (saveSignal
                                        |> deliverOnMainQueue).start(next: { [weak saveScreen] progress in
                                            guard let saveScreen else {
                                                return
                                            }
                                            saveScreen.content = .progress(stringSaving, progress)
                                        }, error: { [weak self, weak saveScreen, weak controller] error in
                                            saveScreen?.dismiss()
                                            guard let self else { return }
                                            let key: String
                                            switch error {
                                            case .permissionDenied: return // DeviceAccess presents the native access prompt.
                                            case .download: key = "DownloadFailed"
                                            case .conversion: key = "ConversionFailed"
                                            case .library: key = "LibraryFailed"
                                            }
                                            controller?.present(textAlertController(context: self.context, title: nil, text: self.presentationData.strings.nagramiXVideoSaveText(key), actions: [TextAlertAction(type: .defaultAction, title: self.presentationData.strings.Common_OK, action: {})]), in: .window(.root))
                                        }, completed: { [weak saveScreen] in
                                            guard let saveScreen else {
                                                return
                                            }
                                            saveScreen.content = .completion(stringSaved)
                                            Queue.mainQueue().after(3.0, { [weak saveScreen] in
                                                saveScreen?.dismiss()
                                            })
                                        })
                                        
                                        saveScreen.cancelled = { [weak saveScreen] in
                                            disposable.dispose()
                                            saveScreen?.dismiss()
                                        }
                                    })))
                                }
                                
                                if self.context.isPremium {
                                    addItem(nil, content.fileReference)
                                } else {
                                    #if DEBUG
                                    addItem(nil, content.fileReference)
                                    #endif
                                }
                                
                                for quality in qualityState.available {
                                    guard let qualityFile = nagramiXSaveFiles[quality] else {
                                        continue
                                    }
                                    addItem(quality, qualityFile)
                                }
                                
                                c?.pushItems(items: .single(ContextController.Items(content: .list(items))))
                            })
                        } else {
                            c?.dismiss(result: .default, completion: nil)
                            
                            switch self.fetchStatus {
                            case .Local:
                                let _ = (SaveToCameraRoll.saveToCameraRoll(context: self.context, userLocation: .peer(message.id.peerId), mediaReference: .message(message: MessageReference(message), media: file))
                                |> deliverOnMainQueue).start(completed: { [weak self] in
                                    guard let self else {
                                        return
                                    }
                                    guard let controller = self.galleryController() else {
                                        return
                                    }
                                    controller.present(UndoOverlayController(presentationData: self.presentationData, content: .mediaSaved(text: self.presentationData.strings.Gallery_VideoSaved), elevatedLayout: false, animateInAsReplacement: false, action: { _ in return false }), in: .window(.root))
                                })
                            default:
                                guard let controller = self.galleryController() else {
                                    return
                                }
                                controller.present(textAlertController(context: self.context, title: nil, text: self.presentationData.strings.Gallery_WaitForVideoDownoad, actions: [TextAlertAction(type: .defaultAction, title: self.presentationData.strings.Common_OK, action: {
                                })]), in: .window(.root))
                            }
                        }
                    })))
                }
                
                if !items.isEmpty {
                    items.append(.separator)
                }
                if let (message, _, _) = strongSelf.contentInfo() {
                    let context = strongSelf.context
                    items.append(.action(ContextMenuActionItem(text: strongSelf.presentationData.strings.SharedMedia_ViewInChat, icon: { theme in generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/GoToMessage"), color: theme.contextMenu.primaryColor)}, action: { [weak self] _, f in
                        guard let strongSelf = self, let peer = peer else {
                            return
                        }
                        if let navigationController = strongSelf.baseNavigationController() {
                            strongSelf.beginCustomDismiss(.simpleAnimation)
                            
                            var innerSubject: EngineMessageReplyInnerSubject?
                            if case let .message(_, mediaSubject) = strongSelf.item?.contentInfo, case let .pollOption(opaqueIdentifier) = mediaSubject {
                                innerSubject = .pollOption(opaqueIdentifier)
                            }
                                
                            context.sharedContext.navigateToChatController(NavigateToChatControllerParams(navigationController: navigationController, context: context, chatLocation: .peer(peer), subject: .message(id: .id(message.id), highlight: ChatControllerSubject.MessageHighlight(quote: nil, subject: innerSubject), timecode: nil, setupReply: false)))
                            
                            Queue.mainQueue().after(0.3) {
                                strongSelf.completeCustomDismiss(false)
                            }
                        }
                        f(.default)
                    })))
                }
                
                if let (message, _, _) = strongSelf.contentInfo(), let image = message.effectiveMedia.first(where: { $0 is TelegramMediaImage }) as? TelegramMediaImage, nagramiXCanSaveGalleryMedia(message, peerIsCopyProtected: item.peerIsCopyProtected) {
                    let context = strongSelf.context
                    var videoReference: AnyMediaReference?
                    if let video = image.video {
                        videoReference = .message(message: MessageReference(message), media: video)
                    }
                    items.append(.action(ContextMenuActionItem(text: strongSelf.presentationData.strings.Gallery_SaveImage, icon: { theme in generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Download"), color: theme.actionSheet.primaryTextColor) }, action: { [weak self] _, f in
                        f(.default)
                        
                        guard nagramiXCanSaveGalleryMedia(message, peerIsCopyProtected: item.peerIsCopyProtected) else { return }
                        let _ = (SaveToCameraRoll.saveToCameraRoll(context: context, userLocation: .peer(message.id.peerId), mediaReference: .message(message: MessageReference(message), media: image), video: videoReference)
                        |> deliverOnMainQueue).start(completed: { [weak self] in
                            guard let strongSelf = self else {
                                return
                            }
                            guard let controller = strongSelf.galleryController() else {
                                return
                            }
                            controller.present(UndoOverlayController(presentationData: strongSelf.presentationData, content: .mediaSaved(text: strongSelf.presentationData.strings.Gallery_ImageSaved), elevatedLayout: true, animateInAsReplacement: false, action: { _ in return false }), in: .window(.root))
                        })
                    })))
                }
                                
                if let (message, _, _) = strongSelf.contentInfo() {
                    for media in message.media {
                        if let webpage = media as? TelegramMediaWebpage, case let .Loaded(content) = webpage.content {
                            let url = content.url
                            
                            let item = OpenInItem.url(url: url)
                            let openText = strongSelf.presentationData.strings.Conversation_FileOpenIn
                            items.append(.action(ContextMenuActionItem(text: openText, textColor: .primary, icon: { theme in generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Share"), color: theme.contextMenu.primaryColor) }, action: { _, f in
                                f(.default)
                                
                                if let strongSelf = self, let controller = strongSelf.galleryController() {
                                    var presentationData = strongSelf.context.sharedContext.currentPresentationData.with { $0 }
                                    if !presentationData.theme.overallDarkAppearance {
                                        presentationData = presentationData.withUpdated(theme: defaultDarkColorPresentationTheme)
                                    }
                                    let actionSheet = OpenInOptionsScreen(context: strongSelf.context, forceTheme: presentationData.theme, item: item, openUrl: { [weak self] url in
                                        if let strongSelf = self {
                                            strongSelf.context.sharedContext.openExternalUrl(context: strongSelf.context, urlContext: .generic, url: url, forceExternal: true, presentationData: presentationData, navigationController: strongSelf.baseNavigationController(), dismissInput: {})
                                        }
                                    })
                                    controller.push(actionSheet)
                                }
                            })))
                            break
                        }
                    }
                }
                
                if let peer, let (message, _, _) = strongSelf.contentInfo(), canSendMessagesToPeer(peer) {
                    items.append(.action(ContextMenuActionItem(text: strongSelf.presentationData.strings.Conversation_ContextMenuReply, icon: { theme in generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Reply"), color: theme.contextMenu.primaryColor)}, action: { [weak self] _, f in
                        if let self, let navigationController = self.baseNavigationController() {
                            self.beginCustomDismiss(.simpleAnimation)
                            
                            var innerSubject: EngineMessageReplyInnerSubject?
                            if case let .message(_, mediaSubject) = strongSelf.item?.contentInfo, case let .pollOption(opaqueIdentifier) = mediaSubject {
                                innerSubject = .pollOption(opaqueIdentifier)
                            }
                            
                            context.sharedContext.navigateToChatController(NavigateToChatControllerParams(navigationController: navigationController, context: context, chatLocation: .peer(peer), subject: .message(id: .id(message.id), highlight: ChatControllerSubject.MessageHighlight(quote: nil, subject: innerSubject), timecode: nil, setupReply: true)))
                            
                            Queue.mainQueue().after(0.3) {
                                self.completeCustomDismiss(false)
                            }
                        }
                        f(.default)
                    })))
                }
                
                if strongSelf.canDelete() {
                    items.append(.action(ContextMenuActionItem(text: strongSelf.presentationData.strings.Common_Delete, textColor: .destructive, icon: { theme in generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Delete"), color: theme.contextMenu.destructiveColor) }, action: { _, f in
                        f(.default)
                        
                        if let strongSelf = self {
                            strongSelf.footerContentNode.deleteButtonPressed()
                        }
                    })))
                }
            }

            return (items, topItems)
        }
    }

    @objc func openStickersButtonPressed() {
        guard let content = self.item?.content as? NativeVideoContent else {
            return
        }
        let context = self.context
        let media = content.fileReference.abstract

        let presentationData = self.context.sharedContext.currentPresentationData.with { $0 }
        let topController = (self.baseNavigationController()?.topViewController as? ViewController)
        let progressSignal = Signal<Never, NoError> { subscriber in
            let controller = OverlayStatusController(theme: presentationData.theme, type: .loading(cancelled: nil))
            topController?.present(controller, in: .window(.root), with: nil)
            return ActionDisposable { [weak controller] in
                Queue.mainQueue().async() {
                    controller?.dismiss()
                }
            }
        }
        |> runOn(Queue.mainQueue())
        |> delay(0.15, queue: Queue.mainQueue())
        let progressDisposable = progressSignal.start()
        
        self.isInteractingPromise.set(true)
        
        let signal = self.context.engine.stickers.stickerPacksAttachedToMedia(media: media)
        |> afterDisposed {
            Queue.mainQueue().async {
                progressDisposable.dispose()
            }
        }
        let _ = (signal
        |> deliverOnMainQueue).start(next: { [weak self] packs in
            guard let strongSelf = self, !packs.isEmpty else {
                return
            }
            let baseNavigationController = strongSelf.baseNavigationController()
            baseNavigationController?.view.endEditing(true)
            let controller = StickerPackScreen(context: strongSelf.context, mainStickerPack: packs[0], stickerPacks: packs, sendSticker: nil, actionPerformed: { actions in
                if let (info, items, action) = actions.first {
                    let animateInAsReplacement = false
                    switch action {
                    case .add:
                        topController?.present(UndoOverlayController(presentationData: presentationData, content: .stickersModified(title: presentationData.strings.StickerPackActionInfo_AddedTitle, text: presentationData.strings.StickerPackActionInfo_AddedText(info.title).string, undo: false, info: info, topItem: items.first, context: context), elevatedLayout: true, animateInAsReplacement: animateInAsReplacement, action: { _ in
                            return true
                        }), in: .window(.root))
                    case let .remove(positionInList):
                        topController?.present(UndoOverlayController(presentationData: presentationData, content: .stickersModified(title: presentationData.strings.StickerPackActionInfo_RemovedTitle, text: presentationData.strings.StickerPackActionInfo_RemovedText(info.title).string, undo: true, info: info, topItem: items.first, context: context), elevatedLayout: true, animateInAsReplacement: animateInAsReplacement, action: { action in
                            if case .undo = action {
                                let _ = context.engine.stickers.addStickerPackInteractively(info: info, items: items, positionInList: positionInList).start()
                            }
                            return true
                        }), in: .window(.root))
                    }
                }
            }, dismissed: { [weak self] in
                self?.isInteractingPromise.set(false)
            })
            (baseNavigationController?.topViewController as? ViewController)?.present(controller, in: .window(.root), with: nil)
        })
    }
    
    func settingsButtonPressed(sourceView: UIView) {
        self.openMoreMenu(sourceView: sourceView, gesture: nil, adMessage: nil, isSettings: true, actionsOnTop: true)
    }
    
    override func adjustForPreviewing() {
        super.adjustForPreviewing()
        
        self.scrubberView?.isHidden = true
    }
    
    override func footerContent() -> Signal<(GalleryFooterContentNode?, GalleryOverlayContentNode?), NoError> {
        return .single((self.footerContentNode, self.overlayContentNode))
    }

    func updatePlaybackRate(_ playbackRate: Double?) {
        self.playbackRate = playbackRate

        if let playbackRate = self.playbackRate {
            self.videoNode?.setBaseRate(playbackRate)
        }

        self.playbackRatePromise.set(self.playbackRate ?? 1.0)
    }
    
    func updateVideoQuality(_ videoQuality: UniversalVideoContentVideoQuality) {
        self.videoQuality = videoQuality
        self.videoQualityPromise.set(videoQuality)
        
        self.videoNode?.setVideoQuality(videoQuality)
    }
    
    public func seekToStart() {
        if let node = self.videoNode {
            node.seek(0.0)
            self.nagramiXResumePlayback(node)
        }
    }
    
    override var keyShortcuts: [KeyShortcut] {
        let strings = self.presentationData.strings
        
        var keyShortcuts: [KeyShortcut] = []
        keyShortcuts.append(
            KeyShortcut(
                title: self.isPlaying ? strings.KeyCommand_Pause : strings.KeyCommand_Play,
                input: " ",
                modifiers: [],
                action: { [weak self] in
                    self?.footerContentNode.playbackControl?()
                }
            )
        )
        
        keyShortcuts.append(
            KeyShortcut(
                title: strings.KeyCommand_SeekBackward,
                input: UIKeyCommand.inputLeftArrow,
                modifiers: [.shift],
                action: { [weak self] in
                    self?.footerContentNode.seekBackward?(5)
                }
            )
        )
        keyShortcuts.append(
            KeyShortcut(
                title: strings.KeyCommand_SeekForward,
                input: UIKeyCommand.inputRightArrow,
                modifiers: [.shift],
                action: { [weak self] in
                    self?.footerContentNode.seekForward?(5)
                }
            )
        )
        
        keyShortcuts.append(
            KeyShortcut(
                title: strings.KeyCommand_Share,
                input: "S",
                modifiers: [.command],
                action: { [weak self] in
                    self?.footerContentNode.actionButtonPressed()
                }
            )
        )

        if self.hasPictureInPicture {
            keyShortcuts.append(
                KeyShortcut(
                    title: strings.KeyCommand_SwitchToPIP,
                    input: "P",
                    modifiers: [.command],
                    action: { [weak self] in
                        self?.pictureInPictureButtonPressed()
                    }
                )
            )
        }
        if self.canDelete() {
            keyShortcuts.append(
                KeyShortcut(
                    input: "\u{8}",
                    modifiers: [],
                    action: { [weak self] in
                        self?.footerContentNode.deleteButtonPressed()
                    }
                )
            )
        }
        return keyShortcuts
    }
    
    override func hasActiveEdgeAction(edge: ActiveEdge) -> Bool {
        if case .middle = edge {
            return self.isLivePhoto
        } else if case .right = edge, !self.isLivePhoto {
            if let playerStatusValue = self.playerStatusValue, case .playing = playerStatusValue.status {
                return true
            } else {
                return false
            }
        } else {
            return false
        }
    }
    
    override func setActiveEdgeAction(edge: ActiveEdge?) {
        guard let videoNode = self.videoNode else {
            return
        }
        if let edge, case .middle = edge {
            guard self.isLivePhoto else {
                return
            }
            if !self.isLivePhotoPlaybackActive {
                self.updateLivePhotoPlayback(isActive: true, animated: true)
            }
            self.isLivePhotoGestureActive = true
        } else if let edge, case .right = edge {
            let effectiveRate: Double
            if let current = self.activeEdgeRateState {
                effectiveRate = min(4.0, current.initialRate + 1.0)
                self.activeEdgeRateState = (current.initialRate, effectiveRate)
            } else {
                guard let playbackRate = self.playbackRate else {
                    return
                }
                effectiveRate = min(4.0, playbackRate + 1.0)
                self.activeEdgeRateState = (playbackRate, effectiveRate)
            }
            videoNode.setBaseRate(effectiveRate)
        } else {
            if self.isLivePhotoGestureActive {
                self.updateLivePhotoPlayback(isActive: false, animated: true)
            }
            self.isLivePhotoGestureActive = false
            
            if let (initialRate, _) = self.activeEdgeRateState {
                self.activeEdgeRateState = nil
                videoNode.setBaseRate(initialRate)
            }
        }
        
        if let validLayout = self.validLayout {
            self.containerLayoutUpdated(validLayout.layout, navigationBarHeight: validLayout.navigationBarHeight, transition: .animated(duration: 0.35, curve: .spring))
        }
    }
    
    override func adjustActiveEdgeAction(distance: CGFloat) {
        guard let videoNode = self.videoNode else {
            return
        }
        if let current = self.activeEdgeRateState {
            var rateFraction = Double(distance) / 100.0
            rateFraction = max(-1.0, min(1.0, rateFraction))
            
            let effectiveRate: Double
            if rateFraction < 0.0 {
                let rateDistance = (current.initialRate + 1.0) * (1.0 - (-rateFraction)) + 1.0 * (-rateFraction)
                effectiveRate = max(1.0, min(4.0, rateDistance))
            } else {
                let rateDistance = (current.initialRate + 1.0) * (1.0 - rateFraction) + 3.0 * rateFraction
                effectiveRate = max(1.0, min(4.0, rateDistance))
            }
            self.activeEdgeRateState = (current.initialRate, effectiveRate)
            videoNode.setBaseRate(effectiveRate)
            
            if let validLayout = self.validLayout {
                self.containerLayoutUpdated(validLayout.layout, navigationBarHeight: validLayout.navigationBarHeight, transition: .animated(duration: 0.35, curve: .spring))
            }
        }
    }
}

final class HeaderContextReferenceContentSource: ContextReferenceContentSource {
    private let controller: ViewController
    private let sourceView: UIView
    private let actionsOnTop: Bool
    
    init(controller: ViewController, sourceView: UIView, actionsOnTop: Bool) {
        self.controller = controller
        self.sourceView = sourceView
        self.actionsOnTop = actionsOnTop
    }

    func transitionInfo() -> ContextControllerReferenceViewInfo? {
        return ContextControllerReferenceViewInfo(referenceView: self.sourceView, contentAreaInScreenSpace: mainWindowScreenBounds, actionsPosition: self.actionsOnTop ? .top : .bottom)
    }
}

private func normalizeValue(_ value: CGFloat) -> CGFloat {
    return round(value * 10.0) / 10.0
}

private final class LivePhotoButton: UIView {
    private let context: AccountContext

    private let backgroundView: GlassBackgroundView
    private let icon = ComponentView<Empty>()
    private let label = ComponentView<Empty>()
    private let button = HighlightTrackingButton()

    override func point(inside point: CGPoint, with event: UIEvent?) -> Bool {
        return self.bounds.insetBy(dx: -16.0, dy: -16.0).contains(point)
    }

    var pressed: () -> Void = {}

    init(context: AccountContext) {
        self.context = context

        self.backgroundView = GlassBackgroundView()

        super.init(frame: .zero)

        self.addSubview(self.backgroundView)
        self.backgroundView.contentView.addSubview(self.button)

        self.button.addTarget(self, action: #selector(self.buttonPressed), for: .touchUpInside)
    }

    required init?(coder: NSCoder) {
        preconditionFailure()
    }

    @objc private func buttonPressed() {
        self.pressed()
    }

    func update(isPlaying: Bool = false) -> CGSize {
        let presentationData = self.context.sharedContext.currentPresentationData.with { $0 }

        let iconName: String = isPlaying ? "Media Gallery/LivePhotoPlaying" : "Media Gallery/LivePhotoPlay"
        let labelText: String = presentationData.strings.Gallery_Live

        let iconSize = self.icon.update(
            transition: .immediate,
            component: AnyComponent(
                BundleIconComponent(name: iconName, tintColor: .white)
            ),
            environment: {},
            containerSize: CGSize(width: 18.0, height: 18.0)
        )
        let iconFrame = CGRect(origin: CGPoint(x: 8.0, y: floorToScreenPixels((30.0 - iconSize.height) / 2.0)), size: iconSize)
        if let iconView = self.icon.view {
            if iconView.superview == nil {
                iconView.isUserInteractionEnabled = false
                self.backgroundView.contentView.addSubview(iconView)
            }
            iconView.frame = iconFrame
        }

        let labelSize = self.label.update(
            transition: .immediate,
            component: AnyComponent(
                Text(text: labelText.uppercased(), font: Font.regular(12.0), color: .white)
            ),
            environment: {},
            containerSize: CGSize(width: 200.0, height: 18.0)
        )
        let labelFrame = CGRect(origin: CGPoint(x: 28.0, y: floorToScreenPixels((30.0 - labelSize.height) / 2.0)), size: labelSize)
        if let labelView = self.label.view {
            if labelView.superview == nil {
                labelView.isUserInteractionEnabled = false
                self.backgroundView.contentView.addSubview(labelView)
            }
            labelView.frame = labelFrame
        }

        let size = CGSize(width: 21.0 + labelSize.width + 18.0, height: 30.0)
        self.backgroundView.update(size: size, cornerRadius: size.height * 0.5, isDark: true, tintColor: .init(kind: .panel), isInteractive: true, transition: .immediate)
        self.backgroundView.frame = CGRect(origin: .zero, size: size)
        self.button.frame = CGRect(origin: .zero, size: size).insetBy(dx: -16.0, dy: -16.0)

        return size
    }
}

// AVFoundation requests only the byte ranges it needs. All request state is
// serialized on queue; no partially downloaded file is exposed as complete.
