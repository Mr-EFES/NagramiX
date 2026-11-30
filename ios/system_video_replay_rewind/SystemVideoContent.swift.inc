import Foundation
import UIKit
import AsyncDisplayKit
import Display
import SwiftSignalKit
import Postbox
import TelegramCore
import TelegramAudio
import LegacyComponents
import UniversalMediaPlayer
import AccountContext
import PhotoResources
import RangeSet
import CoreMedia
import AVFoundation
import AVKit
import NagramiXCore

public final class SystemVideoContent: UniversalVideoContent {
    public let id: AnyHashable
    let userLocation: MediaResourceUserLocation
    let url: String
    let imageReference: ImageMediaReference
    public let dimensions: CGSize
    public let duration: Double
    
    public init(userLocation: MediaResourceUserLocation, url: String, imageReference: ImageMediaReference, dimensions: CGSize, duration: Double) {
        self.id = AnyHashable(url)
        self.url = url
        self.userLocation = userLocation
        self.imageReference = imageReference
        self.dimensions = dimensions
        self.duration = duration
    }
    
    public func makeContentNode(context: AccountContext, postbox: Postbox, audioSession: ManagedAudioSession) -> UniversalVideoContentNode & ASDisplayNode {
        return SystemVideoContentNode(postbox: postbox, audioSessionManager: audioSession, userLocation: self.userLocation, url: self.url, imageReference: self.imageReference, intrinsicDimensions: self.dimensions, approximateDuration: self.duration)
    }
}

private final class SystemVideoContentNode: ASDisplayNode, UniversalVideoContentNode, NagramiXGalleryPlaybackPreparation {
    private let nagramiXGalleryPreroll = NagramiXGalleryPreroll()
    private let url: String
    private let intrinsicDimensions: CGSize
    private let approximateDuration: Double
    
    private let audioSessionManager: ManagedAudioSession
    private let audioSessionDisposable = MetaDisposable()
    private var hasAudioSession = false
    
    private let playbackCompletedListeners = Bag<() -> Void>()
    private var nagramiXReachedEnd = false
    private var nagramiXPlaybackCommandId: UInt64 = 0
    
    private enum StartIntent {
        case autoplayWhenReady
        case play
        case idle
    }

    private var startIntent: StartIntent = .autoplayWhenReady
    private var pendingSeekTime: Double?
    private var audioSessionRequestId: UInt64?
    private var statusValue = MediaPlayerStatus(generationTimestamp: 0.0, duration: 0.0, dimensions: CGSize(), timestamp: 0.0, baseRate: 1.0, seekId: 0, status: .buffering(initial: true, whilePlaying: false, progress: 0.0, display: true), soundEnabled: true)
    private var isBuffering = true
    private let _status = ValuePromise<MediaPlayerStatus>()
    var status: Signal<MediaPlayerStatus, NoError> {
        return self._status.get()
    }
    
    private let _bufferingStatus = Promise<(RangeSet<Int64>, Int64)?>()
    var bufferingStatus: Signal<(RangeSet<Int64>, Int64)?, NoError> {
        return self._bufferingStatus.get()
    }
    
    var isNativePictureInPictureActive: Signal<Bool, NoError> {
        return self.nagramiXSystemPiP?.active.get() ?? .single(false)
    }
    
    private let _ready = Promise<Void>()
    var ready: Signal<Void, NoError> {
        return self._ready.get()
    }
    
    private let _preloadCompleted = ValuePromise<Bool>()
    var preloadCompleted: Signal<Bool, NoError> {
        return self._preloadCompleted.get()
    }
    
    private let imageNode: TransformImageNode
    private let playerItem: AVPlayerItem
    private let player: AVPlayer
    private var nagramiXSystemPiP: NagramiXAVPlayerPictureInPicture?
    private let playerNode: ASDisplayNode
    
    private var loadProgressDisposable: Disposable?
    private var statusDisposable: Disposable?
    
    private var didPlayToEndTimeObserver: NSObjectProtocol?
    private var timeObserver: Any?
    
    private var seekId: Int = 0
    
    init(postbox: Postbox, audioSessionManager: ManagedAudioSession, userLocation: MediaResourceUserLocation, url: String, imageReference: ImageMediaReference, intrinsicDimensions: CGSize, approximateDuration: Double) {
        self.audioSessionManager = audioSessionManager
        
        self.url = url
        self.intrinsicDimensions = intrinsicDimensions
        self.approximateDuration = approximateDuration
        
        self.imageNode = TransformImageNode()
        
        self.playerItem = AVPlayerItem(url: URL(string: url)!)
        let player = AVPlayer(playerItem: self.playerItem)
        self.player = player
        
        self.playerNode = ASDisplayNode()
        self.playerNode.setLayerBlock({
            return AVPlayerLayer(player: player)
        })
        
        self.playerNode.frame = CGRect(origin: CGPoint(), size: intrinsicDimensions)
        self.isBuffering = true
        
        super.init()
        if let layer = self.playerNode.layer as? AVPlayerLayer {
            self.nagramiXSystemPiP = NagramiXAVPlayerPictureInPicture(player: self.player, layer: layer)
        }
        
        self.imageNode.setSignal(chatMessagePhoto(postbox: postbox, userLocation: userLocation, photoReference: imageReference))
        
        self.addSubnode(self.imageNode)
        self.addSubnode(self.playerNode)
        self.player.actionAtItemEnd = .pause
        
        self.nagramiXObservePlaybackEnd()
        
        self.imageNode.imageUpdated = { [weak self] _ in
            self?._ready.set(.single(Void()))
        }
        
        self.player.addObserver(self, forKeyPath: "rate", options: [], context: nil)
        self.playerItem.addObserver(self, forKeyPath: "playbackBufferEmpty", options: .new, context: nil)
        self.playerItem.addObserver(self, forKeyPath: "playbackLikelyToKeepUp", options: .new, context: nil)
        self.playerItem.addObserver(self, forKeyPath: "playbackBufferFull", options: .new, context: nil)
        
        self._bufferingStatus.set(.single(nil))
        self._status.set(self.statusValue)
        
        self.timeObserver = self.player.addPeriodicTimeObserver(forInterval: CMTimeMake(value: 1, timescale: 10), queue: DispatchQueue.main) { [weak self] time in
            guard let strongSelf = self else {
                return
            }
            strongSelf.statusValue = MediaPlayerStatus(generationTimestamp: 0.0, duration: strongSelf.statusValue.duration, dimensions: CGSize(), timestamp: CMTimeGetSeconds(time), baseRate: 1.0, seekId: strongSelf.seekId, status: strongSelf.statusValue.status, soundEnabled: true)
            strongSelf._status.set(strongSelf.statusValue)
        }
    }
    
    deinit {
        if let timeObserver = self.timeObserver {
            self.player.removeTimeObserver(timeObserver)
        }
        self.player.removeObserver(self, forKeyPath: "rate")
        self.playerItem.removeObserver(self, forKeyPath: "playbackBufferEmpty")
        self.playerItem.removeObserver(self, forKeyPath: "playbackLikelyToKeepUp")
        self.playerItem.removeObserver(self, forKeyPath: "playbackBufferFull")
        
        self.audioSessionDisposable.dispose()
        
        self.loadProgressDisposable?.dispose()
        self.statusDisposable?.dispose()
        
        if let didPlayToEndTimeObserver = self.didPlayToEndTimeObserver {
            NotificationCenter.default.removeObserver(didPlayToEndTimeObserver)
        }
    }
    
    override func observeValue(forKeyPath keyPath: String?, of object: Any?, change: [NSKeyValueChangeKey : Any]?, context: UnsafeMutableRawPointer?) {
        if Queue.mainQueue().isCurrent() {
            self.updateObservedStatus(keyPath)
        } else {
            Queue.mainQueue().async { [weak self] in self?.updateObservedStatus(keyPath) }
        }
    }

    private func updateObservedStatus(_ keyPath: String?) {
        switch keyPath {
        case "playbackLikelyToKeepUp", "playbackBufferFull":
            guard self.playerItem.isPlaybackLikelyToKeepUp || self.playerItem.isPlaybackBufferFull else { return }
            self.isBuffering = false
            if self.startIntent == .autoplayWhenReady {
                self.play()
            }
        case "playbackBufferEmpty":
            guard self.playerItem.isPlaybackBufferEmpty else { return }
            self.isBuffering = true
        case "rate":
            break
        default:
            return
        }
        self.updatePlaybackStatus()
    }

    private func updatePlaybackStatus() {
        let duration = self.player.currentItem.map { CMTimeGetSeconds($0.duration) } ?? self.approximateDuration
        let isPlaying = !self.player.rate.isZero
        let status: MediaPlayerPlaybackStatus
        if self.startIntent == .play || (self.isBuffering && (isPlaying || self.startIntent == .autoplayWhenReady)) {
            status = .buffering(initial: self.statusValue.timestamp == 0.0, whilePlaying: isPlaying || self.startIntent == .play, progress: 0.0, display: true)
        } else {
            status = isPlaying ? .playing : .paused
        }
        self.statusValue = MediaPlayerStatus(generationTimestamp: 0.0, duration: duration, dimensions: CGSize(), timestamp: self.statusValue.timestamp, baseRate: 1.0, seekId: self.seekId, status: status, soundEnabled: true)
        self._status.set(self.statusValue)
    }

    func updateLayout(size: CGSize, actualSize: CGSize, transition: ContainedViewLayoutTransition) {
        transition.updatePosition(node: self.playerNode, position: CGPoint(x: size.width / 2.0, y: size.height / 2.0))
        transition.updateTransformScale(node: self.playerNode, scale: size.width / self.intrinsicDimensions.width)
        
        transition.updateFrame(node: self.imageNode, frame: CGRect(origin: CGPoint(), size: size))
        
        let makeImageLayout = self.imageNode.asyncLayout()
        let applyImageLayout = makeImageLayout(TransformImageArguments(corners: ImageCorners(), imageSize: size, boundingSize: size, intrinsicInsets: UIEdgeInsets()))
        applyImageLayout()
    }
    
    func nagramiXPrepareGalleryPlayback(_ ready: @escaping () -> Bool) {
        self.nagramiXGalleryPreroll.prepare(self.player) { [weak self] in
            guard let self, ready() else { return }
            self.play()
        }
    }

    private func nagramiXObservePlaybackEnd() {
        if let observer = self.didPlayToEndTimeObserver { NotificationCenter.default.removeObserver(observer) }
        let command = self.nagramiXPlaybackCommandId
        self.didPlayToEndTimeObserver = NotificationCenter.default.addObserver(forName: NSNotification.Name.AVPlayerItemDidPlayToEndTime, object: self.player.currentItem, queue: .main, using: { [weak self] _ in
            guard let self, self.nagramiXPlaybackCommandId == command, !self.nagramiXReachedEnd else { return }
            self.nagramiXReachedEnd = true
            self.pause()
            for listener in self.playbackCompletedListeners.copyItems() { listener() }
        })
    }

    func play() {
        assert(Queue.mainQueue().isCurrent())
        self.nagramiXGalleryPreroll.cancel()
        guard self.startIntent != .play else { return }
        self.startIntent = .play
        self.nagramiXPlaybackCommandId &+= 1
        self.nagramiXObservePlaybackEnd()
        self.updatePlaybackStatus()
        let duration = self.playerItem.duration.seconds
        let position = self.pendingSeekTime ?? self.player.currentTime().seconds
        if self.nagramiXReachedEnd || (duration.isFinite && duration > 0.0 && position.isFinite && position >= duration) {
            self.nagramiXReachedEnd = true
            if self.pendingSeekTime != 0.0 {
                self.seekPlayer(to: 0.0)
            }
        } else {
            self.startPlaybackIfReady()
        }
    }

    private func startPlaybackIfReady() {
        guard self.startIntent == .play, self.pendingSeekTime == nil else { return }
        if self.hasAudioSession {
            self.startIntent = .idle
            self.player.play()
            return
        }
        guard self.audioSessionRequestId == nil else { return }
        let requestId = self.nagramiXPlaybackCommandId
        self.audioSessionRequestId = requestId
        self.audioSessionDisposable.set(self.audioSessionManager.push(audioSessionType: .play(mixWithOthers: false), activate: { [weak self] _ in
            Queue.mainQueue().async {
                guard let self, self.audioSessionRequestId == requestId else { return }
                self.hasAudioSession = true
                self.startPlaybackIfReady()
            }
        }, deactivate: { [weak self] _ in
            return Signal { subscriber in
                if let self, self.audioSessionRequestId == requestId {
                    self.hasAudioSession = false
                    self.pause()
                }
                subscriber.putCompletion()
                return EmptyDisposable
            }
            |> runOn(.mainQueue())
        }))
    }

    func pause() {
        assert(Queue.mainQueue().isCurrent())
        self.nagramiXGalleryPreroll.cancel()
        self.startIntent = .idle
        self.nagramiXPlaybackCommandId &+= 1
        if !self.hasAudioSession {
            self.audioSessionRequestId = nil
            self.audioSessionDisposable.set(nil)
        }
        self.player.pause()
        self.updatePlaybackStatus()
    }

    func togglePlayPause() {
        assert(Queue.mainQueue().isCurrent())
        if self.player.rate.isZero && self.startIntent != .play {
            self.play()
        } else {
            self.pause()
        }
    }
    
    func setSoundEnabled(_ value: Bool) {
        assert(Queue.mainQueue().isCurrent())
    }
    
    func seek(_ timestamp: Double) {
        assert(Queue.mainQueue().isCurrent())
        guard timestamp.isFinite, timestamp >= 0.0 else { return }
        self.nagramiXPlaybackCommandId &+= 1
        self.nagramiXReachedEnd = false
        self.nagramiXObservePlaybackEnd()
        self.seekPlayer(to: timestamp)
    }

    private func seekPlayer(to timestamp: Double) {
        self.seekId += 1
        let seekId = self.seekId
        self.pendingSeekTime = timestamp
        self.player.seek(to: CMTime(seconds: timestamp, preferredTimescale: 1000)) { [weak self] completed in
            Queue.mainQueue().async {
                guard let self, self.seekId == seekId else { return }
                self.pendingSeekTime = nil
                guard completed else {
                    if self.startIntent == .play { self.pause() }
                    return
                }
                // Play and Pause change intent independently of this seek's destination.
                if timestamp == 0.0 {
                    self.nagramiXReachedEnd = false
                }
                self.startPlaybackIfReady()
            }
        }
    }

    func playOnceWithSound(playAndRecord: Bool, seek: MediaPlayerSeek, actionAtEnd: MediaPlayerPlayOnceWithSoundActionAtEnd) {
    }
    
    func setSoundMuted(soundMuted: Bool) {
    }
    
    func continueWithOverridingAmbientMode(isAmbient: Bool) {
    }
    
    func setForceAudioToSpeaker(_ forceAudioToSpeaker: Bool) {
    }
    
    func continuePlayingWithoutSound(actionAtEnd: MediaPlayerPlayOnceWithSoundActionAtEnd) {
    }
    
    func setContinuePlayingWithoutSoundOnLostAudioSession(_ value: Bool) {   
    }
    
    func setBaseRate(_ baseRate: Double) {
    }
    
    func setVideoQuality(_ videoQuality: UniversalVideoContentVideoQuality) {
    }
    
    func videoQualityState() -> (current: Int, preferred: UniversalVideoContentVideoQuality, available: [Int])? {
        return nil
    }
    
    func videoQualityStateSignal() -> Signal<(current: Int, preferred: UniversalVideoContentVideoQuality, available: [Int])?, NoError> {
        return .single(nil)
    }
    
    func addPlaybackCompleted(_ f: @escaping () -> Void) -> Int {
        return self.playbackCompletedListeners.add(f)
    }
    
    func removePlaybackCompleted(_ index: Int) {
        self.playbackCompletedListeners.remove(index)
    }
    
    func fetchControl(_ control: UniversalVideoNodeFetchControl) {
    }
    
    func notifyPlaybackControlsHidden(_ hidden: Bool) {   
    }

    func setCanPlaybackWithoutHierarchy(_ canPlaybackWithoutHierarchy: Bool) {
    }
    
    func setNagramiXBackgroundPlayback(id: UUID, active: Bool) {
        self.nagramiXSystemPiP?.setBackground(id: id, active: active)
    }

    func setNagramiXNativePiPRestore(_ restore: ((@escaping (Bool) -> Void) -> Void)?) {
        self.nagramiXSystemPiP?.restore = restore
    }

    func enterNativePictureInPicture() -> Bool {
        return self.nagramiXSystemPiP?.begin() ?? false
    }
    
    func exitNativePictureInPicture() {
        self.nagramiXSystemPiP?.stop()
    }
    
    func setNativePictureInPictureIsActive(_ value: Bool) {
    }
}



// Owns AVKit controls for the existing AVPlayerLayer, never another player.
final class NagramiXAVPlayerPictureInPicture: NSObject, AVPictureInPictureControllerDelegate {
    let active = ValuePromise<Bool>(false, ignoreRepeated: true)
    var restore: ((@escaping (Bool) -> Void) -> Void)?
    private let player: AVPlayer
    private let controller: AVPictureInPictureController?
    private var owners = Set<UUID>()
    private var starting = false
    private var backgroundObserver: NSObjectProtocol?
    private var foregroundObserver: NSObjectProtocol?
    private var inForeground = true

    var isActive: Bool { self.starting || self.controller?.isPictureInPictureActive == true }

    init(player: AVPlayer, layer: AVPlayerLayer) {
        self.player = player
        self.controller = AVPictureInPictureController(playerLayer: layer)
        super.init()
        self.controller?.delegate = self
        self.controller?.canStartPictureInPictureAutomaticallyFromInline = false
        self.backgroundObserver = NotificationCenter.default.addObserver(forName: UIApplication.didEnterBackgroundNotification, object: nil, queue: .main) { [weak self] _ in
            guard let self else { return }
            self.inForeground = false
            self.updatePolicy()
        }
        self.foregroundObserver = NotificationCenter.default.addObserver(forName: UIApplication.willEnterForegroundNotification, object: nil, queue: .main) { [weak self] _ in
            self?.inForeground = true
        }
    }
    deinit {
        if let foregroundObserver { NotificationCenter.default.removeObserver(foregroundObserver) }
        if let backgroundObserver { NotificationCenter.default.removeObserver(backgroundObserver) }
        self.controller?.delegate = nil
        self.controller?.stopPictureInPicture()
    }
    func setBackground(id: UUID, active: Bool) {
        if active { self.owners.insert(id) } else { self.owners.remove(id) }
        self.updatePolicy()
    }
    private func updatePolicy() {
        let continues = NagramiXTabSettings.backgroundVideoPlaybackEnabled && (self.isActive || !self.owners.isEmpty)
        self.player.audiovisualBackgroundPlaybackPolicy = continues ? .continuesIfPossible : .pauses
        if !self.inForeground && !continues { self.player.pause() }
    }
    func begin() -> Bool {
        guard NagramiXTabSettings.videoPictureInPictureEnabled, !self.isActive, let controller = self.controller,
              AVPictureInPictureController.isPictureInPictureSupported(), controller.isPictureInPicturePossible else { return false }
        self.starting = true
        self.updatePolicy()
        controller.startPictureInPicture()
        return true
    }
    func stop() {
        self.starting = false
        self.controller?.stopPictureInPicture()
        self.updatePolicy()
    }
    func pictureInPictureControllerDidStartPictureInPicture(_ pictureInPictureController: AVPictureInPictureController) {
        guard NagramiXTabSettings.videoPictureInPictureEnabled, self.starting else { pictureInPictureController.stopPictureInPicture(); return }
        self.starting = false
        self.active.set(true)
        self.updatePolicy()
    }
    func pictureInPictureControllerDidStopPictureInPicture(_ pictureInPictureController: AVPictureInPictureController) {
        self.starting = false
        self.active.set(false)
        self.updatePolicy()
    }
    func pictureInPictureController(_ pictureInPictureController: AVPictureInPictureController, failedToStartPictureInPictureWithError error: Error) {
        self.starting = false
        self.active.set(false)
        self.updatePolicy()
    }
    func pictureInPictureController(_ pictureInPictureController: AVPictureInPictureController, restoreUserInterfaceForPictureInPictureStopWithCompletionHandler completionHandler: @escaping (Bool) -> Void) {
        guard let restore = self.restore else { completionHandler(false); return }
        restore(completionHandler)
    }
}
